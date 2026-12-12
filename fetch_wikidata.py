"""
Fetch notable human birth/death records from Wikidata SPARQL endpoint
in birth-decade chunks, with exponential backoff, automatic splitting
into 5-year (or smaller) chunks on timeout, and local CSV caching.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import random
import time
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import requests

SPARQL_URL = "https://query.wikidata.org/sparql"
HEADERS = {
    "User-Agent": "CelebrityMortalityResearch/1.2 (Python/requests; academic demographic analysis)",
    "Accept": "text/csv",
}

DATA_DIR = Path("data")
RAW_DIR = DATA_DIR / "raw"
SUB_DIR = RAW_DIR / "subchunks"
STMT_DIR = RAW_DIR / "statements"
COHORT_WAVE_DIR = DATA_DIR / "cohort_waves"
WAVE_DIR = Path("outputs/backfill_waves")


class QueryTimeoutError(Exception):
    """Raised when Wikidata SPARQL query times out or stream truncates."""


def build_query(
    start_year: int,
    end_year: int,
    min_sitelinks: int = 25,
    include_precision: bool = False,
) -> str:
    """Build fast SPARQL query using Blazegraph rangeSafe hints on sitelinks and dob."""
    start_iso = f"{start_year:04d}-01-01T00:00:00Z"
    end_iso = f"{end_year + 1:04d}-01-01T00:00:00Z"
    if not include_precision:
        return f"""
SELECT ?person ?dob ?dod ?sitelinks WHERE {{
  ?person wikibase:sitelinks ?sitelinks .
  hint:Prior hint:rangeSafe true .
  FILTER(?sitelinks >= {min_sitelinks})
  ?person wdt:P31 wd:Q5;
          wdt:P569 ?dob .
  hint:Prior hint:rangeSafe true .
  FILTER(?dob >= "{start_iso}"^^xsd:dateTime && ?dob < "{end_iso}"^^xsd:dateTime)
  OPTIONAL {{ ?person wdt:P570 ?dod. }}
}}
"""
    return f"""
SELECT ?person ?dobStmt ?dob ?dobRaw ?dobValueKind ?dobPrecision ?dobCalendar ?dodStmt ?dod ?dodRaw ?dodValueKind ?dodPrecision ?dodCalendar ?sitelinks WHERE {{
  ?person wikibase:sitelinks ?sitelinks .
  hint:Prior hint:rangeSafe true .
  FILTER(?sitelinks >= {min_sitelinks})
  ?person wdt:P31 wd:Q5;
          p:P569 ?dobStmt .
  ?dobStmt a wikibase:BestRank .
  OPTIONAL {{ ?dobStmt ps:P569 ?dobRaw . }}
  OPTIONAL {{
    ?dobStmt psv:P569 ?dobNode .
    ?dobNode wikibase:timeValue ?dob ;
             wikibase:timePrecision ?dobPrecision ;
             wikibase:timeCalendarModel ?dobCalendar .
  }}
  OPTIONAL {{ ?dobStmt a wdno:P569 . BIND(true AS ?dobIsNoValue) }}
  BIND(
    IF(BOUND(?dob), "time",
      IF(BOUND(?dobIsNoValue), "novalue",
        IF(BOUND(?dobRaw) && (isBlank(?dobRaw) || CONTAINS(STR(?dobRaw), "/.well-known/genid/") || CONTAINS(STR(?dobRaw), "genid")), "somevalue",
          IF(BOUND(?dobRaw), "literal", "novalue")
        )
      )
    ) AS ?dobValueKind
  )
  hint:Prior hint:rangeSafe true .
  FILTER(BOUND(?dob) && ?dob >= "{start_iso}"^^xsd:dateTime && ?dob < "{end_iso}"^^xsd:dateTime)
  OPTIONAL {{
    ?person p:P570 ?dodStmt .
    ?dodStmt a wikibase:BestRank .
    OPTIONAL {{ ?dodStmt ps:P570 ?dodRaw . }}
    OPTIONAL {{
      ?dodStmt psv:P570 ?dodNode .
      ?dodNode wikibase:timeValue ?dod ;
               wikibase:timePrecision ?dodPrecision ;
               wikibase:timeCalendarModel ?dodCalendar .
    }}
    OPTIONAL {{ ?dodStmt a wdno:P570 . BIND(true AS ?dodIsNoValue) }}
    BIND(
      IF(BOUND(?dod), "time",
        IF(BOUND(?dodIsNoValue), "novalue",
          IF(BOUND(?dodRaw) && (isBlank(?dodRaw) || CONTAINS(STR(?dodRaw), "/.well-known/genid/") || CONTAINS(STR(?dodRaw), "genid")), "somevalue",
            IF(BOUND(?dodRaw), "literal", "novalue")
          )
        )
      ) AS ?dodValueKind
    )
  }}
}}
"""


PREC_HEADER = (
    "person,dobStmt,dob,dobRaw,dobValueKind,dobPrecision,dobCalendar,"
    "dodStmt,dod,dodRaw,dodValueKind,dodPrecision,dodCalendar,sitelinks"
)


def parse_csv_response(
    text: str,
    include_precision: bool = False,
    allow_optional_cols: bool = False,
) -> pd.DataFrame:
    """Validate and parse SPARQL text/csv response, raising QueryTimeoutError on truncation."""
    if not text or not text.strip():
        raise QueryTimeoutError("Empty response body from Wikidata")

    tail = text[-500:].lower()
    if "timeout" in tail or "java.util.concurrent" in tail or "exception" in tail:
        raise QueryTimeoutError(f"Wikidata timeout/exception in CSV stream: {text[-300:]!r}")

    if not text.endswith("\n"):
        raise QueryTimeoutError(f"Truncated CSV stream (no trailing newline): {text[-200:]!r}")

    lines = text.splitlines()
    header = lines[0].strip() if lines else "EMPTY"
    header_cols = [c.strip() for c in header.split(",")] if header != "EMPTY" else []
    if allow_optional_cols:
        if "person" not in header_cols:
            raise RuntimeError(f"Unexpected CSV header: {header}")
        expected_cols = len(header_cols)
    else:
        expected_header = PREC_HEADER if include_precision else "person,dob,dod,sitelinks"
        expected_cols = 14 if include_precision else 4
        if header != expected_header:
            raise RuntimeError(f"Unexpected CSV header: {header}")

    if len(lines) > 1:
        last_parts = lines[-1].split(",")
        if len(last_parts) != expected_cols:
            raise QueryTimeoutError(f"Truncated final CSV row: {lines[-1]!r}")
        if "sitelinks" in header_cols:
            sl_idx = header_cols.index("sitelinks")
            sl_val = last_parts[sl_idx].strip()
            if sl_val != "" or not allow_optional_cols:
                try:
                    int(float(sl_val))
                except ValueError as exc:
                    raise QueryTimeoutError(f"Invalid sitelinks in final CSV row: {lines[-1]!r}") from exc

    raw_df = pd.read_csv(io.StringIO(text), dtype=str)
    return raw_df


def execute_sparql_csv(
    query: str,
    max_retries: int = 4,
    base_delay: float = 3.0,
    timeout_sec: int = 65,
    include_precision: bool = False,
    allow_optional_cols: bool = False,
) -> pd.DataFrame:
    """Execute a SPARQL query returning CSV with exponential backoff on 429/5xx."""
    for attempt in range(max_retries):
        try:
            resp = requests.get(
                SPARQL_URL,
                params={"query": query},
                headers=HEADERS,
                timeout=timeout_sec,
            )
            if resp.status_code == 200:
                try:
                    return parse_csv_response(
                        resp.text,
                        include_precision=include_precision,
                        allow_optional_cols=allow_optional_cols,
                    )
                except QueryTimeoutError:
                    if attempt >= 1:
                        raise
                    delay = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                    print(f"  [Stream truncated] Retrying once in {delay:.1f}s...")
                    time.sleep(delay)
                    continue

            if resp.status_code == 504:
                raise QueryTimeoutError(f"HTTP 504 Gateway Timeout on attempt {attempt + 1}")

            if resp.status_code in (429, 500, 502, 503):
                body_lower = resp.text.lower()
                if resp.status_code == 500 and (
                    "timeout" in body_lower
                    or "deadline" in body_lower
                    or "java.util.concurrent" in body_lower
                ):
                    raise QueryTimeoutError(f"HTTP 500 Blazegraph Query Timeout on attempt {attempt + 1}")

                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    delay = float(retry_after) + random.uniform(0.5, 2.0)
                else:
                    delay = base_delay * (2 ** attempt) + random.uniform(0.5, 2.0)

                print(
                    f"  [HTTP {resp.status_code}] Retry {attempt + 1}/{max_retries} "
                    f"in {delay:.1f}s..."
                )
                time.sleep(delay)
                continue

            resp.raise_for_status()

        except requests.exceptions.HTTPError as exc:
            raise RuntimeError(f"Non-retryable HTTP error {resp.status_code}: {resp.text[:300]}") from exc

        except requests.exceptions.Timeout as exc:
            if attempt >= 1:
                raise QueryTimeoutError(f"Request timeout after {attempt + 1} attempts") from exc
            delay = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
            print(f"  [Timeout] Retrying once in {delay:.1f}s before splitting...")
            time.sleep(delay)

        except requests.exceptions.RequestException as exc:
            delay = base_delay * (2 ** attempt) + random.uniform(0.5, 2.0)
            print(f"  [Network error: {exc}] Retry {attempt + 1}/{max_retries} in {delay:.1f}s...")
            time.sleep(delay)

    raise QueryTimeoutError(f"Exhausted {max_retries} retries for SPARQL query")


def parse_iso_date(val: Optional[str]) -> tuple[Optional[int], Optional[int], Optional[int]]:
    """Parse Wikidata ISO date string like '1940-10-09T00:00:00Z'."""
    if not val or not isinstance(val, str) or val.lower() == "nan":
        return None, None, None
    s = val.lstrip("+").strip()
    if s.startswith("-"):
        return None, None, None
    date_part = s.split("T")[0]
    parts = date_part.split("-")
    if len(parts) != 3:
        return None, None, None
    try:
        return int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError:
        return None, None, None


def extract_statement_records(raw_df: pd.DataFrame, query_utc: Optional[str] = None) -> pd.DataFrame:
    """
    Normalize raw SPARQL CSV rows into an un-deduplicated statement-level table preserving
    conflicting statements, raw values, statement identifiers, value kinds, precision,
    calendar model, and query timestamp.
    """
    ts = query_utc or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cols = [
        "id",
        "dob_statement_id",
        "dob",
        "dob_raw",
        "dob_value_kind",
        "dob_precision",
        "dob_calendar",
        "birth_year",
        "birth_month",
        "birth_day",
        "dod_statement_id",
        "dod",
        "dod_raw",
        "dod_value_kind",
        "dod_precision",
        "dod_calendar",
        "death_year",
        "death_month",
        "death_day",
        "sitelinks",
        "query_utc",
    ]
    if raw_df.empty:
        return pd.DataFrame(columns=cols)

    rows = []
    for row in raw_df.itertuples(index=False):
        qid = str(row.person).rsplit("/", 1)[-1]
        dob_v = getattr(row, "dob", None)
        dod_v = getattr(row, "dod", None)
        dob_r = getattr(row, "dobRaw", None)
        dod_r = getattr(row, "dodRaw", None)

        dob_raw_str = str(dob_r).strip() if pd.notna(dob_r) and str(dob_r).strip() != "" else None
        dod_raw_str = str(dod_r).strip() if pd.notna(dod_r) and str(dod_r).strip() != "" else None
        dob_str = str(dob_v).strip() if pd.notna(dob_v) and str(dob_v).strip() != "" else dob_raw_str
        dod_str = str(dod_v).strip() if pd.notna(dod_v) and str(dod_v).strip() != "" else dod_raw_str

        b_yr, b_mo, b_dy = parse_iso_date(dob_str)
        d_yr, d_mo, d_dy = parse_iso_date(dod_str)
        sl_raw = getattr(row, "sitelinks", None)
        sl_val = int(float(sl_raw)) if pd.notna(sl_raw) and str(sl_raw).strip() != "" else np.nan

        dob_stmt = getattr(row, "dobStmt", None)
        dod_stmt = getattr(row, "dodStmt", None)
        dob_stmt_id = str(dob_stmt).rsplit("/", 1)[-1] if pd.notna(dob_stmt) and str(dob_stmt).strip() else None
        dod_stmt_id = str(dod_stmt).rsplit("/", 1)[-1] if pd.notna(dod_stmt) and str(dod_stmt).strip() else None

        dob_vk = getattr(row, "dobValueKind", None)
        dod_vk = getattr(row, "dodValueKind", None)
        dob_p = getattr(row, "dobPrecision", None)
        dod_p = getattr(row, "dodPrecision", None)
        dob_c = getattr(row, "dobCalendar", None)
        dod_c = getattr(row, "dodCalendar", None)

        def _classify_vk(explicit_vk: Any, stmt_id: Optional[str], raw_s: Optional[str], parsed_yr: Optional[int]) -> Optional[str]:
            if pd.notna(explicit_vk) and str(explicit_vk).strip() != "":
                vk = str(explicit_vk).strip()
                if vk == "literal" and raw_s and ("/.well-known/genid/" in raw_s or "genid" in raw_s or raw_s.startswith("_:")):
                    return "somevalue"
                return vk
            if raw_s and ("/.well-known/genid/" in raw_s or "genid" in raw_s or raw_s.startswith("_:")):
                return "somevalue"
            if parsed_yr is not None:
                return "time"
            if stmt_id is not None:
                return "novalue"
            return "absent"

        rows.append(
            {
                "id": qid,
                "dob_statement_id": dob_stmt_id,
                "dob": dob_str,
                "dob_raw": dob_raw_str or dob_str,
                "dob_value_kind": _classify_vk(dob_vk, dob_stmt_id, dob_raw_str, b_yr),
                "dob_precision": int(float(dob_p)) if pd.notna(dob_p) and str(dob_p).strip() else np.nan,
                "dob_calendar": str(dob_c).rsplit("/", 1)[-1] if pd.notna(dob_c) and str(dob_c).strip() else None,
                "birth_year": b_yr if b_yr is not None else np.nan,
                "birth_month": b_mo if b_mo is not None else np.nan,
                "birth_day": b_dy if b_dy is not None else np.nan,
                "dod_statement_id": dod_stmt_id,
                "dod": dod_str,
                "dod_raw": dod_raw_str or dod_str,
                "dod_value_kind": _classify_vk(dod_vk, dod_stmt_id, dod_raw_str, d_yr),
                "dod_precision": int(float(dod_p)) if pd.notna(dod_p) and str(dod_p).strip() else np.nan,
                "dod_calendar": str(dod_c).rsplit("/", 1)[-1] if pd.notna(dod_c) and str(dod_c).strip() else None,
                "death_year": d_yr if d_yr is not None else np.nan,
                "death_month": d_mo if d_mo is not None else np.nan,
                "death_day": d_dy if d_dy is not None else np.nan,
                "sitelinks": sl_val,
                "query_utc": ts,
            }
        )
    return pd.DataFrame(rows)


def _deduplicate_person_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Canonical person-level deduplication rule used identically across unsplit queries,
    timeout-split child merges, and multi-decade assemblies: prefer higher date precision
    when precision columns exist, then non-1-January death dates, then earliest full death
    date (`death_year`, then full ISO `dod`), then earliest `dob`.
    """
    if df.empty:
        return df
    work = df.copy()
    has_prec_cols = ("dob_precision" in work.columns) or ("dod_precision" in work.columns)
    work["_dod_is_jan1"] = ((work["death_month"] == 1) & (work["death_day"] == 1)).astype(int)
    work["_dod_iso_sort"] = work["dod"].where(work["death_year"].notna(), other=np.nan)
    sort_cols = ["id", "_dod_is_jan1", "death_year", "_dod_iso_sort", "dob"]
    asc = [True, True, True, True, True]
    if has_prec_cols:
        dod_p = pd.to_numeric(work["dod_precision"], errors="coerce").fillna(0) if "dod_precision" in work.columns else 0
        dob_p = pd.to_numeric(work["dob_precision"], errors="coerce").fillna(0) if "dob_precision" in work.columns else 0
        work["_prec_rank"] = -(dod_p + dob_p)
        sort_cols = ["id", "_prec_rank", "_dod_is_jan1", "death_year", "_dod_iso_sort", "dob"]
        asc = [True, True, True, True, True, True]
    return (
        work.sort_values(by=sort_cols, ascending=asc, na_position="last")
        .drop(columns=[c for c in ["_dod_is_jan1", "_dod_iso_sort", "_prec_rank"] if c in work.columns])
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )


def clean_raw_df(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Normalize and deduplicate raw SPARQL CSV DataFrame into a person-level table."""
    has_prec = ("dobPrecision" in raw_df.columns) or ("dobValueKind" in raw_df.columns)
    stmt_df = extract_statement_records(raw_df)
    if stmt_df.empty:
        base_cols = [
            "id",
            "dob",
            "birth_year",
            "birth_month",
            "birth_day",
            "dod",
            "death_year",
            "death_month",
            "death_day",
            "sitelinks",
        ]
        if has_prec:
            base_cols.extend(
                [
                    "dob_statement_id",
                    "dob_raw",
                    "dob_value_kind",
                    "dob_precision",
                    "dob_calendar",
                    "dod_statement_id",
                    "dod_raw",
                    "dod_value_kind",
                    "dod_precision",
                    "dod_calendar",
                    "query_utc",
                ]
            )
        return pd.DataFrame(columns=base_cols)

    df = stmt_df.loc[stmt_df["birth_year"].notna()].copy()
    if df.empty:
        return df

    df["birth_year"] = df["birth_year"].astype(int)
    df["birth_month"] = df["birth_month"].astype(int)
    df["birth_day"] = df["birth_day"].astype(int)
    if df["sitelinks"].notna().all():
        df["sitelinks"] = df["sitelinks"].astype(int)

    keep_cols = [
        "id",
        "dob",
        "birth_year",
        "birth_month",
        "birth_day",
        "dod",
        "death_year",
        "death_month",
        "death_day",
        "sitelinks",
    ]
    if has_prec:
        keep_cols.extend(
            [
                "dob_statement_id",
                "dob_raw",
                "dob_value_kind",
                "dob_precision",
                "dob_calendar",
                "dod_statement_id",
                "dod_raw",
                "dod_value_kind",
                "dod_precision",
                "dod_calendar",
                "query_utc",
            ]
        )
    return _deduplicate_person_df(df).loc[:, keep_cols].reset_index(drop=True)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    df.to_csv(tmp, index=False)
    os.replace(tmp, path)


def _load_verified_subchunk(
    sub_cache: Path,
    sub_meta: Path,
    stmt_file: Path,
) -> Optional[pd.DataFrame]:
    """
    Verify subchunk CSV + metadata + corresponding statement CSV integrity before reuse.
    Returns cached DataFrame only if all files exist and row counts + SHA-256 hashes match.
    """
    if not (sub_cache.exists() and sub_meta.exists() and stmt_file.exists()):
        return None
    try:
        meta = json.loads(sub_meta.read_text(encoding="utf-8"))
        if _sha256_file(sub_cache) != meta.get("people_sha256"):
            return None
        if _sha256_file(stmt_file) != meta.get("stmt_sha256"):
            return None
        df_sub = pd.read_csv(sub_cache)
        df_stmt = pd.read_csv(stmt_file)
        if len(df_sub) != int(meta.get("n_people", -1)):
            return None
        if len(df_stmt) != int(meta.get("n_statements", -1)):
            return None
        return df_sub
    except Exception:
        return None


def fetch_range_recursive(
    start_year: int,
    end_year: int,
    min_sitelinks: int = 25,
    force: bool = False,
    include_precision: bool = False,
    statement_archive_dir: Optional[Path] = None,
    subchunk_dir: Optional[Path] = None,
    produced_stmt_files: Optional[list[Path]] = None,
) -> pd.DataFrame:
    """
    Fetch [start_year, end_year] with checksum-verified subchunk caching and pre-deduplication
    statement archival. If the query times out, splits into 5-year chunks (and smaller if needed),
    merging children under the identical deduplication precedence as unsplit ranges.
    """
    suffix = "_prec" if include_precision else ""
    sub_dir = subchunk_dir or SUB_DIR
    sub_cache = sub_dir / f"wikidata_birth_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    sub_meta = sub_dir / f"wikidata_birth_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.meta.json"
    stmt_dir = statement_archive_dir or STMT_DIR
    stmt_file = stmt_dir / f"wikidata_statements_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    raw_resp_file = stmt_dir / f"wikidata_raw_response_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    if not force:
        cached_sub = _load_verified_subchunk(sub_cache, sub_meta, stmt_file)
        if cached_sub is not None:
            print(f"  Using verified cached subchunk {sub_cache}")
            if produced_stmt_files is not None:
                produced_stmt_files.append(stmt_file)
            return cached_sub
        if sub_cache.exists() or sub_meta.exists():
            print(f"  [Cache incomplete or corrupted for {start_year}-{end_year}; re-fetching]")

    span = end_year - start_year + 1
    query = build_query(start_year, end_year, min_sitelinks, include_precision=include_precision)
    t0 = time.time()
    try:
        print(f"Fetching {start_year}-{end_year} (min_sitelinks={min_sitelinks}, precision={include_precision})...")
        query_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_df = execute_sparql_csv(query, include_precision=include_precision)
        stmt_dir.mkdir(parents=True, exist_ok=True)
        raw_df_stamped = raw_df.copy()
        raw_df_stamped["query_utc"] = query_utc
        _atomic_write_csv(raw_df_stamped, raw_resp_file)
        stmt_df = extract_statement_records(raw_df, query_utc=query_utc)
        _atomic_write_csv(stmt_df, stmt_file)
        if produced_stmt_files is not None:
            produced_stmt_files.append(stmt_file)
        df = clean_raw_df(raw_df)
        print(f"  -> {len(df):,} unique people ({len(stmt_df):,} statements) in {time.time() - t0:.1f}s")
        if span < 10:
            sub_dir.mkdir(parents=True, exist_ok=True)
            _atomic_write_csv(df, sub_cache)
            sub_meta_payload = {
                "start_year": start_year,
                "end_year": end_year,
                "n_people": len(df),
                "people_sha256": _sha256_file(sub_cache),
                "stmt_file": stmt_file.name,
                "n_statements": len(stmt_df),
                "stmt_sha256": _sha256_file(stmt_file),
            }
            _atomic_write_text(sub_meta, json.dumps(sub_meta_payload, indent=2))
        return df
    except QueryTimeoutError as exc:
        print(f"  [Timeout on {start_year}-{end_year} after {time.time() - t0:.1f}s]: {exc}")
        if span > 1:
            mid = start_year + 4 if span == 10 else start_year + (span // 2) - 1
            print(f"  -> Splitting {start_year}-{end_year} into {start_year}-{mid} and {mid + 1}-{end_year}")
            time.sleep(2.0)
            left = fetch_range_recursive(
                start_year,
                mid,
                min_sitelinks,
                force=force,
                include_precision=include_precision,
                statement_archive_dir=stmt_dir,
                subchunk_dir=sub_dir,
                produced_stmt_files=produced_stmt_files,
            )
            time.sleep(2.0)
            right = fetch_range_recursive(
                mid + 1,
                end_year,
                min_sitelinks,
                force=force,
                include_precision=include_precision,
                statement_archive_dir=stmt_dir,
                subchunk_dir=sub_dir,
                produced_stmt_files=produced_stmt_files,
            )
            combined = pd.concat([left, right], ignore_index=True)
            return _deduplicate_person_df(combined)
        raise RuntimeError(f"Single-year query {start_year} timed out") from exc


def audit_raw_conflicts(min_sitelinks: int = 25, out_path: Path = Path("outputs/qid_conflict_audit.csv")) -> dict:
    """
    Audit overlapping QIDs across cached decade files in data/raw/ and subchunk files
    in data/raw/subchunks/ without mutating the frozen combined dataset.
    """
    dec_dfs = []
    for p in sorted(RAW_DIR.glob(f"wikidata_birth_*_sl{min_sitelinks}.csv")):
        d = pd.read_csv(p)
        d["source_file"] = p.name
        d["source_layer"] = "decade"
        dec_dfs.append(d)

    sub_dfs = []
    for p in sorted(SUB_DIR.glob(f"wikidata_birth_*_sl{min_sitelinks}.csv")):
        d = pd.read_csv(p)
        d["source_file"] = p.name
        d["source_layer"] = "subchunk"
        sub_dfs.append(d)

    dec_all = pd.concat(dec_dfs, ignore_index=True) if dec_dfs else pd.DataFrame()
    sub_all = pd.concat(sub_dfs, ignore_index=True) if sub_dfs else pd.DataFrame()

    dec_dups = set(dec_all["id"][dec_all["id"].duplicated()].unique()) if not dec_all.empty else set()
    sub_dups = set(sub_all["id"][sub_all["id"].duplicated()].unique()) if not sub_all.empty else set()
    union_ids = sorted(dec_dups | sub_dups)

    combined_path = DATA_DIR / f"wikidata_combined_sl{min_sitelinks}.csv"
    frozen_map = {}
    if combined_path.exists():
        cdf = pd.read_csv(combined_path)
        frozen_map = cdf.set_index("id").to_dict(orient="index")

    both = pd.concat([dec_all, sub_all], ignore_index=True)
    records = []
    for qid in union_ids:
        sub = both[both["id"] == qid].copy()
        sub = sub.sort_values(by=["birth_year", "death_year", "dob"], na_position="last")
        earliest = sub.iloc[0]
        latest = sub.iloc[-1]
        frz = frozen_map.get(qid, {})
        records.append(
            {
                "id": qid,
                "conflict_type": (
                    "both" if (qid in dec_dups and qid in sub_dups)
                    else ("cross_decade" if qid in dec_dups else "subchunk_overlap")
                ),
                "n_raw_rows": len(sub),
                "source_files": ";".join(sorted(sub["source_file"].unique())),
                "earliest_dob": earliest["dob"],
                "earliest_birth_year": int(earliest["birth_year"]),
                "latest_dob": latest["dob"],
                "latest_birth_year": int(latest["birth_year"]),
                "frozen_dob": frz.get("dob"),
                "frozen_birth_year": frz.get("birth_year"),
                "frozen_dod": frz.get("dod"),
                "frozen_death_year": frz.get("death_year"),
                "frozen_sitelinks": frz.get("sitelinks"),
            }
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    audit_df = pd.DataFrame(records)
    audit_df.to_csv(out_path, index=False)
    summary = {
        "cross_decade_qids": len(dec_dups),
        "subchunk_overlap_qids": len(sub_dups),
        "overlap_between_sets": len(dec_dups & sub_dups),
        "union_qids": len(union_ids),
        "out_path": str(out_path),
    }
    print(
        f"Conflict audit saved to {out_path}: "
        f"cross_decade={summary['cross_decade_qids']}, "
        f"subchunk={summary['subchunk_overlap_qids']}, "
        f"overlap={summary['overlap_between_sets']}, "
        f"union={summary['union_qids']}"
    )
    return summary


def _parse_bool_flag(val: Any) -> Optional[bool]:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


def _adjudicate_live_dod(
    dods: list[str],
    redirects: list[str],
    entity_exists: bool,
    resolved_exists: bool,
) -> tuple[Any, str, str]:
    """Deterministically adjudicate entity presence, redirects, and multiple death dates for one QID."""
    if not entity_exists:
        return np.nan, "", "missing_entity"
    if redirects and not resolved_exists:
        return np.nan, "", "redirect_unresolved"
    clean_dods = sorted({str(d).strip() for d in dods if pd.notna(d) and str(d).strip() != ""})
    if not clean_dods:
        return np.nan, "", "redirected_living_or_no_p570" if redirects else "living_or_no_p570"

    iso_cands = []
    non_iso = []
    for d_str in clean_dods:
        yr, mo, dy = parse_iso_date(d_str)
        if yr is not None:
            is_jan1 = 1 if (mo == 1 and dy == 1) else 0
            iso_cands.append((is_jan1, d_str))
        else:
            non_iso.append(d_str)

    all_joined = ";".join(clean_dods)
    if iso_cands:
        iso_cands.sort(key=lambda t: (t[0], t[1]))
        chosen = iso_cands[0][1]
        if len(clean_dods) == 1:
            status = "redirected_single_dod" if redirects else "single_dod"
        else:
            status = "redirected_conflict_resolved_non_jan1_earliest" if redirects else "conflict_resolved_non_jan1_earliest"
        return chosen, all_joined, status
    return non_iso[0], all_joined, "non_iso_or_somevalue"


def write_backfill_manifest(
    min_sitelinks: int = 25,
    out_path: Path = Path("outputs/backfill_qid_manifest.csv"),
    execute_live: bool = False,
    wave_dir: Path = WAVE_DIR,
    wave_label: Optional[str] = None,
) -> pd.DataFrame:
    """
    Create the frozen baseline follow-up manifest of all 41,297 archived QIDs at `out_path`.
    When execute_live=True, query Wikidata with explicit existence checks and redirect traversal
    (`owl:sameAs+`) so merged items read claims from their canonical destination while keeping
    the original frozen ID, and archive raw + adjudicated wave outputs under `wave_dir`
    without modifying the frozen manifest.
    """
    combined_path = DATA_DIR / f"wikidata_combined_sl{min_sitelinks}.csv"
    df = pd.read_csv(combined_path)
    df["id"] = df["id"].astype(str)
    dod_s = df["dod"].astype("string").fillna("")
    genid_mask = dod_s.str.contains("genid|\\.well-known", case=False, regex=True)
    valid_death = df["death_year"].notna() & ~genid_mask
    before_birth = valid_death & (df["death_year"] < df["birth_year"])
    manifest = pd.DataFrame(
        {
            "id": df["id"],
            "frozen_dob": df["dob"],
            "frozen_birth_year": df["birth_year"],
            "frozen_dod": df["dod"],
            "frozen_death_year": df["death_year"],
            "frozen_sitelinks": df["sitelinks"],
            "in_eligible_cohort": ~(genid_mask | before_birth),
            "exclusion_reason": np.where(
                genid_mask, "genid_dod", np.where(before_birth, "death_before_birth", "")
            ),
        }
    ).sort_values("id").reset_index(drop=True)

    if not execute_live:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest.to_csv(out_path, index=False)
        print(
            f"Backfill QID manifest saved to {out_path}: "
            f"total={len(manifest):,}, eligible={int(manifest['in_eligible_cohort'].sum()):,}"
        )
        return manifest

    if not out_path.exists():
        out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest.to_csv(out_path, index=False)

    wave_ts = wave_label or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    wave_dir.mkdir(parents=True, exist_ok=True)
    raw_frames = []
    live_bucket: dict[str, dict[str, Any]] = {}
    qids = manifest["id"].tolist()

    for start in range(0, len(qids), 400):
        batch = qids[start : start + 400]
        values = " ".join(f"wd:{q}" for q in batch)
        q = f"""
SELECT ?person ?exists ?redirect ?resolvedExists ?dob ?dod ?sitelinks WHERE {{
  VALUES ?person {{ {values} }}
  BIND(EXISTS {{ ?person ?anyP ?anyO }} AS ?exists)
  OPTIONAL {{
    ?person owl:sameAs+ ?redirect .
    FILTER NOT EXISTS {{ ?redirect owl:sameAs ?nextRedirect . }}
  }}
  BIND(COALESCE(?redirect, ?person) AS ?resolved)
  BIND(EXISTS {{ ?resolved ?rP ?rO }} AS ?resolvedExists)
  OPTIONAL {{ ?resolved wdt:P569 ?dob . }}
  OPTIONAL {{ ?resolved wdt:P570 ?dod . }}
  OPTIONAL {{ ?resolved wikibase:sitelinks ?sitelinks . }}
}}
"""
        res = execute_sparql_csv(q, include_precision=False, allow_optional_cols=True)
        res_copy = res.copy()
        res_copy["query_utc"] = wave_ts
        raw_frames.append(res_copy)
        for row in res.itertuples(index=False):
            qid = str(row.person).rsplit("/", 1)[-1]
            b = live_bucket.setdefault(
                qid,
                {
                    "exists_flags": [],
                    "resolved_flags": [],
                    "dods": [],
                    "dobs": [],
                    "redirects": [],
                    "sitelinks": [],
                },
            )
            ex_flag = _parse_bool_flag(getattr(row, "exists", None))
            re_flag = _parse_bool_flag(getattr(row, "resolvedExists", None))
            if ex_flag is not None:
                b["exists_flags"].append(ex_flag)
            if re_flag is not None:
                b["resolved_flags"].append(re_flag)
            dod_val = getattr(row, "dod", None)
            dob_val = getattr(row, "dob", None)
            red_val = getattr(row, "redirect", None)
            sl_val = getattr(row, "sitelinks", None)
            if pd.notna(dod_val) and str(dod_val).strip():
                b["dods"].append(str(dod_val).strip())
            if pd.notna(dob_val) and str(dob_val).strip():
                b["dobs"].append(str(dob_val).strip())
            if pd.notna(red_val) and str(red_val).strip():
                b["redirects"].append(str(red_val).rsplit("/", 1)[-1])
            if pd.notna(sl_val) and str(sl_val).strip():
                b["sitelinks"].append(int(float(sl_val)))
        time.sleep(0.5)

    raw_wave_path = wave_dir / f"backfill_wave_{wave_ts}_statements.csv"
    if raw_frames:
        pd.concat(raw_frames, ignore_index=True).to_csv(raw_wave_path, index=False)

    wave_df = manifest.copy()
    chosen_dods, all_dods, adj_statuses, redir_col, ret_col, res_col, sl_col, dob_all_col = [], [], [], [], [], [], [], []
    for qid in wave_df["id"]:
        in_res = qid in live_bucket
        b = live_bucket.get(
            qid,
            {"exists_flags": [], "resolved_flags": [], "dods": [], "dobs": [], "redirects": [], "sitelinks": []},
        )
        red_list = sorted(set(b["redirects"]))
        has_any_claim = bool(b["dods"] or b["dobs"] or red_list or b["sitelinks"])
        if not in_res:
            entity_exists = False
        elif b["exists_flags"]:
            entity_exists = any(b["exists_flags"]) or has_any_claim
        else:
            entity_exists = has_any_claim

        if b["resolved_flags"]:
            resolved_exists = any(b["resolved_flags"]) or bool(b["dods"] or b["dobs"] or b["sitelinks"])
        else:
            resolved_exists = bool(b["dods"] or b["dobs"] or b["sitelinks"]) or (entity_exists and not red_list)

        chosen_dod, joined_dods, status = _adjudicate_live_dod(
            b["dods"], red_list, entity_exists=entity_exists, resolved_exists=resolved_exists
        )
        chosen_dods.append(chosen_dod)
        all_dods.append(joined_dods)
        adj_statuses.append(status)
        redir_col.append(";".join(red_list))
        ret_col.append(bool(entity_exists))
        res_col.append(bool(resolved_exists))
        sl_col.append(max(b["sitelinks"]) if b["sitelinks"] else np.nan)
        dob_all_col.append(";".join(sorted(set(b["dobs"]))))

    wave_df["wave_utc"] = wave_ts
    wave_df["live_returned"] = ret_col
    wave_df["live_entity_resolved"] = res_col
    wave_df["live_redirect"] = redir_col
    wave_df["live_dobs_all"] = dob_all_col
    wave_df["live_dod"] = chosen_dods
    wave_df["live_dods_all"] = all_dods
    wave_df["live_dod_adjudication"] = adj_statuses
    wave_df["live_sitelinks"] = sl_col

    wave_out_path = wave_dir / f"backfill_wave_{wave_ts}.csv"
    wave_df.to_csv(wave_out_path, index=False)
    print(
        f"Live backfill wave archived separately to {wave_out_path} "
        f"(raw statements: {raw_wave_path}; frozen manifest preserved at {out_path})"
    )
    return wave_df


def _resolve_wave_root(
    base_root: Optional[Path],
    wave_label: Optional[str],
    min_sitelinks: int,
    suffix: str,
    resume: bool,
    force: bool,
    start_decade: int,
    end_decade: int,
    include_precision: bool,
) -> tuple[str, Path, Path]:
    """
    Resolve an isolated directory `<base_root>/<wave_ts>` for a cohort pull, enforcing
    strict separation between fresh collections and `--resume` (requiring an existing wave
    with matching collection settings and non-completed status), while protecting DATA_DIR.
    """
    root_dir = Path(base_root) if base_root is not None else COHORT_WAVE_DIR
    if resume:
        if not wave_label:
            raise ValueError("--resume requires an explicit --wave-label naming an existing incomplete wave.")
        if wave_label in (".", "..") or Path(wave_label).name != wave_label or "/" in wave_label or "\\" in wave_label:
            raise ValueError(f"Invalid wave_label: {wave_label!r}")
        wave_ts = wave_label
        run_root = root_dir / wave_ts
        meta_path = run_root / "wave_metadata.json"
        if not run_root.exists() or not meta_path.exists():
            raise FileNotFoundError(
                f"Cannot resume unknown or uninitialized wave {run_root}: wave_metadata.json not found."
            )
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        requested = {
            "start_decade": int(start_decade),
            "end_decade": int(end_decade),
            "min_sitelinks": int(min_sitelinks),
            "include_precision": bool(include_precision),
        }
        recorded = {
            "start_decade": int(meta["start_decade"]),
            "end_decade": int(meta["end_decade"]),
            "min_sitelinks": int(meta["min_sitelinks"]),
            "include_precision": bool(meta["include_precision"]),
        }
        if requested != recorded:
            raise ValueError(
                f"Cannot resume wave {wave_ts} with mismatched settings: "
                f"recorded={recorded}, requested={requested}."
            )
        if meta.get("status") == "completed" and not force:
            raise RuntimeError(
                f"Wave {wave_ts} at {run_root} is already marked completed; refusing to overwrite on --resume."
            )
    else:
        if wave_label is not None:
            if wave_label in ("", ".", "..") or Path(wave_label).name != wave_label or "/" in wave_label or "\\" in wave_label:
                raise ValueError(f"Invalid wave_label: {wave_label!r}")
            wave_ts = wave_label
            run_root = root_dir / wave_ts
            if run_root.exists() and any(run_root.iterdir()) and not force:
                raise FileExistsError(
                    f"Wave root {run_root} already exists. Pass a distinct --wave-label for a new collection, "
                    "--resume to continue an interrupted wave, or --force to re-fetch within that wave directory."
                )
        else:
            base_ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            wave_ts = base_ts
            run_root = root_dir / wave_ts
            counter = 2
            while run_root.exists():
                wave_ts = f"{base_ts}_{counter}"
                run_root = root_dir / wave_ts
                counter += 1
        meta_path = run_root / "wave_metadata.json"

    canon_csv = (DATA_DIR / f"wikidata_combined_sl{min_sitelinks}.csv").resolve()
    target_csv = (run_root / f"wikidata_combined_sl{min_sitelinks}{suffix}.csv").resolve()
    if run_root.resolve() == DATA_DIR.resolve() or target_csv == canon_csv:
        raise RuntimeError(f"Refusing to overwrite protected canonical location {DATA_DIR}")
    return wave_ts, run_root, meta_path


def _load_verified_decade(
    cache_path: Path,
    prov_path: Path,
    run_stmt_dir: Path,
) -> Optional[tuple[pd.DataFrame, list[Path]]]:
    """Verify decade people CSV + provenance + all leaf statement files & hashes before resume reuse."""
    if not (cache_path.exists() and prov_path.exists()):
        return None
    try:
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        if _sha256_file(cache_path) != prov.get("people_sha256"):
            return None
        df_dec = pd.read_csv(cache_path)
        if len(df_dec) != int(prov.get("n_people", -1)):
            return None

        stmt_entries = prov.get("statement_files", [])
        if not stmt_entries:
            return None
        stmt_paths: list[Path] = []
        total_stmt_rows = 0
        for entry in stmt_entries:
            if isinstance(entry, dict):
                fname = entry["name"]
                exp_rows = int(entry["n_rows"])
                exp_sha = entry["sha256"]
            else:
                # Backwards-compat for plain filename strings requires full row-sum check below
                fname, exp_rows, exp_sha = str(entry), None, None
            sp = run_stmt_dir / fname
            if not sp.exists():
                return None
            if exp_sha is not None and _sha256_file(sp) != exp_sha:
                return None
            n_r = len(pd.read_csv(sp))
            if exp_rows is not None and n_r != exp_rows:
                return None
            total_stmt_rows += n_r
            stmt_paths.append(sp)
        if total_stmt_rows != int(prov.get("expected_statement_rows", -1)):
            return None
        return df_dec, stmt_paths
    except Exception:
        return None


def run_cohort_pull(
    start_decade: int = 1880,
    end_decade: int = 2000,
    min_sitelinks: int = 25,
    force: bool = False,
    include_precision: bool = False,
    output_root: Optional[Path] = None,
    wave_label: Optional[str] = None,
    resume: bool = False,
) -> dict[str, Any]:
    """
    Execute a birth-decade cohort pull into `<root>/<wave_label>`, recording wave settings/status
    and per-decade SHA-256 provenance so `--resume` binds strictly to existing waves with matching
    settings and recovers incomplete partial caches safely.
    """
    suffix = "_prec" if include_precision else ""
    wave_ts, run_root, meta_path = _resolve_wave_root(
        base_root=output_root,
        wave_label=wave_label,
        min_sitelinks=min_sitelinks,
        suffix=suffix,
        resume=resume,
        force=force,
        start_decade=start_decade,
        end_decade=end_decade,
        include_precision=include_precision,
    )
    run_raw_dir = run_root / "raw"
    run_sub_dir = run_raw_dir / "subchunks"
    run_stmt_dir = run_raw_dir / "statements"
    run_raw_dir.mkdir(parents=True, exist_ok=True)
    run_sub_dir.mkdir(parents=True, exist_ok=True)
    run_stmt_dir.mkdir(parents=True, exist_ok=True)

    # Record initial wave metadata BEFORE issuing queries so an interrupted run can be resumed cleanly
    wave_meta = {
        "wave_label": wave_ts,
        "start_decade": int(start_decade),
        "end_decade": int(end_decade),
        "min_sitelinks": int(min_sitelinks),
        "include_precision": bool(include_precision),
        "status": "in_progress",
        "started_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    _atomic_write_text(meta_path, json.dumps(wave_meta, indent=2))

    all_dfs = []
    produced_stmt_files: list[Path] = []

    for decade in range(start_decade, end_decade + 1, 10):
        end_yr = decade + 9
        cache_path = run_raw_dir / f"wikidata_birth_{decade}_{end_yr}_sl{min_sitelinks}{suffix}.csv"
        prov_path = run_raw_dir / f"wikidata_birth_{decade}_{end_yr}_sl{min_sitelinks}{suffix}.provenance.json"

        verified = None
        if resume and not force:
            verified = _load_verified_decade(cache_path, prov_path, run_stmt_dir)
            if verified is not None:
                df_dec, stmt_paths = verified
                print(f"Resuming verified {cache_path} ({len(stmt_paths)} statement file(s))")
                produced_stmt_files.extend(stmt_paths)
            elif cache_path.exists() or prov_path.exists():
                print(f"  [Decade cache incomplete/corrupted for {decade}-{end_yr}; rebuilding]")

        if verified is None:
            dec_stmt_files: list[Path] = []
            # When rebuilding an incomplete decade on resume, let fetch_range_recursive use any VERIFIED
            # complete subchunk caches (skipping corrupted/missing subchunks cleanly).
            df_dec = fetch_range_recursive(
                decade,
                end_yr,
                min_sitelinks=min_sitelinks,
                force=force,
                include_precision=include_precision,
                statement_archive_dir=run_stmt_dir,
                subchunk_dir=run_sub_dir,
                produced_stmt_files=dec_stmt_files,
            )
            unique_dec_stmts = list(dict.fromkeys(dec_stmt_files))
            stmt_entries = []
            expected_stmt_rows = 0
            for sp in unique_dec_stmts:
                if not sp.exists():
                    raise RuntimeError(f"Expected statement archive missing after fetch: {sp}")
                n_r = len(pd.read_csv(sp))
                expected_stmt_rows += n_r
                stmt_entries.append({"name": sp.name, "n_rows": n_r, "sha256": _sha256_file(sp)})

            _atomic_write_csv(df_dec, cache_path)
            prov_payload = {
                "decade_start": decade,
                "decade_end": end_yr,
                "n_people": len(df_dec),
                "people_sha256": _sha256_file(cache_path),
                "statement_files": stmt_entries,
                "expected_statement_rows": expected_stmt_rows,
            }
            _atomic_write_text(prov_path, json.dumps(prov_payload, indent=2))
            produced_stmt_files.extend(unique_dec_stmts)
            print(f"  -> Saved cache to {cache_path}")
            time.sleep(2.0)
        all_dfs.append(df_dec)

    combined = _deduplicate_person_df(pd.concat(all_dfs, ignore_index=True))

    stmt_combined_path: Optional[Path] = None
    unique_stmt_files = list(dict.fromkeys(produced_stmt_files))
    if unique_stmt_files:
        all_stmts = pd.concat([pd.read_csv(p) for p in unique_stmt_files], ignore_index=True)
        stmt_combined_path = run_stmt_dir / f"wikidata_statements_combined_sl{min_sitelinks}{suffix}.csv"
        _atomic_write_csv(all_stmts, stmt_combined_path)
        print(f"Pre-deduplication statement archive saved to: {stmt_combined_path} ({len(all_stmts):,} rows)")

    combined_path = run_root / f"wikidata_combined_sl{min_sitelinks}{suffix}.csv"
    _atomic_write_csv(combined, combined_path)
    wave_meta["status"] = "completed"
    wave_meta["completed_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    wave_meta["n_people"] = len(combined)
    wave_meta["combined_sha256"] = _sha256_file(combined_path)
    wave_meta["stmt_combined_sha256"] = _sha256_file(stmt_combined_path) if stmt_combined_path else None
    _atomic_write_text(meta_path, json.dumps(wave_meta, indent=2))

    print(f"\nDone! Total unique individuals cached: {len(combined):,}")
    print(f"Isolated cohort wave file written to: {combined_path}")
    return {
        "wave_ts": wave_ts,
        "run_root": run_root,
        "combined_path": combined_path,
        "stmt_combined_path": stmt_combined_path,
        "n_people": len(combined),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull and cache Wikidata notable humans by birth decade.")
    parser.add_argument("--start-decade", type=int, default=1880)
    parser.add_argument("--end-decade", type=int, default=2000)
    parser.add_argument("--min-sitelinks", type=int, default=25)
    parser.add_argument("--force", action="store_true", help="Re-fetch even if cached CSV exists")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume an interrupted cohort wave matching --wave-label using verified decade provenance.",
    )
    parser.add_argument(
        "--include-precision",
        action="store_true",
        help="Also extract timePrecision, timeCalendarModel, statement IDs, and value kinds via psv: nodes.",
    )
    parser.add_argument(
        "--audit-conflicts",
        action="store_true",
        help="Audit overlapping QIDs across cached decade and subchunk files without re-fetching.",
    )
    parser.add_argument(
        "--backfill-qids",
        action="store_true",
        help="Write frozen QID follow-up manifest to outputs/backfill_qid_manifest.csv.",
    )
    parser.add_argument(
        "--execute-backfill",
        action="store_true",
        help="With --backfill-qids, query Wikidata for live dod/sitelinks updates on frozen QIDs.",
    )
    parser.add_argument(
        "--wave-label",
        type=str,
        default=None,
        help="Optional label for isolated cohort/backfill wave folders under --output-root or data/cohort_waves/.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Optional parent root directory for isolated cohort-entry waves (<output-root>/<wave-label>/; defaults to data/cohort_waves/).",
    )
    args = parser.parse_args()

    if args.audit_conflicts:
        audit_raw_conflicts(min_sitelinks=args.min_sitelinks)
    if args.backfill_qids:
        write_backfill_manifest(
            min_sitelinks=args.min_sitelinks,
            execute_live=args.execute_backfill,
            wave_label=args.wave_label,
        )
    if args.audit_conflicts or args.backfill_qids:
        return

    run_cohort_pull(
        start_decade=args.start_decade,
        end_decade=args.end_decade,
        min_sitelinks=args.min_sitelinks,
        force=args.force,
        include_precision=args.include_precision,
        output_root=args.output_root,
        wave_label=args.wave_label,
        resume=args.resume,
    )


if __name__ == "__main__":
    main()

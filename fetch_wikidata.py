"""
Fetch notable human birth/death records from Wikidata SPARQL endpoint
in birth-decade chunks, with exponential backoff, automatic splitting
into 5-year (or smaller) chunks on timeout, and local CSV caching.
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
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
SELECT ?person ?dobStmt ?dob ?dobValueKind ?dobPrecision ?dobCalendar ?dodStmt ?dod ?dodValueKind ?dodPrecision ?dodCalendar ?sitelinks WHERE {{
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
  BIND(IF(BOUND(?dob), "time", IF(isBlank(?dobRaw), "somevalue", IF(BOUND(?dobRaw), "literal", "novalue"))) AS ?dobValueKind)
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
    BIND(IF(BOUND(?dod), "time", IF(isBlank(?dodRaw), "somevalue", IF(BOUND(?dodRaw), "literal", "novalue"))) AS ?dodValueKind)
  }}
}}
"""


PREC_HEADER = (
    "person,dobStmt,dob,dobValueKind,dobPrecision,dobCalendar,"
    "dodStmt,dod,dodValueKind,dodPrecision,dodCalendar,sitelinks"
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
    if allow_optional_cols:
        header_cols = [c.strip() for c in header.split(",")] if header != "EMPTY" else []
        if "person" not in header_cols:
            raise RuntimeError(f"Unexpected CSV header: {header}")
        expected_cols = len(header_cols)
    else:
        expected_header = PREC_HEADER if include_precision else "person,dob,dod,sitelinks"
        expected_cols = 12 if include_precision else 4
        if header != expected_header:
            raise RuntimeError(f"Unexpected CSV header: {header}")

    if len(lines) > 1:
        last_parts = lines[-1].split(",")
        if len(last_parts) != expected_cols:
            raise QueryTimeoutError(f"Truncated final CSV row: {lines[-1]!r}")
        last_val = last_parts[-1].strip()
        if last_val != "" or not allow_optional_cols:
            if last_val == "" and allow_optional_cols:
                pass
            else:
                try:
                    int(last_val)
                except ValueError as exc:
                    raise QueryTimeoutError(f"Invalid final sitelinks in CSV row: {lines[-1]!r}") from exc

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
    conflicting statements, statement identifiers, value kinds, precision, calendar model,
    and query timestamp.
    """
    ts = query_utc or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if raw_df.empty:
        return pd.DataFrame(
            columns=[
                "id",
                "dob_statement_id",
                "dob",
                "dob_value_kind",
                "dob_precision",
                "dob_calendar",
                "birth_year",
                "birth_month",
                "birth_day",
                "dod_statement_id",
                "dod",
                "dod_value_kind",
                "dod_precision",
                "dod_calendar",
                "death_year",
                "death_month",
                "death_day",
                "sitelinks",
                "query_utc",
            ]
        )

    rows = []
    for row in raw_df.itertuples(index=False):
        qid = str(row.person).rsplit("/", 1)[-1]
        dob_raw = getattr(row, "dob", None)
        dod_raw = getattr(row, "dod", None)
        dob_str = str(dob_raw) if pd.notna(dob_raw) and str(dob_raw).strip() != "" else None
        dod_str = str(dod_raw) if pd.notna(dod_raw) and str(dod_raw).strip() != "" else None
        b_yr, b_mo, b_dy = parse_iso_date(dob_str)
        d_yr, d_mo, d_dy = parse_iso_date(dod_str)
        sl_raw = getattr(row, "sitelinks", None)
        sl_val = int(float(sl_raw)) if pd.notna(sl_raw) and str(sl_raw).strip() != "" else np.nan

        dob_stmt = getattr(row, "dobStmt", None)
        dod_stmt = getattr(row, "dodStmt", None)
        dob_vk = getattr(row, "dobValueKind", None)
        dod_vk = getattr(row, "dodValueKind", None)
        dob_p = getattr(row, "dobPrecision", None)
        dod_p = getattr(row, "dodPrecision", None)
        dob_c = getattr(row, "dobCalendar", None)
        dod_c = getattr(row, "dodCalendar", None)

        rows.append(
            {
                "id": qid,
                "dob_statement_id": str(dob_stmt).rsplit("/", 1)[-1] if pd.notna(dob_stmt) and str(dob_stmt).strip() else None,
                "dob": dob_str,
                "dob_value_kind": str(dob_vk) if pd.notna(dob_vk) and str(dob_vk).strip() else ("time" if b_yr is not None else None),
                "dob_precision": int(float(dob_p)) if pd.notna(dob_p) and str(dob_p).strip() else np.nan,
                "dob_calendar": str(dob_c).rsplit("/", 1)[-1] if pd.notna(dob_c) and str(dob_c).strip() else None,
                "birth_year": b_yr if b_yr is not None else np.nan,
                "birth_month": b_mo if b_mo is not None else np.nan,
                "birth_day": b_dy if b_dy is not None else np.nan,
                "dod_statement_id": str(dod_stmt).rsplit("/", 1)[-1] if pd.notna(dod_stmt) and str(dod_stmt).strip() else None,
                "dod": dod_str,
                "dod_value_kind": (
                    str(dod_vk)
                    if pd.notna(dod_vk) and str(dod_vk).strip()
                    else ("somevalue" if dod_str and ("genid" in dod_str or ".well-known" in dod_str) else ("time" if d_yr is not None else None))
                ),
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
            base_cols.extend(["dob_precision", "dob_calendar", "dod_precision", "dod_calendar", "dod_value_kind"])
        return pd.DataFrame(columns=base_cols)

    df = stmt_df.loc[stmt_df["birth_year"].notna()].copy()
    if df.empty:
        return df

    df["birth_year"] = df["birth_year"].astype(int)
    df["birth_month"] = df["birth_month"].astype(int)
    df["birth_day"] = df["birth_day"].astype(int)
    if df["sitelinks"].notna().all():
        df["sitelinks"] = df["sitelinks"].astype(int)

    df["_dod_is_jan1"] = ((df["death_month"] == 1) & (df["death_day"] == 1)).astype(int)
    sort_cols = ["id", "_dod_is_jan1", "death_year", "dob"]
    asc = [True, True, True, True]
    if has_prec:
        # Prefer higher date precision before falling back to Jan-1 tiebreak.
        df["_prec_rank"] = -(df["dod_precision"].fillna(0) + df["dob_precision"].fillna(0))
        sort_cols = ["id", "_prec_rank", "_dod_is_jan1", "death_year", "dob"]
        asc = [True, True, True, True, True]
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
                "dob_value_kind",
                "dob_precision",
                "dob_calendar",
                "dod_statement_id",
                "dod_value_kind",
                "dod_precision",
                "dod_calendar",
                "query_utc",
            ]
        )
    df = (
        df.sort_values(by=sort_cols, ascending=asc, na_position="last")
        .drop(columns=[c for c in ["_dod_is_jan1", "_prec_rank"] if c in df.columns])
        .drop_duplicates(subset=["id"], keep="first")
        .loc[:, keep_cols]
        .reset_index(drop=True)
    )
    return df


def fetch_range_recursive(
    start_year: int,
    end_year: int,
    min_sitelinks: int = 25,
    force: bool = False,
    include_precision: bool = False,
    statement_archive_dir: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Fetch [start_year, end_year] with subchunk caching and pre-deduplication statement
    archival. If the query times out, splits into 5-year chunks (and smaller if needed).
    """
    suffix = "_prec" if include_precision else ""
    sub_cache = SUB_DIR / f"wikidata_birth_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    stmt_dir = statement_archive_dir or STMT_DIR
    stmt_file = stmt_dir / f"wikidata_statements_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    raw_resp_file = stmt_dir / f"wikidata_raw_response_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    if sub_cache.exists() and not force:
        print(f"  Using cached subchunk {sub_cache}")
        return pd.read_csv(sub_cache)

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
        raw_df_stamped.to_csv(raw_resp_file, index=False)
        stmt_df = extract_statement_records(raw_df, query_utc=query_utc)
        stmt_df.to_csv(stmt_file, index=False)
        df = clean_raw_df(raw_df)
        print(f"  -> {len(df):,} unique people ({len(stmt_df):,} statements) in {time.time() - t0:.1f}s")
        if span < 10:
            SUB_DIR.mkdir(parents=True, exist_ok=True)
            df.to_csv(sub_cache, index=False)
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
            )
            time.sleep(2.0)
            right = fetch_range_recursive(
                mid + 1,
                end_year,
                min_sitelinks,
                force=force,
                include_precision=include_precision,
                statement_archive_dir=stmt_dir,
            )
            combined = pd.concat([left, right], ignore_index=True)
            sort_cols = ["id"]
            if "death_year" in combined.columns and "dob" in combined.columns:
                combined["_dod_is_jan1"] = ((combined.get("death_month") == 1) & (combined.get("death_day") == 1)).astype(int)
                sort_cols = ["id", "_dod_is_jan1", "death_year", "dob"]
            out_df = (
                combined.sort_values(by=sort_cols, ascending=True, na_position="last")
                .drop(columns=[c for c in ["_dod_is_jan1"] if c in combined.columns])
                .drop_duplicates(subset=["id"], keep="first")
                .reset_index(drop=True)
            )
            return out_df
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


def _adjudicate_live_dod(dods: list[str], redirects: list[str], returned: bool) -> tuple[Any, str, str]:
    """Deterministically adjudicate multiple returned death dates for one QID."""
    if not returned:
        return np.nan, "", "missing_not_returned"
    if redirects:
        if not dods:
            return np.nan, "", "redirected_without_dod"
    clean_dods = sorted({str(d).strip() for d in dods if pd.notna(d) and str(d).strip() != ""})
    if not clean_dods:
        return np.nan, "", "redirected_no_dod" if redirects else "living_or_no_p570"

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
            status = "conflict_resolved_non_jan1_earliest"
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
    When execute_live=True, query Wikidata for live dob/dod/sitelinks/redirect updates,
    save raw returned statements + deterministic adjudicated comparisons to a separate
    dated wave destination under `wave_dir` without overwriting the frozen manifest.
    """
    combined_path = DATA_DIR / f"wikidata_combined_sl{min_sitelinks}.csv"
    df = pd.read_csv(combined_path)
    df["id"] = df["id"].astype(str)
    dod_s = df["dod"].fillna("").astype(str)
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
SELECT ?person ?redirect ?dob ?dod ?sitelinks WHERE {{
  VALUES ?person {{ {values} }}
  OPTIONAL {{ ?person owl:sameAs ?redirect . }}
  OPTIONAL {{ ?person wdt:P569 ?dob. }}
  OPTIONAL {{ ?person wdt:P570 ?dod. }}
  OPTIONAL {{ ?person wikibase:sitelinks ?sitelinks. }}
}}
"""
        res = execute_sparql_csv(q, include_precision=False, allow_optional_cols=True)
        res_copy = res.copy()
        res_copy["query_utc"] = wave_ts
        raw_frames.append(res_copy)
        for row in res.itertuples(index=False):
            qid = str(row.person).rsplit("/", 1)[-1]
            b = live_bucket.setdefault(
                qid, {"dods": [], "dobs": [], "redirects": [], "sitelinks": []}
            )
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
    chosen_dods, all_dods, adj_statuses, redir_col, ret_col, sl_col, dob_all_col = [], [], [], [], [], [], []
    for qid in wave_df["id"]:
        returned = qid in live_bucket
        b = live_bucket.get(qid, {"dods": [], "dobs": [], "redirects": [], "sitelinks": []})
        red_list = sorted(set(b["redirects"]))
        chosen_dod, joined_dods, status = _adjudicate_live_dod(b["dods"], red_list, returned)
        chosen_dods.append(chosen_dod)
        all_dods.append(joined_dods)
        adj_statuses.append(status)
        redir_col.append(";".join(red_list))
        ret_col.append(returned)
        sl_col.append(max(b["sitelinks"]) if b["sitelinks"] else np.nan)
        dob_all_col.append(";".join(sorted(set(b["dobs"]))))

    wave_df["wave_utc"] = wave_ts
    wave_df["live_returned"] = ret_col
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull and cache Wikidata notable humans by birth decade.")
    parser.add_argument("--start-decade", type=int, default=1880)
    parser.add_argument("--end-decade", type=int, default=2000)
    parser.add_argument("--min-sitelinks", type=int, default=25)
    parser.add_argument("--force", action="store_true", help="Re-fetch even if cached CSV exists")
    parser.add_argument(
        "--include-precision",
        action="store_true",
        help="Also extract timePrecision and timeCalendarModel via psv: nodes (writes *_prec.csv).",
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
        help="Optional label for dated live backfill wave files under outputs/backfill_waves/.",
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

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    all_dfs = []
    suffix = "_prec" if args.include_precision else ""

    for decade in range(args.start_decade, args.end_decade + 1, 10):
        end_yr = decade + 9
        cache_path = RAW_DIR / f"wikidata_birth_{decade}_{end_yr}_sl{args.min_sitelinks}{suffix}.csv"
        if cache_path.exists() and not args.force:
            print(f"Using cached {cache_path}")
            df_dec = pd.read_csv(cache_path)
        else:
            df_dec = fetch_range_recursive(
                decade,
                end_yr,
                min_sitelinks=args.min_sitelinks,
                force=args.force,
                include_precision=args.include_precision,
            )
            df_dec.to_csv(cache_path, index=False)
            print(f"  -> Saved cache to {cache_path}")
            time.sleep(2.0)
        all_dfs.append(df_dec)

    combined = pd.concat(all_dfs, ignore_index=True)
    combined["_dod_is_jan1"] = ((combined["death_month"] == 1) & (combined["death_day"] == 1)).astype(int)
    sort_cols = ["id", "_dod_is_jan1", "death_year", "dob"]
    asc = [True, True, True, True]
    if args.include_precision and "dod_precision" in combined.columns:
        combined["_prec_rank"] = -(combined["dod_precision"].fillna(0) + combined["dob_precision"].fillna(0))
        sort_cols = ["id", "_prec_rank", "_dod_is_jan1", "death_year", "dob"]
        asc = [True, True, True, True, True]
    combined = (
        combined.sort_values(by=sort_cols, ascending=asc, na_position="last")
        .drop(columns=[c for c in ["_dod_is_jan1", "_prec_rank"] if c in combined.columns])
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )

    stmt_files = sorted(STMT_DIR.glob(f"wikidata_statements_*_sl{args.min_sitelinks}{suffix}.csv"))
    stmt_files = [p for p in stmt_files if "_combined_" not in p.name]
    if stmt_files:
        all_stmts = pd.concat([pd.read_csv(p) for p in stmt_files], ignore_index=True)
        stmt_combined_path = STMT_DIR / f"wikidata_statements_combined_sl{args.min_sitelinks}{suffix}.csv"
        all_stmts.to_csv(stmt_combined_path, index=False)
        print(f"Pre-deduplication statement archive saved to: {stmt_combined_path} ({len(all_stmts):,} rows)")

    combined_path = DATA_DIR / f"wikidata_combined_sl{args.min_sitelinks}{suffix}.csv"
    combined.to_csv(combined_path, index=False)
    print(f"\nDone! Total unique individuals cached: {len(combined):,}")
    print(f"Combined file written to: {combined_path}")


if __name__ == "__main__":
    main()

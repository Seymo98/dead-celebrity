"""
Fetch notable human birth/death records from Wikidata SPARQL endpoint
in birth-decade chunks, with exponential backoff, automatic splitting
into 5-year (or smaller) chunks on timeout, and local CSV caching.
"""

from __future__ import annotations

import argparse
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
SELECT ?person ?dob ?dobPrecision ?dobCalendar ?dod ?dodPrecision ?dodCalendar ?sitelinks WHERE {{
  ?person wikibase:sitelinks ?sitelinks .
  hint:Prior hint:rangeSafe true .
  FILTER(?sitelinks >= {min_sitelinks})
  ?person wdt:P31 wd:Q5;
          p:P569 ?dobStmt .
  ?dobStmt a wikibase:BestRank ;
           psv:P569 ?dobNode .
  ?dobNode wikibase:timeValue ?dob ;
           wikibase:timePrecision ?dobPrecision ;
           wikibase:timeCalendarModel ?dobCalendar .
  hint:Prior hint:rangeSafe true .
  FILTER(?dob >= "{start_iso}"^^xsd:dateTime && ?dob < "{end_iso}"^^xsd:dateTime)
  OPTIONAL {{
    ?person p:P570 ?dodStmt .
    ?dodStmt a wikibase:BestRank ;
             psv:P570 ?dodNode .
    ?dodNode wikibase:timeValue ?dod ;
             wikibase:timePrecision ?dodPrecision ;
             wikibase:timeCalendarModel ?dodCalendar .
  }}
}}
"""


def parse_csv_response(text: str, include_precision: bool = False) -> pd.DataFrame:
    """Validate and parse SPARQL text/csv response, raising QueryTimeoutError on truncation."""
    if not text or not text.strip():
        raise QueryTimeoutError("Empty response body from Wikidata")

    tail = text[-500:].lower()
    if "timeout" in tail or "java.util.concurrent" in tail or "exception" in tail:
        raise QueryTimeoutError(f"Wikidata timeout/exception in CSV stream: {text[-300:]!r}")

    if not text.endswith("\n"):
        raise QueryTimeoutError(f"Truncated CSV stream (no trailing newline): {text[-200:]!r}")

    expected_header = (
        "person,dob,dobPrecision,dobCalendar,dod,dodPrecision,dodCalendar,sitelinks"
        if include_precision
        else "person,dob,dod,sitelinks"
    )
    expected_cols = 8 if include_precision else 4
    lines = text.splitlines()
    if not lines or lines[0].strip() != expected_header:
        raise RuntimeError(f"Unexpected CSV header: {lines[0] if lines else 'EMPTY'}")

    if len(lines) > 1:
        last_parts = lines[-1].split(",")
        if len(last_parts) != expected_cols:
            raise QueryTimeoutError(f"Truncated final CSV row: {lines[-1]!r}")
        try:
            int(last_parts[-1].strip())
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
                    return parse_csv_response(resp.text, include_precision=include_precision)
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


def clean_raw_df(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Normalize and deduplicate raw SPARQL CSV DataFrame."""
    has_prec = "dobPrecision" in raw_df.columns
    cols = [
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
        cols.extend(["dob_precision", "dob_calendar", "dod_precision", "dod_calendar"])
    if raw_df.empty:
        return pd.DataFrame(columns=cols)

    rows = []
    for row in raw_df.itertuples(index=False):
        person_uri = str(row.person)
        qid = person_uri.rsplit("/", 1)[-1]
        dob_str = row.dob if pd.notna(row.dob) else None
        dod_str = row.dod if pd.notna(row.dod) else None
        b_yr, b_mo, b_dy = parse_iso_date(dob_str)
        d_yr, d_mo, d_dy = parse_iso_date(dod_str)
        if b_yr is None:
            continue
        item = {
            "id": qid,
            "dob": dob_str,
            "birth_year": b_yr,
            "birth_month": b_mo,
            "birth_day": b_dy,
            "dod": dod_str,
            "death_year": d_yr if d_yr is not None else np.nan,
            "death_month": d_mo if d_mo is not None else np.nan,
            "death_day": d_dy if d_dy is not None else np.nan,
            "sitelinks": int(row.sitelinks),
        }
        if has_prec:
            dob_p = getattr(row, "dobPrecision", None)
            dod_p = getattr(row, "dodPrecision", None)
            dob_c = getattr(row, "dobCalendar", None)
            dod_c = getattr(row, "dodCalendar", None)
            item["dob_precision"] = int(dob_p) if pd.notna(dob_p) else np.nan
            item["dob_calendar"] = str(dob_c).rsplit("/", 1)[-1] if pd.notna(dob_c) else None
            item["dod_precision"] = int(dod_p) if pd.notna(dod_p) else np.nan
            item["dod_calendar"] = str(dod_c).rsplit("/", 1)[-1] if pd.notna(dod_c) else None
        rows.append(item)

    if not rows:
        return pd.DataFrame(columns=cols)

    df = pd.DataFrame(rows)
    df["_dod_is_jan1"] = ((df["death_month"] == 1) & (df["death_day"] == 1)).astype(int)
    sort_cols = ["id", "_dod_is_jan1", "death_year", "dob"]
    asc = [True, True, True, True]
    if has_prec:
        # Prefer higher date precision before falling back to Jan-1 tiebreak.
        df["_prec_rank"] = -(df["dod_precision"].fillna(0) + df["dob_precision"].fillna(0))
        sort_cols = ["id", "_prec_rank", "_dod_is_jan1", "death_year", "dob"]
        asc = [True, True, True, True, True]
    df = (
        df.sort_values(by=sort_cols, ascending=asc, na_position="last")
        .drop(columns=[c for c in ["_dod_is_jan1", "_prec_rank"] if c in df.columns])
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )
    return df


def fetch_range_recursive(
    start_year: int,
    end_year: int,
    min_sitelinks: int = 25,
    force: bool = False,
    include_precision: bool = False,
) -> pd.DataFrame:
    """
    Fetch [start_year, end_year] with subchunk caching. If the query times out,
    automatically split into 5-year chunks (and recursively smaller if needed).
    """
    suffix = "_prec" if include_precision else ""
    sub_cache = SUB_DIR / f"wikidata_birth_{start_year}_{end_year}_sl{min_sitelinks}{suffix}.csv"
    if sub_cache.exists() and not force:
        print(f"  Using cached subchunk {sub_cache}")
        return pd.read_csv(sub_cache)

    span = end_year - start_year + 1
    query = build_query(start_year, end_year, min_sitelinks, include_precision=include_precision)
    t0 = time.time()
    try:
        print(f"Fetching {start_year}-{end_year} (min_sitelinks={min_sitelinks}, precision={include_precision})...")
        raw_df = execute_sparql_csv(query, include_precision=include_precision)
        df = clean_raw_df(raw_df)
        print(f"  -> {len(df):,} unique people in {time.time() - t0:.1f}s")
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
                start_year, mid, min_sitelinks, force=force, include_precision=include_precision
            )
            time.sleep(2.0)
            right = fetch_range_recursive(
                mid + 1, end_year, min_sitelinks, force=force, include_precision=include_precision
            )
            combined = pd.concat([left, right], ignore_index=True)
            return combined.drop_duplicates(subset=["id"], keep="first").reset_index(drop=True)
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


def write_backfill_manifest(
    min_sitelinks: int = 25,
    out_path: Path = Path("outputs/backfill_qid_manifest.csv"),
    execute_live: bool = False,
) -> pd.DataFrame:
    """
    Create a deterministic follow-up manifest of all archived QIDs (for +3/+12 month
    reporting-lag backfill checks). If execute_live=True, query Wikidata for current
    dod/sitelinks on the frozen IDs and write a comparison column without modifying data/.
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

    if execute_live:
        live_rows = {}
        qids = manifest["id"].tolist()
        for start in range(0, len(qids), 400):
            batch = qids[start : start + 400]
            values = " ".join(f"wd:{q}" for q in batch)
            q = f"""
SELECT ?person ?dob ?dod ?sitelinks WHERE {{
  VALUES ?person {{ {values} }}
  OPTIONAL {{ ?person wdt:P569 ?dob. }}
  OPTIONAL {{ ?person wdt:P570 ?dod. }}
  OPTIONAL {{ ?person wikibase:sitelinks ?sitelinks. }}
}}
"""
            res = execute_sparql_csv(q, include_precision=False)
            for row in res.itertuples(index=False):
                qid = str(row.person).rsplit("/", 1)[-1]
                if qid not in live_rows:
                    live_rows[qid] = {
                        "live_dod": row.dod if pd.notna(row.dod) else np.nan,
                        "live_sitelinks": int(row.sitelinks) if pd.notna(row.sitelinks) else np.nan,
                    }
            time.sleep(0.5)
        manifest["live_dod"] = manifest["id"].map(lambda x: live_rows.get(x, {}).get("live_dod", np.nan))
        manifest["live_sitelinks"] = manifest["id"].map(lambda x: live_rows.get(x, {}).get("live_sitelinks", np.nan))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_csv(out_path, index=False)
    print(
        f"Backfill QID manifest saved to {out_path}: "
        f"total={len(manifest):,}, eligible={int(manifest['in_eligible_cohort'].sum()):,}"
    )
    return manifest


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
    args = parser.parse_args()

    if args.audit_conflicts:
        audit_raw_conflicts(min_sitelinks=args.min_sitelinks)
    if args.backfill_qids:
        write_backfill_manifest(min_sitelinks=args.min_sitelinks, execute_live=args.execute_backfill)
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

    combined_path = DATA_DIR / f"wikidata_combined_sl{args.min_sitelinks}{suffix}.csv"
    combined.to_csv(combined_path, index=False)
    print(f"\nDone! Total unique individuals cached: {len(combined):,}")
    print(f"Combined file written to: {combined_path}")


if __name__ == "__main__":
    main()

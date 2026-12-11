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


def build_query(start_year: int, end_year: int, min_sitelinks: int = 25) -> str:
    """Build fast SPARQL query using Blazegraph rangeSafe hints on sitelinks and dob."""
    start_iso = f"{start_year:04d}-01-01T00:00:00Z"
    end_iso = f"{end_year + 1:04d}-01-01T00:00:00Z"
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


def parse_csv_response(text: str) -> pd.DataFrame:
    """Validate and parse SPARQL text/csv response, raising QueryTimeoutError on truncation."""
    if not text or not text.strip():
        raise QueryTimeoutError("Empty response body from Wikidata")

    tail = text[-500:].lower()
    if "timeout" in tail or "java.util.concurrent" in tail or "exception" in tail:
        raise QueryTimeoutError(f"Wikidata timeout/exception in CSV stream: {text[-300:]!r}")

    if not text.endswith("\n"):
        raise QueryTimeoutError(f"Truncated CSV stream (no trailing newline): {text[-200:]!r}")

    lines = text.splitlines()
    if not lines or lines[0].strip() != "person,dob,dod,sitelinks":
        raise RuntimeError(f"Unexpected CSV header: {lines[0] if lines else 'EMPTY'}")

    if len(lines) > 1:
        last_parts = lines[-1].split(",")
        if len(last_parts) != 4:
            raise QueryTimeoutError(f"Truncated final CSV row: {lines[-1]!r}")
        try:
            int(last_parts[3].strip())
        except ValueError as exc:
            raise QueryTimeoutError(f"Invalid final sitelinks in CSV row: {lines[-1]!r}") from exc

    raw_df = pd.read_csv(io.StringIO(text), dtype=str)
    return raw_df


def execute_sparql_csv(
    query: str,
    max_retries: int = 4,
    base_delay: float = 3.0,
    timeout_sec: int = 65,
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
                    return parse_csv_response(resp.text)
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
        rows.append(
            {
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
        )

    if not rows:
        return pd.DataFrame(columns=cols)

    df = pd.DataFrame(rows)
    df["_dod_is_jan1"] = ((df["death_month"] == 1) & (df["death_day"] == 1)).astype(int)
    df = (
        df.sort_values(
            by=["id", "_dod_is_jan1", "death_year", "dob"],
            ascending=[True, True, True, True],
            na_position="last",
        )
        .drop(columns=["_dod_is_jan1"])
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )
    return df


def fetch_range_recursive(
    start_year: int,
    end_year: int,
    min_sitelinks: int = 25,
) -> pd.DataFrame:
    """
    Fetch [start_year, end_year] with subchunk caching. If the query times out,
    automatically split into 5-year chunks (and recursively smaller if needed).
    """
    sub_cache = SUB_DIR / f"wikidata_birth_{start_year}_{end_year}_sl{min_sitelinks}.csv"
    if sub_cache.exists():
        print(f"  Using cached subchunk {sub_cache}")
        return pd.read_csv(sub_cache)

    span = end_year - start_year + 1
    query = build_query(start_year, end_year, min_sitelinks)
    t0 = time.time()
    try:
        print(f"Fetching {start_year}-{end_year} (min_sitelinks={min_sitelinks})...")
        raw_df = execute_sparql_csv(query)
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
            left = fetch_range_recursive(start_year, mid, min_sitelinks)
            time.sleep(2.0)
            right = fetch_range_recursive(mid + 1, end_year, min_sitelinks)
            combined = pd.concat([left, right], ignore_index=True)
            return combined.drop_duplicates(subset=["id"], keep="first").reset_index(drop=True)
        raise RuntimeError(f"Single-year query {start_year} timed out") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull and cache Wikidata notable humans by birth decade.")
    parser.add_argument("--start-decade", type=int, default=1880)
    parser.add_argument("--end-decade", type=int, default=2000)
    parser.add_argument("--min-sitelinks", type=int, default=25)
    parser.add_argument("--force", action="store_true", help="Re-fetch even if cached CSV exists")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    all_dfs = []

    for decade in range(args.start_decade, args.end_decade + 1, 10):
        end_yr = decade + 9
        cache_path = RAW_DIR / f"wikidata_birth_{decade}_{end_yr}_sl{args.min_sitelinks}.csv"
        if cache_path.exists() and not args.force:
            print(f"Using cached {cache_path}")
            df_dec = pd.read_csv(cache_path)
        else:
            df_dec = fetch_range_recursive(decade, end_yr, min_sitelinks=args.min_sitelinks)
            df_dec.to_csv(cache_path, index=False)
            print(f"  -> Saved cache to {cache_path}")
            time.sleep(2.0)
        all_dfs.append(df_dec)

    combined = pd.concat(all_dfs, ignore_index=True)
    combined["_dod_is_jan1"] = ((combined["death_month"] == 1) & (combined["death_day"] == 1)).astype(int)
    combined = (
        combined.sort_values(
            by=["id", "_dod_is_jan1", "death_year", "dob"],
            ascending=[True, True, True, True],
            na_position="last",
        )
        .drop(columns=["_dod_is_jan1"])
        .drop_duplicates(subset=["id"], keep="first")
        .reset_index(drop=True)
    )

    combined_path = DATA_DIR / f"wikidata_combined_sl{args.min_sitelinks}.csv"
    combined.to_csv(combined_path, index=False)
    print(f"\nDone! Total unique individuals cached: {len(combined):,}")
    print(f"Combined file written to: {combined_path}")


if __name__ == "__main__":
    main()

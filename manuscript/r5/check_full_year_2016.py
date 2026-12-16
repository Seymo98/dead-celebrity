"""Compare two 2016 windows in a local v2.0 checkout using its pinned dependencies.

Usage: python check_full_year_2016.py /path/to/dead-celebrity
The script reads the frozen cohort and tagged outputs and prints the comparisons.
"""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import sys

FROZEN_CSV_SHA256 = "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="local dead-celebrity v2.0 checkout")
    checkout = parser.parse_args().checkout.resolve()
    cohort = checkout / "data" / "wikidata_combined_sl25.csv"
    if hashlib.sha256(cohort.read_bytes()).hexdigest() != FROZEN_CSV_SHA256:
        raise SystemExit("The cohort file differs from the frozen v2.0 input.")

    # Import the methods from the supplied checkout without creating a bytecode cache there.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(checkout))
    import analyze_mortality as v2
    import numpy as np

    annual_scan = checkout / "outputs" / "v2_annual_scan_2000_2026_who_july.csv"
    with annual_scan.open(encoding="utf-8") as handle:
        matched = next(r for r in csv.DictReader(handle) if r["year"] == "2016")
    frame, _, _ = v2.load_and_audit(cohort)
    target = 2016
    reference = v2.ten_eligible(target, v2.COVID_EMERGENCY_YEARS)
    years = np.array([*reference, target])
    print("Reference years:", ", ".join(map(str, reference)))
    print("Both the reference rates and the target exposure use the listed dates.")
    for end in [(12, 10), (12, 31)]:
        person_days, deaths = v2.lexis(frame, years=years, win_end=end)
        counts, exposure = v2.to_bands(person_days, deaths, v2.E18)
        fit = v2.fit_quasi_poisson(counts, exposure, target, reference, yrs=years)
        if end == (12, 10):
            for field in ("obs", "exp", "smr", "pi_lo", "pi_hi", "p_two"):
                if not math.isclose(fit[field], float(matched[field]), rel_tol=1e-9, abs_tol=1e-9):
                    raise SystemExit(f"Published matched-window check failed for {field}.")
        print(f"1 January–{end[1]} December 2016")
        print(f"  All recorded deaths, all ages: {deaths[-1].sum():.0f}")
        print(f"  Ages 18–99: {fit['py']:.3f} person-years, "
              f"{fit['obs']:.0f} observed, {fit['exp']:.6f} expected, SMR {fit['smr']:.6f}")
        print(f"  95% prediction interval {fit['pi_lo']:.3f}–{fit['pi_hi']:.3f}, "
              f"nominal two-sided p = {fit['p_two']:.6f}")

if __name__ == "__main__":
    main()

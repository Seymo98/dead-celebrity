"""Reproduce the fourth manuscript's 2016–2026 comparison at 2006–2015 rates.

Run with the v2.0 requirements installed:
    python check_common_rate.py /path/to/dead-celebrity-v2.0
"""

import argparse
from pathlib import Path
import sys


FROZEN_SHA256 = "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="path to the v2.0 checkout")
    checkout = parser.parse_args().checkout.resolve()

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(checkout))
    import analyze_mortality as v2
    import numpy as np

    cohort = checkout / "data" / "wikidata_combined_sl25.csv"
    if v2.sha256_file(cohort) != FROZEN_SHA256:
        raise SystemExit("The input differs from the archived v2.0 cohort.")

    reference = list(range(2006, 2016))
    targets = [2016, 2026]
    years = np.array(reference + targets)
    people, _, _ = v2.load_and_audit(cohort)
    person_days, deaths = v2.lexis(people, years=years, win_end=(12, 10))
    counts, exposure = v2.to_bands(person_days, deaths, v2.E18)

    print("Ages 18–99, 1 January–10 December, fixed 2006–2015 reference rates")
    print("Year  Person-years  Observed  Expected")
    fits = {}
    for year in targets:
        fit = v2.fit_quasi_poisson(counts, exposure, year, reference, yrs=years)
        fits[year] = fit
        print(f"{year}  {fit['py']:12,.2f}  {fit['obs']:8.0f}  {fit['exp']:8.2f}")

    observed_change = fits[2026]["obs"] - fits[2016]["obs"]
    expected_change = fits[2026]["exp"] - fits[2016]["exp"]
    print(f"Change from 2016 to 2026: {observed_change:+.0f} observed, "
          f"{expected_change:+.2f} expected at fixed rates.")


if __name__ == "__main__":
    main()

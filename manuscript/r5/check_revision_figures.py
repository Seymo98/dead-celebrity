"""Reproduce the additional manuscript denominators and reporting checks from a v2.0 checkout.

Run: python check_revision_figures.py /path/to/dead-celebrity
Uses Python's standard library and reads the local checkout without writing to it.
"""
import argparse
import csv
from datetime import date, timedelta
from fractions import Fraction
import hashlib
from math import comb
from pathlib import Path

FROZEN_SHA256 = "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff"
DAY = timedelta(days=1)

def birthday(birth, age):
    try:
        return birth.replace(year=birth.year + age)
    except ValueError:
        # A 29 February birthday falls on 1 March in a common year.
        return date(birth.year + age, 3, 1)

def overlap_days(start, end, birth, death, low, high):
    # Both calendar dates and the day of death count. The upper birthday does not.
    first = max(start, birthday(birth, low))
    after_last = min(end + DAY, birthday(birth, high))
    if death:
        after_last = min(after_last, death + DAY)
    return max(0, (after_last - first).days)

def two_sided_fisher(a, b, c, d):
    n1, n2, k = a + b, c + d, a + c
    denominator = comb(n1 + n2, k)
    def mass(x):
        return Fraction(comb(n1, x) * comb(n2, k - x), denominator)
    observed = mass(a)
    return float(sum(prob for x in range(max(0, k - n2), min(n1, k) + 1)
                     if (prob := mass(x)) <= observed))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    root = parser.parse_args().checkout
    frozen = root / "data/wikidata_combined_sl25.csv"
    if hashlib.sha256(frozen.read_bytes()).hexdigest() != FROZEN_SHA256:
        raise SystemExit("The CSV differs from the frozen v2.0 input.")
    with (root / "outputs/qid_conflict_audit.csv").open() as f:
        disputed = {row["id"] for row in csv.DictReader(f)}
    with frozen.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 41297 and len({r["id"] for r in rows}) == 41297
    assert len(disputed) == 73 and disputed <= {r["id"] for r in rows}
    disputed_deaths = sum(r["dod"].startswith("2026-") for r in rows if r["id"] in disputed)
    print(f"Any 2026 death among 73 disputed birth records: {disputed_deaths}")
    people = []
    for row in rows:
        birth = date.fromisoformat(row["dob"][:10])
        raw_death = row["dod"]
        if ".well-known/genid/" in raw_death:
            continue
        death = date.fromisoformat(raw_death[:10]) if raw_death else None
        if death and death < birth:
            continue
        people.append((birth, death, int(row["sitelinks"])))
    assert len(people) == 41290
    recorded = []
    for year in (2016, 2026):
        start, end = date(year, 1, 1), date(year, 12, 10)
        alive = sum(birthday(b, 18) <= start < birthday(b, 100) and
                    (d is None or d >= start) for b, d, _ in people)
        print(f"{year} 1 January headcount, ages 18–99: {alive:,}")
        for low, high in ((18, 100), (18, 65), (65, 100)):
            days = sum(overlap_days(start, end, b, d, low, high) for b, d, _ in people)
            decedents = [(d, w) for b, d, w in people if d is not None and
                         start <= d <= end and birthday(b, low) <= d < birthday(b, high)]
            print(f"  Ages {low}–{high-1}: {days:,} days, {days/365.25:,.3f} person-years, "
                  f"{len(decedents)} deaths")
            if year == 2026 and (low, high) == (18, 100):
                recorded = decedents
    late = [w for d, w in recorded if d >= date(2026, 11, 1)]
    early = [w for d, w in recorded if d < date(2026, 11, 1)]
    a, c = sum(w < 35 for w in late), sum(w < 35 for w in early)
    fisher = two_sided_fisher(a, len(late)-a, c, len(early)-c)
    print(f"Under 35 sitelinks, Nov–10 Dec vs Jan–Oct: {a}/{len(late)} vs "
          f"{c}/{len(early)}, two-sided Fisher p = {fisher:.6f}")
    print("Recorded in final 10 and 30 days:",
          *(sum(d >= date(2026, m, day) for d, _ in recorded) for m, day in ((12, 1), (11, 11))))
    with (root / "outputs/v2_2026_primary_and_strata.csv").open() as f:
        primary = next(r for r in csv.DictReader(f) if r["key"] == "overall_18_99")
    observed = len(recorded)
    expected, upper = float(primary["exp"]), float(primary["smr_hi"])
    print(f"+25 fixed-exposure example: {(observed+25)/expected:.6f} ratio, "
          f"{upper*(observed+25)/observed:.6f} scaled upper limit")

if __name__ == "__main__":
    main()

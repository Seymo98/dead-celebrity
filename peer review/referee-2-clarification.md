# Referee #2 (Grok) Clarification on Points of Divergence

Archived 11 December 2026 from the reviewer exchange (superseding/refining the Critical ranking of trend-choice sensitivity in [`referee-2-review.md`](referee-2-review.md)).

---

**Further context on the points of divergence**

The arithmetic agreement is solid, and the reconciliation of the age-band and January-1 figures is correct. The remaining differences are about ranking of threats and about how strongly one can interpret any single smoother’s endpoint.

**On the quadratic / smoother endpoint**

My earlier claim that the upward turn is “peculiar to the quadratic” was too strong. The natural-spline (or restricted-cubic) sensitivity you ran is the right check: with the same age offset and Poisson likelihood, changing only the number of equally spaced knots moves the 2026 point prediction across a wide range (your 338 → 300 sequence; my own `patsy.cr` and `pygam` runs reproduce the same numbers within 1–2 deaths).

My original GAM figure of ~302 came from a default `PoissonGAM(s(0, n_splines=8–10))` with the package’s internal smoothing penalty; it is one point inside the range you mapped, not a privileged alternative. More flexible specifications also tend to have larger one-step-ahead historical errors, exactly as you found.

What remains useful from the exercise is the demonstration of *endpoint sensitivity*, not a claim that any particular flexible fit is superior. The quadratic’s 335 is simply one more point in a band of plausible extrapolations (roughly 300–340) that all comfortably contain the observed 304. Presenting 335 as *the* expected count therefore overstates precision; showing the knot-sensitivity table (or a small set of pre-specified smoothers) is the cleaner way to convey the uncertainty. For the narrow question “is 2026 a detectable excess relative to this snapshot?” the choice among these models is Moderate, not Critical. I would revise the ranking accordingly.

**On the 2015 cutoff and rolling forecasts**

The single 11-year-ahead projection (your 309–310) is a useful stress test, but the sequence of genuine one-year-ahead forecasts is the more relevant diagnostic of routine predictive performance. The fact that the quadratic systematically over-predicted 2022–2025 is informative; it shows that the upward curvature fitted through 2021 was already too aggressive in the recent window. That pattern is consistent with the broader spline sensitivity: once the model is allowed to flatten or turn more gently near the end of the training data, the 2026 forecast drops.

**On 2020 detection**

Agreed that detection is specification-dependent. The quadratic trained through 2019 flags 2020 at conventional levels; a six-knot spline under the same one-year design does not. The published 57-year screen’s BH-adjusted *q* is also non-significant. The positive-control claim therefore needs the same qualifier that the 2026 “below-trend” claim needs: it holds under some, but not all, reasonable smoothers.

**On the larger threats (fame selection and completeness)**

I agree these are the more fundamental limitations. Every model both of us fitted conditions on the December 2026 sitelink snapshot and on the completeness of the death dates that had been entered by that date. Retrospective notability selection and possible differential reporting lag are therefore common to the entire analysis; they are not mitigated by switching from quadratic to spline or by changing the baseline window. The concrete cohort defects you documented (cross-decade birth-year conflicts, undated deaths treated as survival, and the ~5 % over-count of the 65+ group under the pure calendar-year age rule) are additional, quantifiable illustrations of the same underlying data-quality problem. Those checks strengthen the case for treating the result as a statement about one archived Wikidata extract rather than about celebrity mortality in general.

**Summary of the updated stance**

- Narrow finding (no detectable excess inside this snapshot) is robust across the models and baselines examined.
- The quadratic’s 335 should not be presented as a unique benchmark; the relevant uncertainty is the spread of reasonable smoothers (~300–340).
- The dominant caveats remain those that define the cohort itself: current-sitelink selection, possible incomplete capture of recent deaths, and the small but non-zero date/age inconsistencies in the raw extract.

Those are the points I would emphasize if the two reviews are to be reconciled for the authors.

# Manuscript Revision 5 (`manuscript/r5`)

**Status:** Draft submission package (fifth revision, 14 December 2026 manuscript text; 15 December 2026 supplement packaging and PR #4 review updates)  
**Pinned analysis release:** [`v2.0`](https://github.com/Seymo98/dead-celebrity/tree/v2.0) (commit `06ac4cc07e9600cd3abb1803c0d156e2f3a89b0e`)  
**Frozen baseline:** [`v1.0`](https://github.com/Seymo98/dead-celebrity/tree/v1.0) (commit `bced57c14a1b4ec25ee506200e9627e70d68abb0`)  
**Canonical input cohort:** `data/wikidata_combined_sl25.csv` (SHA-256 `59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`)  
**Document export toolchain:** `pandoc 3.9.0.2` and `LibreOffice 26.2.4.2` (`0229ac93fcf0d7cbc6376066c6f35021cef002dc`)

This directory contains the self-contained final manuscript files, figures, AI provenance record, portable build scripts, and standalone verification scripts prepared for *Recorded deaths in a Wikidata cohort through 10 December 2026*. The frozen `v1.0` and `v2.0` releases, canonical CSV, and analysis outputs remain untouched.

## Contents

| File | Description |
| :--- | :--- |
| `Manuscript.md` | Final submission-ready Markdown manuscript (fifth revision) |
| `Manuscript.docx` | Styled Word manuscript built from `Manuscript.md` with OOXML figure alt-text |
| `Manuscript.pdf` | 14-page PDF exported from `Manuscript.docx` via LibreOffice Writer |
| `AI_MODEL_CHRONOLOGY.md` | Detailed AI system chronology, vendor release/tier evidence, and citation verification log |
| `chart1_deaths_vs_population.png` | Revised Figure 1 with descriptive neutral titles (`make_manuscript_fig1.py`) |
| `chart2_smr_and_rolling_forecasts.png` | Figure 4 (`v2.0` Chart 2: annual WHO July SMRs and 2026 model sensitivities) |
| `chart3_stratified_and_fame_smr.png` | Figure 2 (`v2.0` Chart 3: age-stratified and raw-sitelink weighted SMRs) |
| `Celebrity-deaths-2016-and-2026.png` | Figure 3 (matched 1 Jan–10 Dec 2016 vs. 2026 counts and 95% intervals) |
| `make_manuscript_fig1.py` | Portable script regenerating revised Figure 1 from a `v2.0` checkout |
| `build_manuscript.py` | Portable script building `Manuscript.docx` (and optional PDF via `--pdf`) |
| `ref_manuscript_template.docx` | Clean blank Word style reference template used by `build_manuscript.py` (`SHA-256: 04075847e12a3dc4ae3f889b0e8790491fef90634ef16a3d6bd26c8972bb6f96`) |
| `check_revision_figures.py` | Stdlib verification of headcounts, exact days/person-years, 73-QID check, late-window Fisher test, and `+25` sensitivity |
| `check_full_year_2016.py` | Verification of matched (10 Dec) and full-year (31 Dec) 2016 expectations against `v2.0` |
| `check_common_rate.py` | Verification of the post hoc fixed `2006–2015` rate comparison between 2016 and 2026 (`SHA-256: 59a259bd66be1c40579a227790c62f155fa2ebd6cd3c31a7052abfa3167bc23b`) |
| `README.md` | This manifest and reproducible build/check instructions |

## Reproducible Verification and Build Commands

Run all verification scripts against a clean checkout of [`v2.0`](https://github.com/Seymo98/dead-celebrity/tree/v2.0) (`06ac4cc07e9600cd3abb1803c0d156e2f3a89b0e`) with `requirements.txt` installed (plus `pandoc 3.9.0.2` and `LibreOffice 26.2.4.2` for DOCX/PDF builds). Use absolute paths for `V2` (the `v2.0` checkout) and `R5` (a disposable copy of `manuscript/r5` if rebuilding files):

```bash
V2="/absolute/path/to/dead-celebrity-v2.0"
R5="/absolute/path/to/disposable-manuscript-r5"

# 1. Verify offline fetcher tests from inside the v2.0 checkout
cd "$V2"
python -m unittest discover -s tests -v

# 2. Run the three manuscript companion verification scripts
cd "$R5"
python check_revision_figures.py "$V2"
python check_full_year_2016.py "$V2"
python check_common_rate.py "$V2"

# 3. Regenerate revised Figure 1 and rebuild Manuscript.docx / Manuscript.pdf
python make_manuscript_fig1.py "$V2"
python build_manuscript.py --pdf
```

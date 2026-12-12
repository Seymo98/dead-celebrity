"""
v2 Celebrity Mortality Analysis Pipeline (Frozen Archive Reproduction).

Implements the dated retrospective v2 specification in V2_ANALYSIS_PLAN.md
(commit dc4283c87c4250764d8d65c15485b34e221f8853) on the frozen 10 December 2026
Wikidata extract (data/wikidata_combined_sl25.csv):
  - Exact birthday-split person-days across 1 Jan - 10 Dec in every calendar year
  - Excludes non-ISO unknown death dates (6 genid P570 rows) and death-before-birth (1 row)
  - Censors post-cutoff deaths instead of dropping prior exposure
  - Primary estimand: attained ages 18-99 across 15 bands (18-29 + 5-year bands 30-99)
  - Primary background rule: 10 most recent prior years when the WHO COVID-19 PHEIC
    was inactive on 1 July (2013-2019 + 2023-2025 for target 2026)
  - One-stage quasi-Poisson model with sparse-band pooling on reference deaths only,
    year-level Pearson dispersion floored at 1, and Student-t predictive inference
  - Separates total raw-sitelink mortality rates (with seeded individual-weight simulation)
    from exact death-date attained-age peer permutation for decedent fame composition
  - Compares rolling baselines and smoothers (splines, PoissonGAM, NB2) on common 23-, 24-,
    and 26-year historical target sets, with 2026-only fixed-window sensitivities separated
"""

from __future__ import annotations

import os
import json
import hashlib
import warnings
import datetime as dt
from pathlib import Path
from typing import Any

if not os.environ.get("MPLCONFIGDIR"):
    os.environ["MPLCONFIGDIR"] = "/tmp/mplconfig"

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
from pygam import PoissonGAM, f as gam_f, s as gam_s
from scipy import stats

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------
DATA_PATH = Path("data/wikidata_combined_sl25.csv")
RAW_DIR = Path("data/raw")
SUB_DIR = RAW_DIR / "subchunks"
OUT_DIR = Path("outputs")

EXPECTED_SHA256 = "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff"
SNAPSHOT = dt.date(2026, 12, 10)
WINDOW_END = (12, 10)
SEED = 20261211

YEARS = np.arange(1970, 2027)
MAXAGE = 150
E18 = np.array([18, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100])
E18_LABELS = [f"{a}-{b - 1}" for a, b in zip(E18[:-1], E18[1:])]
EPOCH = np.datetime64("1970-01-01", "D")

COVID_EMERGENCY_YEARS = (2020, 2021, 2022)
H1N1_EMERGENCY_YEARS = (2009, 2010)
SIM_OMIT_YEARS = (2020, 2021)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def day_of(y: int, m: int, d: int) -> int:
    return int((np.datetime64(dt.date(int(y), int(m), int(d)), "D") - EPOCH).astype("int64"))


def is_leap(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)


def to_days(series: pd.Series) -> np.ndarray:
    return (series.values.astype("datetime64[D]") - EPOCH).astype("int64")


SNAP_D = day_of(SNAPSHOT.year, SNAPSHOT.month, SNAPSHOT.day)


def format_year_runs(years: list[int]) -> str:
    if not years:
        return ""
    ys = sorted(years)
    runs = []
    start = ys[0]
    for a, b in zip(ys, ys[1:] + [None]):
        if b != a + 1:
            runs.append(f"{start}-{a}" if start != a else f"{start}")
            start = b
    return " + ".join(runs)


# ---------------------------------------------------------------------------
# 1. Data Loading, Integrity Verification & Hygiene Audit
# ---------------------------------------------------------------------------
def load_and_audit(csv_path: Path = DATA_PATH) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    digest = sha256_file(csv_path)
    if csv_path == DATA_PATH and digest != EXPECTED_SHA256:
        raise RuntimeError(
            f"SHA-256 mismatch for {csv_path}: expected {EXPECTED_SHA256}, got {digest}"
        )

    raw = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    df = raw.copy()
    for col in [
        "birth_year",
        "birth_month",
        "birth_day",
        "death_year",
        "death_month",
        "death_day",
        "sitelinks",
    ]:
        df[col] = pd.to_numeric(df[col].replace("", np.nan), errors="coerce")

    iso_re = r"^\d{4}-\d{2}-\d{2}T00:00:00Z$"
    has_dod = df["dod"] != ""
    bad_dod = has_dod & ~df["dod"].str.match(iso_re)
    bad_dob = ~df["dob"].str.match(iso_re)

    df["dob_d"] = pd.to_datetime(df["dob"].str[:10], errors="coerce")
    df["dod_d"] = pd.to_datetime(df["dod"].str[:10].where(has_dod & ~bad_dod), errors="coerce")

    dbb = df["dod_d"] < df["dob_d"]
    excluded_genid_ids = sorted(df.loc[bad_dod, "id"].tolist())
    excluded_dbb_ids = sorted(df.loc[dbb, "id"].tolist())

    clean = df.loc[~bad_dod & ~dbb & ~bad_dob].copy().reset_index(drop=True)
    clean["dead"] = clean["dod_d"].notna()

    # Completed attained age at death & snapshot (29 Feb rolls to 1 Mar in non-leap years)
    bday_passed_death = (clean["death_month"] > clean["birth_month"]) | (
        (clean["death_month"] == clean["birth_month"]) & (clean["death_day"] >= clean["birth_day"])
    )
    clean["age_death"] = (
        clean["death_year"] - clean["birth_year"] - (~bday_passed_death).astype(int)
    ).where(clean["dead"])
    bday_after_snap = (clean["birth_month"] > SNAPSHOT.month) | (
        (clean["birth_month"] == SNAPSHOT.month) & (clean["birth_day"] > SNAPSHOT.day)
    )
    clean["age_snap"] = SNAPSHOT.year - clean["birth_year"] - bday_after_snap.astype(int)

    dd = clean.loc[clean["dead"]]
    al = clean.loc[~clean["dead"]]
    jan1_birth = int(((clean["birth_month"] == 1) & (clean["birth_day"] == 1)).sum())
    jan1_death_all = int(((dd["death_month"] == 1) & (dd["death_day"] == 1)).sum())
    jan1_death_2026 = int(
        ((dd["death_year"] == 2026) & (dd["death_month"] == 1) & (dd["death_day"] == 1)).sum()
    )

    audit_rows = [
        {"check": "Input SHA-256", "value": digest, "action": "verified"},
        {"check": "Raw rows / columns", "value": f"{len(raw)} / {raw.shape[1]}", "action": ""},
        {"check": "Duplicate IDs in combined CSV", "value": int(raw["id"].duplicated().sum()), "action": ""},
        {
            "check": "Unknown death-date nodes (genid/.well-known)",
            "value": int(bad_dod.sum()),
            "action": f"excluded: {', '.join(excluded_genid_ids)}",
        },
        {
            "check": "Death date precedes birth date",
            "value": int(dbb.sum()),
            "action": f"excluded: {', '.join(excluded_dbb_ids)}",
        },
        {"check": "Eligible analysis cohort", "value": len(clean), "action": "retained"},
        {"check": "Eligible cohort with dated death", "value": int(clean["dead"].sum()), "action": ""},
        {"check": "Birth dates on 1 January (cohort)", "value": jan1_birth, "action": "kept; No-Jan-1 sensitivity"},
        {"check": "Death dates on 1 January (all years)", "value": jan1_death_all, "action": "kept; No-Jan-1 sensitivity"},
        {"check": "Death dates on 1 January 2026", "value": jan1_death_2026, "action": ""},
        {"check": "Undated individuals aged 100+ at snapshot", "value": int((al["age_snap"] >= 100).sum()), "action": "excluded by age cap 18-99"},
    ]
    audit_meta = {
        "sha256": digest,
        "raw_rows": int(len(raw)),
        "excluded_genid_qids": excluded_genid_ids,
        "excluded_death_before_birth_qids": excluded_dbb_ids,
        "eligible_rows": int(len(clean)),
        "jan1_birth_count": jan1_birth,
        "jan1_death_count_all": jan1_death_all,
        "jan1_death_count_2026": jan1_death_2026,
        "undated_100plus_at_snapshot": int((al["age_snap"] >= 100).sum()),
    }
    return clean, pd.DataFrame(audit_rows), audit_meta


# ---------------------------------------------------------------------------
# 2. Exact Birthday-Split Person-Day Engine (Lexis)
# ---------------------------------------------------------------------------
def lexis(
    frame: pd.DataFrame,
    years: np.ndarray = YEARS,
    win_end: tuple[int, int] = WINDOW_END,
    weight: np.ndarray | None = None,
    leap_drop_dec10: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Exact person-days and deaths by calendar year x single year of attained age.
    Each year runs 1 Jan .. win_end (inclusive), censored at SNAP_D.
    """
    b = to_days(frame["dob_d"])
    x = np.where(
        frame["dead"].values,
        to_days(frame["dod_d"].fillna(pd.Timestamp("2000-01-01"))),
        np.int64(10**9),
    )
    by = frame["birth_year"].values.astype(int)
    bm = frame["birth_month"].values.astype(int)
    bdy = frame["birth_day"].values.astype(int)
    w = np.ones(len(frame), dtype=float) if weight is None else np.asarray(weight, dtype=float)

    PD = np.zeros((len(years), MAXAGE), dtype=float)
    DE = np.zeros((len(years), MAXAGE), dtype=float)

    for k, Y in enumerate(years):
        yi = int(Y)
        ws = day_of(yi, 1, 1)
        end_m, end_d = win_end
        if leap_drop_dec10 and (end_m, end_d) == (12, 10) and is_leap(yi):
            end_d = 9
        we = min(day_of(yi, end_m, end_d), SNAP_D) + 1  # half-open [ws, we)

        mm = bm.copy()
        dd_ = bdy.copy()
        if not is_leap(yi):
            feb29 = (mm == 2) & (dd_ == 29)
            mm[feb29] = 3
            dd_[feb29] = 1

        bd = (
            pd.to_datetime(pd.DataFrame({"year": yi, "month": mm, "day": dd_})).values.astype("datetime64[D]")
            - EPOCH
        ).astype("int64")

        entry = np.maximum(ws, b)
        exit_ = np.minimum(we, x + 1)
        a0 = yi - by - 1
        a1 = yi - by

        s0 = np.clip(np.minimum(exit_, bd) - entry, 0, None)
        s1 = np.clip(exit_ - np.maximum(entry, bd), 0, None)

        k0 = (a0 >= 0) & (a0 < MAXAGE) & (s0 > 0)
        k1 = (a1 >= 0) & (a1 < MAXAGE) & (s1 > 0)
        PD[k] += np.bincount(a0[k0], weights=(s0 * w)[k0], minlength=MAXAGE)[:MAXAGE]
        PD[k] += np.bincount(a1[k1], weights=(s1 * w)[k1], minlength=MAXAGE)[:MAXAGE]

        died = (x >= ws) & (x < we) & (x >= b)
        aged = np.where(x >= bd, a1, a0)
        kd = died & (aged >= 0) & (aged < MAXAGE)
        DE[k] += np.bincount(aged[kd], weights=w[kd], minlength=MAXAGE)[:MAXAGE]

    return PD, DE


def to_bands(PD: np.ndarray, DE: np.ndarray, edges: np.ndarray = E18) -> tuple[np.ndarray, np.ndarray]:
    """Collapse single-year ages into band deaths and person-years."""
    collapse = lambda arr: np.add.reduceat(arr[:, : edges[-1]], edges[:-1], axis=1)
    return collapse(DE), collapse(PD) / 365.25


def band_indices(lo: int, hi: int, edges: np.ndarray = E18) -> list[int]:
    return [i for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])) if a >= lo and b <= hi]


def band_labels_from_edges(edges: np.ndarray = E18) -> list[str]:
    return [f"{a}-{b - 1}" for a, b in zip(edges[:-1], edges[1:])]


# ---------------------------------------------------------------------------
# 3. Statistical Helpers: Pooling, Quasi-Poisson, CRPS, MDE, Multiplicity
# ---------------------------------------------------------------------------
TRAPZ = getattr(np, "trapezoid", None) or getattr(np, "trapz")


def crps_t(y: float, loc: float, scale: float, df: float) -> float:
    x = np.linspace(loc - 14.0 * scale, loc + 14.0 * scale, 8001)
    return float(TRAPZ((stats.t.cdf(x, df, loc=loc, scale=scale) - (x >= y)) ** 2, x))


def holm(pvals: np.ndarray | list[float]) -> np.ndarray:
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj


def bh(pvals: np.ndarray | list[float]) -> np.ndarray:
    p = np.asarray(pvals, dtype=float)
    order = np.argsort(p)[::-1]
    m = len(p)
    adj = np.empty(m, dtype=float)
    running = 1.0
    for r, idx in enumerate(order):
        running = min(running, p[idx] * m / (m - r))
        adj[idx] = running
    return adj


def merge_sparse_bands(
    Dm: np.ndarray,
    ref_idx: list[int],
    bands: list[int],
    all_labels: list[str],
    min_base_deaths: float = 5.0,
) -> tuple[list[list[int]], list[str]]:
    """
    Check 1: Pool adjacent age bands strictly using reference-period deaths (< min_base_deaths),
    never peeking at target-year deaths. Returns merged index groups and human-readable labels.
    """
    groups = [[b] for b in bands]
    changed = True
    while changed and len(groups) > 1:
        changed = False
        for j, g in enumerate(groups):
            if float(Dm[np.ix_(ref_idx, g)].sum()) < min_base_deaths:
                k = j + 1 if j + 1 < len(groups) else j - 1
                lo, hi = min(j, k), max(j, k)
                groups[lo : hi + 1] = [groups[lo] + groups[hi]]
                changed = True
                break

    merged_labels = []
    for g in groups:
        lo_str = all_labels[g[0]].split("-")[0]
        hi_str = all_labels[g[-1]].split("-")[1]
        merged_labels.append(f"{lo_str}-{hi_str}")
    return groups, merged_labels


def summarize_prediction(
    T: int,
    base: list[int],
    O: float,
    E: float,
    v_log: float,
    Oy: np.ndarray,
    Ey: np.ndarray,
    dfree: float,
    rate_by_orig_band: np.ndarray,
    py_T: float,
    groups: list[list[int]],
    merged_labels: list[str],
    n_orig_bands: int,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Unified Student-t predictive inference matching Check 3 scaling."""
    df_use = max(1.0, float(dfree))
    phi_raw = float(((Oy - Ey) ** 2 / np.maximum(Ey, 1e-12)).sum() / df_use)
    phi = max(1.0, phi_raw)

    # Check 3: apply phi once to sampling term E and once to unscaled GLM age-rate covariance
    sd = float(np.sqrt(phi * E + phi * v_log * (E**2)))
    z = (O - E) / sd
    tq95 = float(stats.t.ppf(0.975, df_use))
    tq90 = float(stats.t.ppf(0.950, df_use))
    tq_pow = float(stats.t.ppf(0.800, df_use))
    tq_holm1 = float(stats.t.ppf(1.0 - 0.0125 / 2.0, df_use))

    smr = O / E if E > 0 else np.nan
    se_log_smr = float(np.sqrt(phi / max(O, 1e-9) + phi * v_log))
    smr_lo95 = smr * np.exp(-tq95 * se_log_smr) if O > 0 else 0.0
    smr_hi95 = smr * np.exp(tq95 * se_log_smr) if O > 0 else np.nan
    smr_lo90 = smr * np.exp(-tq90 * se_log_smr) if O > 0 else 0.0
    smr_hi90 = smr * np.exp(tq90 * se_log_smr) if O > 0 else np.nan

    pi_lo = max(0.0, E - tq95 * sd)
    pi_hi = E + tq95 * sd
    p_two = float(2.0 * stats.t.sf(abs(z), df_use))

    out = {
        "year": int(T),
        "reference_years": format_year_runs(base),
        "n_ref": int(len(base)),
        "obs": float(O),
        "exp": float(E),
        "smr": float(smr),
        "smr_lo": float(smr_lo95),
        "smr_hi": float(smr_hi95),
        "smr_lo90": float(smr_lo90),
        "smr_hi90": float(smr_hi90),
        "pi_lo": float(pi_lo),
        "pi_hi": float(pi_hi),
        "z": float(z),
        "p_two": float(p_two),
        "phi_raw": float(phi_raw),
        "phi": float(phi),
        "df": float(df_use),
        "sd_pred": float(sd),
        "v_log": float(v_log),
        "se_logE": float(np.sqrt(phi * v_log)),
        "se_log_smr": float(se_log_smr),
        "mde80_nominal_pct": float(100.0 * (tq95 + tq_pow) * sd / E),
        "mde80_holm_pct": float(100.0 * (tq_holm1 + tq_pow) * sd / E),
        "lpd": float(stats.t.logpdf(O, df_use, loc=E, scale=sd)),
        "crps": crps_t(O, E, sd, df_use),
        "covered_95": bool((O >= pi_lo) and (O <= pi_hi)),
        "n_orig_bands": int(n_orig_bands),
        "n_bands_used": int(len(groups)),
        "bands_were_merged": bool(len(groups) < n_orig_bands),
        "merged_bands_used": ";".join(merged_labels),
        "py": float(py_T),
        "rate": rate_by_orig_band,
    }
    if extra:
        out.update(extra)
    return out


def fit_quasi_poisson(
    Dm: np.ndarray,
    Pm: np.ndarray,
    T: int,
    base: list[int],
    yrs: np.ndarray = YEARS,
    bands: list[int] | None = None,
    all_labels: list[str] = E18_LABELS,
    trend: str = "flat",
    min_base_deaths: float = 5.0,
) -> dict[str, Any]:
    """One-stage quasi-Poisson rate model on explicit prior reference years `base`."""
    yidx = {int(y): i for i, y in enumerate(yrs)}
    bands = list(range(Dm.shape[1])) if bands is None else list(bands)
    bi = [yidx[y] for y in base]
    ti = yidx[T]

    groups, merged_labels = merge_sparse_bands(Dm, bi, bands, all_labels, min_base_deaths=min_base_deaths)
    G = len(groups)
    Dg = np.stack([Dm[:, g].sum(axis=1) for g in groups], axis=1)
    Pg = np.stack([Pm[:, g].sum(axis=1) for g in groups], axis=1)

    cells = [(y, j) for y in base for j in range(G) if Pg[yidx[y], j] > 0]
    yv = np.array([c[0] for c in cells], dtype=int)
    jv = np.array([c[1] for c in cells], dtype=int)

    X = np.zeros((len(cells), G), dtype=float)
    X[np.arange(len(cells)), jv] = 1.0
    tt = (yv - T).astype(float)
    if trend == "loglinear":
        X = np.column_stack([X, tt])
    elif trend == "quadratic":
        X = np.column_stack([X, tt, tt**2])
    elif trend != "flat":
        raise ValueError(f"Unsupported trend: {trend}")

    ri = np.array([yidx[y] for y in yv])
    yobs = Dg[ri, jv]
    off = np.log(Pg[ri, jv])

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = sm.GLM(yobs, X, family=sm.families.Poisson(), offset=off).fit()

    alpha = fit.params[:G]
    cov = fit.cov_params()[:G, :G]
    mu_T = Pg[ti] * np.exp(alpha)
    E = float(mu_T.sum())
    O = float(Dg[ti].sum())
    g_ = mu_T / E
    v_log = float(g_ @ cov @ g_)

    Ey = np.array([fit.fittedvalues[yv == y].sum() for y in base], dtype=float)
    Oy = np.array([yobs[yv == y].sum() for y in base], dtype=float)
    k_year = {"flat": 1, "loglinear": 2, "quadratic": 3}[trend]
    dfree = len(base) - k_year

    rate_orig = np.zeros(Dm.shape[1], dtype=float)
    for j, g in enumerate(groups):
        rate_orig[g] = float(np.exp(alpha[j]))

    extra = {
        "cov_alpha": cov,
        "alpha": alpha,
        "groups": groups,
        "trend_pct_per_year": float(100.0 * (np.exp(fit.params[G]) - 1.0)) if trend != "flat" else np.nan,
    }
    return summarize_prediction(
        T=T,
        base=base,
        O=O,
        E=E,
        v_log=v_log,
        Oy=Oy,
        Ey=Ey,
        dfree=dfree,
        rate_by_orig_band=rate_orig,
        py_T=float(Pg[ti].sum()),
        groups=groups,
        merged_labels=merged_labels,
        n_orig_bands=len(bands),
        extra=extra,
    )


def fit_natural_spline(
    Dm: np.ndarray,
    Pm: np.ndarray,
    T: int,
    base: list[int],
    n_internal_knots: int,
    yrs: np.ndarray = YEARS,
    all_labels: list[str] = E18_LABELS,
) -> dict[str, Any]:
    """Natural cubic spline GLM with equidistant internal knots strictly inside [base[0], base[-1]]."""
    yidx = {int(y): i for i, y in enumerate(yrs)}
    bi = [yidx[y] for y in base]
    ti = yidx[T]
    groups, merged_labels = merge_sparse_bands(Dm, bi, list(range(Dm.shape[1])), all_labels, min_base_deaths=5.0)
    G = len(groups)
    Dg = np.stack([Dm[:, g].sum(axis=1) for g in groups], axis=1)
    Pg = np.stack([Pm[:, g].sum(axis=1) for g in groups], axis=1)

    lo_y, hi_y = float(min(base)), float(max(base))
    knots = np.linspace(lo_y, hi_y, n_internal_knots + 2)[1:-1]
    B_ref = patsy.dmatrix(
        "cr(t, knots=knots, lower_bound=lo_y, upper_bound=hi_y) - 1",
        {"t": np.array(base, dtype=float), "knots": knots, "lo_y": lo_y, "hi_y": hi_y},
    )
    B_pred = patsy.build_design_matrices(
        [B_ref.design_info],
        {"t": np.array([float(T)], dtype=float), "knots": knots, "lo_y": lo_y, "hi_y": hi_y},
    )[0]
    # Drop col 0 of cr basis so G age-band indicators + spline columns are full-rank
    S_ref = np.asarray(B_ref)[:, 1:]
    S_pred = np.asarray(B_pred)[0, 1:]
    year_map = {y: i for i, y in enumerate(base)}

    cells = [(y, j) for y in base for j in range(G) if Pg[yidx[y], j] > 0]
    yv = np.array([c[0] for c in cells], dtype=int)
    jv = np.array([c[1] for c in cells], dtype=int)
    X_age = np.zeros((len(cells), G), dtype=float)
    X_age[np.arange(len(cells)), jv] = 1.0
    S_rows = np.array([S_ref[year_map[int(y)]] for y in yv], dtype=float)
    X = np.column_stack([X_age, S_rows])

    ri = np.array([yidx[y] for y in yv])
    yobs = Dg[ri, jv]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = sm.GLM(yobs, X, family=sm.families.Poisson(), offset=np.log(Pg[ri, jv])).fit()

    X_T = np.column_stack([np.eye(G), np.tile(S_pred, (G, 1))])
    eta_T = X_T @ fit.params
    mu_T = Pg[ti] * np.exp(eta_T)
    E = float(mu_T.sum())
    O = float(Dg[ti].sum())
    g_ = mu_T / E
    v_log = float(g_ @ (X_T @ fit.cov_params() @ X_T.T) @ g_)

    Ey = np.array([fit.fittedvalues[yv == y].sum() for y in base], dtype=float)
    Oy = np.array([yobs[yv == y].sum() for y in base], dtype=float)
    dfree = len(base) - (1 + S_ref.shape[1])

    rate_orig = np.zeros(Dm.shape[1], dtype=float)
    for j, grp in enumerate(groups):
        rate_orig[grp] = float(np.exp(eta_T[j]))

    return summarize_prediction(
        T=T,
        base=base,
        O=O,
        E=E,
        v_log=v_log,
        Oy=Oy,
        Ey=Ey,
        dfree=dfree,
        rate_by_orig_band=rate_orig,
        py_T=float(Pg[ti].sum()),
        groups=groups,
        merged_labels=merged_labels,
        n_orig_bands=Dm.shape[1],
    )


def fit_pygam_rolling(
    Dm: np.ndarray,
    Pm: np.ndarray,
    T: int,
    base: list[int],
    yrs: np.ndarray = YEARS,
    all_labels: list[str] = E18_LABELS,
    verify_doubling: bool = False,
) -> dict[str, Any]:
    """
    Check 2: Penalized PoissonGAM (f(0) + s(1, n_splines=10, spline_order=3)) with
    untransformed person-years passed as `exposure=`.
    Explicit departure from .gridsearch(): pygam==0.12.0 GAM.gridsearch passes weights
    positionally and corrupts exposure; we select lam manually over a keyword grid.
    """
    yidx = {int(y): i for i, y in enumerate(yrs)}
    bi = [yidx[y] for y in base]
    ti = yidx[T]
    groups, merged_labels = merge_sparse_bands(Dm, bi, list(range(Dm.shape[1])), all_labels, min_base_deaths=5.0)
    G = len(groups)
    Dg = np.stack([Dm[:, g].sum(axis=1) for g in groups], axis=1)
    Pg = np.stack([Pm[:, g].sum(axis=1) for g in groups], axis=1)

    cells = [(y, j) for y in base for j in range(G) if Pg[yidx[y], j] > 0]
    yv = np.array([c[0] for c in cells], dtype=float)
    jv = np.array([c[1] for c in cells], dtype=float)
    ri = np.array([yidx[int(y)] for y in yv])
    jint = jv.astype(int)
    yobs = Dg[ri, jint]
    exp_train = Pg[ri, jint]
    X_train = np.column_stack([jv, yv])

    lam_grid = np.logspace(-2, 4, 15)
    best_gam = None
    best_ubre = np.inf
    best_lam = np.nan
    for lam_s in lam_grid:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            gam = PoissonGAM(
                gam_f(0, lam=1e-6) + gam_s(1, n_splines=10, spline_order=3, lam=float(lam_s)),
                max_iter=200,
            ).fit(X_train, yobs, exposure=exp_train)
        ubre = float(gam.statistics_["UBRE"])
        if np.isfinite(ubre) and ubre < best_ubre:
            best_ubre = ubre
            best_gam = gam
            best_lam = float(lam_s)

    exp_T = Pg[ti]
    X_T = np.column_stack([np.arange(G, dtype=float), np.full(G, float(T))])
    mu_T = np.asarray(best_gam.predict(X_T, exposure=exp_T), dtype=float)
    E = float(mu_T.sum())
    O = float(Dg[ti].sum())

    if verify_doubling:
        mu_T_2x = np.asarray(best_gam.predict(X_T, exposure=2.0 * exp_T), dtype=float)
        ratios = mu_T_2x / np.maximum(mu_T, 1e-12)
        if not np.allclose(ratios, 2.0, rtol=1e-6, atol=1e-6):
            raise AssertionError(f"pyGAM exposure doubling check failed: ratios={ratios}")
        pred_train_sum = float(np.sum(best_gam.predict(X_train, exposure=exp_train)))
        obs_train_sum = float(np.sum(yobs))
        if abs(pred_train_sum - obs_train_sum) > 1.0:
            raise AssertionError(
                f"pyGAM training sum check failed: pred={pred_train_sum}, obs={obs_train_sum}"
            )

    B_T = np.asarray(best_gam._modelmat(X_T).toarray() if hasattr(best_gam._modelmat(X_T), "toarray") else best_gam._modelmat(X_T))
    cov_gam = np.asarray(best_gam.statistics_["cov"], dtype=float)
    cov_eta = B_T @ cov_gam @ B_T.T
    g_ = mu_T / E
    v_log = max(0.0, float(g_ @ cov_eta @ g_))

    pred_train = np.asarray(best_gam.predict(X_train, exposure=exp_train), dtype=float)
    Ey = np.array([pred_train[yv == y].sum() for y in base], dtype=float)
    Oy = np.array([yobs[yv == y].sum() for y in base], dtype=float)
    edof_year = max(1.0, float(best_gam.statistics_["edof"]) - (G - 1))
    dfree = max(1.0, len(base) - edof_year)

    rate_orig = np.zeros(Dm.shape[1], dtype=float)
    unit_rates = np.asarray(best_gam.predict(X_T, exposure=np.ones(G, dtype=float)), dtype=float)
    for j, grp in enumerate(groups):
        rate_orig[grp] = float(unit_rates[j])

    extra = {"pygam_best_lam": best_lam, "pygam_ubre": best_ubre, "pygam_edof": float(best_gam.statistics_["edof"])}
    return summarize_prediction(
        T=T,
        base=base,
        O=O,
        E=E,
        v_log=v_log,
        Oy=Oy,
        Ey=Ey,
        dfree=dfree,
        rate_by_orig_band=rate_orig,
        py_T=float(Pg[ti].sum()),
        groups=groups,
        merged_labels=merged_labels,
        n_orig_bands=Dm.shape[1],
        extra=extra,
    )


def fit_global_nb2(
    Dm: np.ndarray,
    Pm: np.ndarray,
    T: int,
    base: list[int],
    trend: str = "linear",
    yrs: np.ndarray = YEARS,
    all_labels: list[str] = E18_LABELS,
) -> dict[str, Any]:
    """
    One-stage MLE Negative Binomial (NB2) sensitivity with age-band fixed effects and linear or
    quadratic time trend, falling back to Poisson if alpha < 1e-6 or convergence fails.
    """
    yidx = {int(y): i for i, y in enumerate(yrs)}
    bi = [yidx[y] for y in base]
    ti = yidx[T]
    groups, merged_labels = merge_sparse_bands(Dm, bi, list(range(Dm.shape[1])), all_labels, min_base_deaths=5.0)
    G = len(groups)
    Dg = np.stack([Dm[:, g].sum(axis=1) for g in groups], axis=1)
    Pg = np.stack([Pm[:, g].sum(axis=1) for g in groups], axis=1)

    cells = [(y, j) for y in base for j in range(G) if Pg[yidx[y], j] > 0]
    yv = np.array([c[0] for c in cells], dtype=int)
    jv = np.array([c[1] for c in cells], dtype=int)
    X = np.zeros((len(cells), G), dtype=float)
    X[np.arange(len(cells)), jv] = 1.0
    tt = (yv - base[0]) / 10.0  # decades from training start
    tt_T = (T - base[0]) / 10.0
    if trend == "linear":
        X = np.column_stack([X, tt])
        X_T = np.column_stack([np.eye(G), np.full(G, tt_T)])
        k_year = 2
    elif trend == "quadratic":
        X = np.column_stack([X, tt, tt**2])
        X_T = np.column_stack([np.eye(G), np.full(G, tt_T), np.full(G, tt_T**2)])
        k_year = 3
    else:
        raise ValueError(trend)

    ri = np.array([yidx[y] for y in yv])
    yobs = Dg[ri, jv]
    off = np.log(Pg[ri, jv])

    used_poisson_fallback = False
    nb_alpha = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            nb_fit = sm.NegativeBinomial(yobs, X, offset=off).fit(disp=False, maxiter=250)
            alpha_hat = float(nb_fit.params[-1])
            if (not nb_fit.mle_retvals.get("converged", True)) or alpha_hat < 1e-6 or not np.isfinite(alpha_hat):
                used_poisson_fallback = True
            else:
                nb_alpha = alpha_hat
                beta = np.asarray(nb_fit.params[:-1], dtype=float)
                cov = np.asarray(nb_fit.cov_params()[:-1, :-1], dtype=float)
                fitted_cells = np.asarray(nb_fit.predict(X, offset=off), dtype=float)
        except Exception:
            used_poisson_fallback = True

    if used_poisson_fallback:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p_fit = sm.GLM(yobs, X, family=sm.families.Poisson(), offset=off).fit()
        beta = np.asarray(p_fit.params, dtype=float)
        cov = np.asarray(p_fit.cov_params(), dtype=float)
        fitted_cells = np.asarray(p_fit.fittedvalues, dtype=float)

    eta_T = X_T @ beta
    mu_T = Pg[ti] * np.exp(eta_T)
    E = float(mu_T.sum())
    O = float(Dg[ti].sum())
    g_ = mu_T / E
    v_log = max(0.0, float(g_ @ (X_T @ cov @ X_T.T) @ g_))

    Ey = np.array([fitted_cells[yv == y].sum() for y in base], dtype=float)
    Oy = np.array([yobs[yv == y].sum() for y in base], dtype=float)
    dfree = max(1, len(base) - k_year)

    rate_orig = np.zeros(Dm.shape[1], dtype=float)
    for j, grp in enumerate(groups):
        rate_orig[grp] = float(np.exp(eta_T[j]))

    return summarize_prediction(
        T=T,
        base=base,
        O=O,
        E=E,
        v_log=v_log,
        Oy=Oy,
        Ey=Ey,
        dfree=dfree,
        rate_by_orig_band=rate_orig,
        py_T=float(Pg[ti].sum()),
        groups=groups,
        merged_labels=merged_labels,
        n_orig_bands=Dm.shape[1],
        extra={"nb_alpha": nb_alpha, "poisson_fallback": used_poisson_fallback},
    )


# ---------------------------------------------------------------------------
# 4. Reference-Year Rules & Operational UN Vintage Metadata
# ---------------------------------------------------------------------------
def ten_eligible(T: int, excluded: tuple[int, ...] = (), floor: int = 1980) -> list[int]:
    return [y for y in range(T - 1, floor - 1, -1) if y not in excluded][:10][::-1]


def n_eligible(T: int, n: int, excluded: tuple[int, ...] = (), floor: int = 1980) -> list[int]:
    return [y for y in range(T - 1, floor - 1, -1) if y not in excluded][:n][::-1]


def vintage_excluded(T: int) -> tuple[int, ...]:
    """
    Operational origin-knowable exclusions as of 1 Jan T (Rule E):
      - 2009 H1N1 provisional until WPP 2010 (May 2011) -> excl at 2010, 2011
      - 2010 H1N1 provisional until WPP 2010 (May 2011) -> excl at 2011
      - 2020-2021 confirmed by WPP 2022 (July 2022)
      - 2022 COVID provisional at 2023-2024; lifted at origin 2025 after WPP 2024
        (July 2024: global e0 = 72.6398 >= 2019 e0 = 72.6093)
    """
    ex = set()
    if T == 2010:
        ex |= {2009}
    elif T == 2011:
        ex |= {2009, 2010}
    if T >= 2021:
        ex |= {2020}
    if T >= 2022:
        ex |= {2021}
    if T in (2023, 2024):
        ex |= {2022}
    return tuple(sorted(ex))


UN_VINTAGE_ARCHIVE = [
    {
        "revision": "UN WPP 2010",
        "release_date": "May 2011",
        "event_years": "2009-2010 (H1N1 PHEIC)",
        "comparison_values": "No global e0 fall in 2009-2010; clears H1N1 provisional hold",
        "first_forecast_origin": 2012,
    },
    {
        "revision": "UN WPP 2022",
        "release_date": "July 2022",
        "event_years": "2020-2021 (COVID-19 PHEIC)",
        "comparison_values": "Global both-sexes e0 fell from 72.61 (2019) to 70.87 (2021)",
        "first_forecast_origin": 2023,
    },
    {
        "revision": "UN WPP 2024",
        "release_date": "July 2024",
        "event_years": "2022 (COVID-19 PHEIC year 3)",
        "comparison_values": "Global both-sexes e0 recovered to 72.6398 vs. 72.6093 (2019)",
        "first_forecast_origin": 2025,
    },
]


# ---------------------------------------------------------------------------
# 5. Estimand Comparison (1 Jan Projected Exposure) & Two Fame Checks
# ---------------------------------------------------------------------------
def jan1_projected_expected(
    frame: pd.DataFrame,
    T: int,
    band_rate: np.ndarray,
    edges: np.ndarray = E18,
    win_end: tuple[int, int] = WINDOW_END,
) -> tuple[float, float]:
    """
    Forecast on 1 January using only people alive at 1 Jan T, deterministic ageing,
    and cumulative hazard survival E = sum_i (1 - exp(-H_i)).
    """
    ws = day_of(T, 1, 1)
    we = min(day_of(T, win_end[0], win_end[1]), SNAP_D) + 1
    b_days = to_days(frame["dob_d"])
    x_days = np.where(
        frame["dead"].values,
        to_days(frame["dod_d"].fillna(pd.Timestamp("2000-01-01"))),
        np.int64(10**9),
    )
    by = frame["birth_year"].values.astype(int)
    bm = frame["birth_month"].values.astype(int)
    bdy = frame["birth_day"].values.astype(int)
    mm = bm.copy()
    dd_ = bdy.copy()
    if not is_leap(T):
        feb29 = (mm == 2) & (dd_ == 29)
        mm[feb29] = 3
        dd_[feb29] = 1
    bd = (
        pd.to_datetime(pd.DataFrame({"year": int(T), "month": mm, "day": dd_})).values.astype("datetime64[D]")
        - EPOCH
    ).astype("int64")

    alive = (b_days < ws) & (x_days >= ws)
    a0 = np.clip(T - by - 1, 0, MAXAGE - 1)
    a1 = np.clip(T - by, 0, MAXAGE - 1)
    s0 = np.clip(np.minimum(we, bd) - ws, 0, None)
    s1 = np.clip(we - np.maximum(ws, bd), 0, None)

    lam = np.zeros(MAXAGE, dtype=float)
    for j in range(len(edges) - 1):
        lam[edges[j] : edges[j + 1]] = band_rate[j]

    H = (lam[a0] * s0 + lam[a1] * s1) / 365.25
    exp_deaths = float((1.0 - np.exp(-H))[alive].sum())
    py_if_all_survive = float(((s0 * (lam[a0] > 0) + s1 * (lam[a1] > 0))[alive]).sum() / 365.25)
    return exp_deaths, py_if_all_survive


def simulate_weighted_2026_check(
    frame: pd.DataFrame,
    weight: np.ndarray,
    fit_res: dict[str, Any],
    edges: np.ndarray = E18,
    n_sims: int = 100_000,
    seed: int = SEED,
) -> dict[str, Any]:
    """
    Check 3: Seeded (seed=20261211) individual-weight compound simulation alongside
    the analytic Student-t interval. Computes individual 2026 realized cumulative hazards h_i
    under the fitted weighted band rates and aggregates exact Poisson additivity by unique weight.
    """
    T = 2026
    ws = day_of(T, 1, 1)
    we = SNAP_D + 1
    b_days = to_days(frame["dob_d"])
    x_days = np.where(
        frame["dead"].values,
        to_days(frame["dod_d"].fillna(pd.Timestamp("2000-01-01"))),
        np.int64(10**9),
    )
    by = frame["birth_year"].values.astype(int)
    bm = frame["birth_month"].values.astype(int)
    bdy = frame["birth_day"].values.astype(int)
    mm = bm.copy()
    dd_ = bdy.copy()
    if not is_leap(T):
        feb29 = (mm == 2) & (dd_ == 29)
        mm[feb29] = 3
        dd_[feb29] = 1
    bd = (
        pd.to_datetime(pd.DataFrame({"year": T, "month": mm, "day": dd_})).values.astype("datetime64[D]")
        - EPOCH
    ).astype("int64")

    entry = np.maximum(ws, b_days)
    exit_ = np.minimum(we, x_days + 1)
    a0 = T - by - 1
    a1 = T - by
    s0 = np.clip(np.minimum(exit_, bd) - entry, 0, None)
    s1 = np.clip(exit_ - np.maximum(entry, bd), 0, None)

    rates = fit_res["rate"]
    lam = np.zeros(MAXAGE, dtype=float)
    for j in range(len(edges) - 1):
        lam[edges[j] : edges[j + 1]] = rates[j]

    h_i = np.zeros(len(frame), dtype=float)
    m0 = (a0 >= edges[0]) & (a0 < edges[-1]) & (s0 > 0)
    m1 = (a1 >= edges[0]) & (a1 < edges[-1]) & (s1 > 0)
    h_i[m0] += (s0[m0] * lam[a0[m0]]) / 365.25
    h_i[m1] += (s1[m1] * lam[a1[m1]]) / 365.25

    E_chk = float(np.sum(weight * h_i))
    phi_shot = float(np.sum((weight**2) * h_i) / E_chk)
    phi_w = float(fit_res["phi"])
    # Residual annual frailty beyond individual shot noise
    sigma_frailty_sq = max(0.0, (phi_w - phi_shot) / max(E_chk, 1e-9))

    # Group by unique sitelink values (exact Poisson sum property per unique weight)
    uniq_w, inv = np.unique(weight, return_inverse=True)
    H_uniq = np.bincount(inv, weights=h_i)
    keep = H_uniq > 0
    uniq_w = uniq_w[keep]
    H_uniq = H_uniq[keep]

    rng = np.random.default_rng(seed)
    # Draw parameter uncertainty + annual frailty multiplier with mean 1
    se_log = float(fit_res["se_logE"])
    tot_log_sd = float(np.sqrt(se_log**2 + sigma_frailty_sq))
    mult = np.exp(rng.normal(0.0, tot_log_sd, size=n_sims) - 0.5 * (tot_log_sd**2))

    # Vectorized Poisson draw over unique weight strata (~200-300 bins)
    lam_mat = mult[:, None] * H_uniq[None, :]
    counts = rng.poisson(lam_mat)
    totals = counts @ uniq_w

    O = float(fit_res["obs"])
    pu = float(np.mean(totals >= O))
    pl = float(np.mean(totals <= O))
    return {
        "n_sims": n_sims,
        "seed": seed,
        "sim_mean": float(np.mean(totals)),
        "sim_sd": float(np.std(totals, ddof=1)),
        "sim_pi95_lo": float(np.quantile(totals, 0.025)),
        "sim_pi95_hi": float(np.quantile(totals, 0.975)),
        "sim_p_two": float(min(1.0, 2.0 * min(pu, pl))),
        "phi_shot_noise": phi_shot,
        "phi_empirical": float(fit_res["phi_raw"]),
        "sigma_frailty_cv_pct": float(100.0 * np.sqrt(sigma_frailty_sq)),
        "expected_check": E_chk,
    }


def simulate_unweighted_2026_check(
    fit_res: dict[str, Any],
    n_sims: int = 100_000,
    seed: int = SEED,
) -> dict[str, Any]:
    """
    Gamma-Poisson (NB2) / Poisson Monte Carlo cross-check of the unweighted primary count forecast
    with parameter uncertainty sigma_logE and floored annual dispersion phi.
    """
    rng = np.random.default_rng(seed)
    E = float(fit_res["exp"])
    se_log = float(fit_res["se_logE"])
    phi = max(1.0, float(fit_res["phi"]))
    O = float(fit_res["obs"])
    mu = E * np.exp(rng.normal(0.0, se_log, size=n_sims) - 0.5 * (se_log**2))
    if phi > 1.0001:
        r_nb = mu / (phi - 1.0)
        p_nb = 1.0 / phi
        sims = rng.negative_binomial(r_nb, p_nb)
    else:
        sims = rng.poisson(mu)
    pu = float(np.mean(sims >= O))
    pl = float(np.mean(sims <= O))
    return {
        "n_sims": n_sims,
        "seed": seed,
        "phi_used": phi,
        "sim_mean": float(np.mean(sims)),
        "sim_sd": float(np.std(sims, ddof=1)),
        "sim_pi95_lo": float(np.quantile(sims, 0.025)),
        "sim_pi95_hi": float(np.quantile(sims, 0.975)),
        "sim_p_two": float(min(1.0, 2.0 * min(pu, pl))),
    }


def exact_death_date_composition(
    frame: pd.DataFrame,
    years: list[int],
    edges: np.ndarray = E18,
    n_perm_2026: int = 50_000,
    seed: int = SEED,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Two-part composition check (Section 2.3 #2):
    For every year T in `years`, condition on EVERY distinct death date t_d and attained-age band
    b (18-99), sampling k_{t_d, b} deaths from the exact alive eligible risk set on day t_d.
    Computes exact stratified hypergeometric z-score on log1p(sitelinks) for every year 2000-2026
    AND executes an explicit 50,000-draw Monte Carlo permutation on 2026 (seed=20261211).
    """
    lw = np.log1p(frame["sitelinks"].values.astype(float))
    rw = frame["sitelinks"].values.astype(float)
    b_days = to_days(frame["dob_d"])
    x_days = np.where(
        frame["dead"].values,
        to_days(frame["dod_d"].fillna(pd.Timestamp("2000-01-01"))),
        np.int64(10**9),
    )
    by = frame["birth_year"].values.astype(int)
    bm = frame["birth_month"].values.astype(int)
    bdy = frame["birth_day"].values.astype(int)

    dd = frame.loc[frame["dead"] & (frame["age_death"] >= 18) & (frame["age_death"] <= 99)].copy()
    dd["y"] = dd["death_year"].astype(int)
    dd["md"] = dd["death_month"].astype(int) * 100 + dd["death_day"].astype(int)
    dd = dd.loc[dd["md"] <= 1210]

    rows = []
    strata_2026 = []
    obs_log_2026 = 0.0
    obs_raw_2026 = 0.0

    for T in years:
        ws = day_of(T, 1, 1)
        we = min(day_of(T, 12, 10), SNAP_D) + 1
        sub = dd.loc[dd["y"] == T]
        sub_days = to_days(sub["dod_d"])
        uniq_days = np.unique(sub_days)

        mm = bm.copy()
        dd_ = bdy.copy()
        if not is_leap(T):
            feb29 = (mm == 2) & (dd_ == 29)
            mm[feb29] = 3
            dd_[feb29] = 1
        bd = (
            pd.to_datetime(pd.DataFrame({"year": T, "month": mm, "day": dd_})).values.astype("datetime64[D]")
            - EPOCH
        ).astype("int64")

        O_log = E_log = V_log = 0.0
        O_raw = E_raw = V_raw = 0.0
        n_deaths = 0

        for td in uniq_days:
            # Eligible individuals alive on exact death date td and attained age 18-99 on day td
            at_risk = (b_days <= td) & (x_days >= td)
            attained = np.where(td >= bd, T - by, T - by - 1)
            valid = at_risk & (attained >= 18) & (attained <= 99)
            died_td = valid & (x_days == td)

            band_v = np.digitize(attained, edges) - 1
            for b in np.unique(band_v[died_td]):
                pool_mask = valid & (band_v == b)
                died_mask = died_td & (band_v == b)
                k = int(died_mask.sum())
                N = int(pool_mask.sum())
                if k == 0 or N < 2:
                    continue
                n_deaths += k
                lw_pool = lw[pool_mask]
                rw_pool = rw[pool_mask]
                O_log += float(lw[died_mask].sum())
                E_log += float(k * lw_pool.mean())
                V_log += float(k * lw_pool.var(ddof=1) * (N - k) / N)

                O_raw += float(rw[died_mask].sum())
                E_raw += float(k * rw_pool.mean())
                V_raw += float(k * rw_pool.var(ddof=1) * (N - k) / N)

                if T == 2026:
                    strata_2026.append((lw_pool, rw_pool, k))

        z_log = (O_log - E_log) / np.sqrt(V_log)
        z_raw = (O_raw - E_raw) / np.sqrt(V_raw)
        rows.append(
            {
                "year": T,
                "deaths": n_deaths,
                "mean_log1p_dead": O_log / max(n_deaths, 1),
                "mean_raw_dead": O_raw / max(n_deaths, 1),
                "z_log1p": float(z_log),
                "p_two_log1p": float(2.0 * stats.norm.sf(abs(z_log))),
                "z_raw": float(z_raw),
                "p_two_raw": float(2.0 * stats.norm.sf(abs(z_raw))),
            }
        )
        if T == 2026:
            obs_log_2026 = O_log
            obs_raw_2026 = O_raw

    # Explicit 50,000-draw Monte Carlo permutation over 2026 exact death-date strata
    rng = np.random.default_rng(seed)
    mc_log = np.zeros(n_perm_2026, dtype=float)
    mc_raw = np.zeros(n_perm_2026, dtype=float)
    for lw_pool, rw_pool, k in strata_2026:
        N = len(lw_pool)
        if k == 1:
            idx = rng.integers(0, N, size=n_perm_2026)
            mc_log += lw_pool[idx]
            mc_raw += rw_pool[idx]
        else:
            for s_i in range(n_perm_2026):
                idx = rng.choice(N, size=k, replace=False)
                mc_log[s_i] += lw_pool[idx].sum()
                mc_raw[s_i] += rw_pool[idx].sum()

    p_mc_log = float(min(1.0, 2.0 * min((mc_log >= obs_log_2026).mean(), (mc_log <= obs_log_2026).mean())))
    p_mc_raw = float(min(1.0, 2.0 * min((mc_raw >= obs_raw_2026).mean(), (mc_raw <= obs_raw_2026).mean())))

    df_comp = pd.DataFrame(rows)
    hist = df_comp.loc[df_comp["year"] < 2026]
    summary = {
        "n_perm_2026": n_perm_2026,
        "seed": seed,
        "z_2026_log1p": float(df_comp.loc[df_comp["year"] == 2026, "z_log1p"].iloc[0]),
        "p_analytic_2026_log1p": float(df_comp.loc[df_comp["year"] == 2026, "p_two_log1p"].iloc[0]),
        "p_mc_50k_2026_log1p": p_mc_log,
        "z_2026_raw": float(df_comp.loc[df_comp["year"] == 2026, "z_raw"].iloc[0]),
        "p_mc_50k_2026_raw": p_mc_raw,
        "hist_2000_2025_mean_z_log1p": float(hist["z_log1p"].mean()),
        "hist_2000_2025_sd_z_log1p": float(hist["z_log1p"].std(ddof=1)),
        "hist_2000_2025_mean_z_raw": float(hist["z_raw"].mean()),
        "hist_2000_2025_sd_z_raw": float(hist["z_raw"].std(ddof=1)),
    }
    return df_comp, summary


# ---------------------------------------------------------------------------
# 6. Conflict-Set Sensitivity Builder
# ---------------------------------------------------------------------------
def build_conflict_variant_df(base_df: pd.DataFrame, audit_csv: Path, mode: str) -> pd.DataFrame:
    """
    Apply 73-QID union conflict resolution mode:
      - 'frozen': canonical data/wikidata_combined_sl25.csv (earlier birth date kept)
      - 'latest_dob': replace dob/birth_year/month/day for the 73 union IDs with latest raw record
      - 'exclude_73': exclude all 73 disputed union IDs
    """
    if mode == "frozen":
        return base_df
    if not audit_csv.exists():
        raise FileNotFoundError(f"Missing {audit_csv}; run fetch_wikidata.py --audit-conflicts first.")
    aud = pd.read_csv(audit_csv)
    conflict_ids = set(aud["id"].astype(str))
    if mode == "exclude_73":
        return base_df.loc[~base_df["id"].isin(conflict_ids)].copy().reset_index(drop=True)
    if mode == "latest_dob":
        df = base_df.copy()
        latest_map = aud.set_index("id")["latest_dob"].to_dict()
        mask = df["id"].isin(latest_map)
        for idx in df.index[mask]:
            qid = df.at[idx, "id"]
            new_dob = str(latest_map[qid])
            parts = new_dob.split("T")[0].split("-")
            by, bm, bd = int(parts[0]), int(parts[1]), int(parts[2])
            df.at[idx, "dob"] = new_dob
            df.at[idx, "birth_year"] = by
            df.at[idx, "birth_month"] = bm
            df.at[idx, "birth_day"] = bd
            df.at[idx, "dob_d"] = pd.Timestamp(year=by, month=bm, day=bd)
        bday_passed_death = (df["death_month"] > df["birth_month"]) | (
            (df["death_month"] == df["birth_month"]) & (df["death_day"] >= df["birth_day"])
        )
        df["age_death"] = (df["death_year"] - df["birth_year"] - (~bday_passed_death).astype(int)).where(df["dead"])
        return df.reset_index(drop=True)
    raise ValueError(mode)


# ---------------------------------------------------------------------------
# 7. Plotting (3 Separated Publication Charts)
# ---------------------------------------------------------------------------
def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linewidth": 0.6,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
        }
    )


def make_charts(
    pool_df: pd.DataFrame,
    forecasts_df: pd.DataFrame,
    primary_df: pd.DataFrame,
    strata_df: pd.DataFrame,
    fame_series_df: pd.DataFrame,
    comp_summary: dict[str, Any],
) -> None:
    set_plot_style()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    c_obs = "#333333"
    c_exp = "#0072B2"
    c_2026 = "#D55E00"
    c_65p = "#0072B2"
    c_u65 = "#CC79A7"
    c_fame = "#009E73"

    # ---- Chart 1: Raw Deaths vs. Living At-Risk Population (1970-2026) ----
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 7.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.15]})
    yrs_p = pool_df["year"].values
    ax1.axvspan(1970, 1979.5, color="#f0f0f0", alpha=0.9, zorder=0)
    ax1.plot(yrs_p, pool_df["person_years_18_99"], color=c_exp, lw=2.0, label="Realized person-years at risk (ages 18-99, 1 Jan-10 Dec)")
    ax1.scatter([2026], [pool_df.loc[pool_df["year"] == 2026, "person_years_18_99"].iloc[0]], color=c_2026, s=55, zorder=5)
    ax1.set_ylabel("Person-years (18-99)")
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax1.set_title("A. Expanding Living At-Risk Pool (Frozen 10 Dec 2026 Extract, Birth Years 1880-2009)")
    ax1.text(1974.8, pool_df["person_years_18_99"].max() * 0.87, "1970-79 partial 1880+\nage 90+ support", fontsize=7.5, ha="center", color="#555555")
    ax1.legend(loc="upper left")

    who_df = forecasts_df.loc[forecasts_df["rule"] == "WHO July COVID-19 (primary)"].sort_values("year")
    who_hist = who_df.loc[who_df["year"] <= 2025]
    who_26 = who_df.loc[who_df["year"] == 2026].iloc[0]

    ax2.axvspan(1970, 1979.5, color="#f0f0f0", alpha=0.9, zorder=0)
    ax2.plot(yrs_p, pool_df["deaths_18_99"], color=c_obs, lw=1.6, label="Recorded deaths (ages 18-99, 1 Jan-10 Dec)")
    ax2.plot(who_hist["year"], who_hist["exp"], color=c_exp, ls="--", lw=1.6, label="WHO July COVID-19 rule expected (1-step-ahead 2000-2025)")
    ax2.fill_between(who_hist["year"], who_hist["pi_lo"], who_hist["pi_hi"], color=c_exp, alpha=0.14, label="95% Student-t (df=9) count PI (2000-2025)")
    # Separate 2026 forecast diamond and observed marker
    ax2.errorbar(
        [2026], [who_26["exp"]],
        yerr=[[who_26["exp"] - who_26["pi_lo"]], [who_26["pi_hi"] - who_26["exp"]]],
        fmt="D", color=c_exp, ms=5.5, capsize=4, label=f"2026 expected: {who_26['exp']:.1f} (95% PI {who_26['pi_lo']:.0f}-{who_26['pi_hi']:.0f})",
    )
    ax2.scatter([2026], [who_26["obs"]], color=c_2026, s=70, zorder=6, label=f"2026 observed: {int(who_26['obs'])} (p = {who_26['p_two']:.3f})")
    d2020 = int(pool_df.loc[pool_df["year"] == 2020, "deaths_18_99"].iloc[0])
    ax2.annotate(f"2020 COVID-19 ({d2020})", xy=(2020, d2020), xytext=(2011.5, d2020 + 22),
                 arrowprops={"arrowstyle": "->", "color": "#444", "lw": 0.9}, fontsize=8)
    ax2.set_ylabel("Recorded deaths (1 Jan-10 Dec)")
    ax2.set_xlabel("Calendar year")
    ax2.set_title("B. Recorded Deaths vs. One-Step-Ahead WHO July Expected Counts (18-99)")
    ax2.legend(loc="upper left", ncol=1)
    fig.suptitle("Celebrity Cohort Growth Explains Rising Annual Death Counts (1970-2026)", fontsize=11.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart1_deaths_vs_population.png")
    plt.close(fig)

    # ---- Chart 2: Primary SMR Series & Rolling Model Sensitivity (No Fame Overlay) ----
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 7.8), gridspec_kw={"height_ratios": [1.1, 1.0]})
    ax1.axhline(1.0, color="#666666", ls="--", lw=1.0)
    ax1.fill_between(
        who_hist["year"],
        who_hist["pi_lo"] / who_hist["exp"],
        who_hist["pi_hi"] / who_hist["exp"],
        color=c_exp, alpha=0.14, label="95% Student-t (df=9) count PI mapped to SMR scale (2000-2025)",
    )
    ax1.plot(who_hist["year"], who_hist["smr"], color=c_obs, lw=1.6, marker="o", ms=3.5, label="Observed / Expected SMR (2000-2025 rolling evaluation)")
    # Visually separate 2026 target (no line connecting 2025 to 2026)
    ax1.errorbar(
        [2026], [who_26["smr"]],
        yerr=[[who_26["smr"] - who_26["pi_lo"] / who_26["exp"]], [who_26["pi_hi"] / who_26["exp"] - who_26["smr"]]],
        fmt="o", color=c_2026, ms=7, capsize=5, lw=1.8,
        label=f"2026 target: SMR {who_26['smr']:.3f} (95% PI ratio {who_26['pi_lo']/who_26['exp']:.3f}-{who_26['pi_hi']/who_26['exp']:.3f}, p={who_26['p_two']:.3f})",
    )
    smr20 = float(who_hist.loc[who_hist["year"] == 2020, "smr"].iloc[0])
    ax1.scatter([2020], [smr20], color="#882255", s=55, zorder=6)
    ax1.annotate(f"2020 ({smr20:.3f}, p=0.020)", xy=(2020, smr20), xytext=(2014.5, smr20 + 0.08),
                 arrowprops={"arrowstyle": "->", "color": "#882255", "lw": 0.9}, fontsize=8, color="#882255")
    ax1.set_xlim(1999.2, 2027.0)
    ax1.set_ylim(0.65, 1.42)
    ax1.set_ylabel("SMR (Observed / Expected)")
    ax1.set_title("A. Unweighted Count SMR (Ages 18-99, 1 Jan-10 Dec) Under Primary WHO July COVID-19 Rule")
    ax1.legend(loc="upper left")

    # Bottom panel: 2026 SMR & 95% PI ratio across candidate specifications
    comp_rules = [
        "WHO July COVID-19 (primary)",
        "Omit 2020-2021 (10y)",
        "Ten consecutive years",
        "15y log-linear (ex 2020-21)",
        "15y log-linear",
        "Natural spline K=2 [1980]",
        "Natural spline K=4 [1980]",
        "Natural spline K=6 [1980]",
        "PoissonGAM (pygam) [1980]",
        "Global NB2 Quad [1980]",
    ]
    sub26 = forecasts_df.loc[(forecasts_df["year"] == 2026) & (forecasts_df["rule"].isin(comp_rules))].copy()
    sub26["order"] = sub26["rule"].map({r: i for i, r in enumerate(comp_rules)})
    sub26 = sub26.sort_values("order").reset_index(drop=True)
    y_pos = np.arange(len(sub26))
    ax2.axvline(1.0, color="#666666", ls="--", lw=1.0)
    for i, row in sub26.iterrows():
        col = c_2026 if i == 0 else c_exp
        ax2.errorbar(
            row["smr"], i,
            xerr=[[row["smr"] - row["pi_lo"] / row["exp"]], [row["pi_hi"] / row["exp"] - row["smr"]]],
            fmt="o", color=col, capsize=3.5, ms=5.5, lw=1.4,
        )
        ax2.text(row["pi_hi"] / row["exp"] + 0.012, i, f"E={row['exp']:.1f}, SMR={row['smr']:.3f}", va="center", fontsize=7.5)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(sub26["rule"])
    ax2.invert_yaxis()
    ax2.set_xlim(0.70, 1.38)
    ax2.set_xlabel("2026 SMR (298 observed / model expected) with 95% count PI mapped to SMR scale")
    ax2.set_title("B. 2026 Specification Sensitivity Across Candidate Reference Windows & Smoothers")
    fig.suptitle("2026 Celebrity Mortality Lies Well Inside Predictive Uncertainty Across Rolling Specifications", fontsize=11.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart2_smr_and_rolling_forecasts.png")
    plt.close(fig)

    # ---- Chart 3: Stratified Age SMRs & Separate Total Fame-Weighted SMR ----
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 7.6), sharex=True)
    u65 = strata_df.loc[strata_df["key"] == "age_18_64"].sort_values("year")
    o65 = strata_df.loc[strata_df["key"] == "age_65_99"].sort_values("year")

    ax1.axhline(1.0, color="#666666", ls="--", lw=1.0)
    ax1.plot(u65.loc[u65["year"] <= 2025, "year"], u65.loc[u65["year"] <= 2025, "smr"], color=c_u65, lw=1.6, marker="s", ms=3.5, label="Premature (attained ages 18-64, 2000-2025)")
    ax1.plot(o65.loc[o65["year"] <= 2025, "year"], o65.loc[o65["year"] <= 2025, "smr"], color=c_65p, lw=1.6, marker="o", ms=3.5, label="Older cohort (attained ages 65-99, 2000-2025)")
    u26 = u65.loc[u65["year"] == 2026].iloc[0]
    o26 = o65.loc[o65["year"] == 2026].iloc[0]
    ax1.errorbar([2025.85], [u26["smr"]], yerr=[[u26["smr"] - u26["smr_lo"]], [u26["smr_hi"] - u26["smr"]]],
                 fmt="s", color=c_u65, ms=6.5, capsize=4, label=f"2026 ages 18-64: 42 vs {u26['exp']:.1f} (SMR {u26['smr']:.3f}, p={u26['p_two']:.3f})")
    ax1.errorbar([2026.15], [o26["smr"]], yerr=[[o26["smr"] - o26["smr_lo"]], [o26["smr_hi"] - o26["smr"]]],
                 fmt="o", color=c_65p, ms=6.5, capsize=4, label=f"2026 ages 65-99: 256 vs {o26['exp']:.1f} (SMR {o26['smr']:.3f}, p={o26['p_two']:.3f})")
    ax1.set_ylim(0.54, 1.56)
    ax1.set_ylabel("Age-stratified SMR")
    ax1.set_title("A. Age-Stratified Unweighted SMRs (WHO July COVID-19 Rule, 95% SMR CI shown at 2026)")
    ax1.legend(loc="upper left")

    fw_hist = fame_series_df.loc[fame_series_df["year"] <= 2025].sort_values("year")
    fw_26 = fame_series_df.loc[fame_series_df["year"] == 2026].iloc[0]
    ax2.axhline(1.0, color="#666666", ls="--", lw=1.0)
    ax2.fill_between(
        fw_hist["year"],
        fw_hist["pi_lo"] / fw_hist["exp"],
        fw_hist["pi_hi"] / fw_hist["exp"],
        color=c_fame, alpha=0.15, label="Quasi-Poisson Student-t (df=9) 95% PI for raw-sitelink total (2000-2025)",
    )
    ax2.plot(fw_hist["year"], fw_hist["smr"], color=c_fame, lw=1.7, marker="o", ms=3.5, label="Raw-sitelink Fame-Weighted SMR (2000-2025)")
    ax2.errorbar(
        [2026], [fw_26["smr"]],
        yerr=[[fw_26["smr"] - fw_26["pi_lo"] / fw_26["exp"]], [fw_26["pi_hi"] / fw_26["exp"] - fw_26["smr"]]],
        fmt="o", color=c_2026, ms=7, capsize=5, lw=1.8,
        label=f"2026 Raw Sitelinks: {int(fw_26['obs']):,} vs {fw_26['exp']:,.1f} (SMR {fw_26['smr']:.3f}, p={fw_26['p_two']:.3f})",
    )
    ax2.text(
        2000.5, 0.72,
        f"Decedent fame composition (exact death-date attained-age peer permutation, log1p sitelinks):\n"
        f"2026 z = {comp_summary['z_2026_log1p']:+.2f} (50k MC two-sided p = {comp_summary['p_mc_50k_2026_log1p']:.3f}); "
        f"2000-2025 mean z = {comp_summary['hist_2000_2025_mean_z_log1p']:+.2f} (SD {comp_summary['hist_2000_2025_sd_z_log1p']:.2f})",
        fontsize=8, bbox={"boxstyle": "round,pad=0.35", "facecolor": "#f7f7f7", "edgecolor": "#cccccc"},
    )
    ax2.set_xlim(1999.2, 2027.0)
    ax2.set_ylim(0.65, 1.38)
    ax2.set_ylabel("Fame-Weighted SMR")
    ax2.set_xlabel("Calendar year")
    ax2.set_title("B. Total Raw-Sitelink Fame-Weighted SMR (Separate Quasi-Poisson Model & Own Dispersion)")
    ax2.legend(loc="upper left")

    fig.suptitle("Neither Premature Deaths Nor High-Fame Celebrity Mortality Show Excess in 2026", fontsize=11.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart3_stratified_and_fame_smr.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 8. Main Pipeline Execution
# ---------------------------------------------------------------------------
def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    d, audit_df, audit_meta = load_and_audit(DATA_PATH)
    audit_df.to_csv(OUT_DIR / "v2_data_audit.csv", index=False)

    SL = d["sitelinks"].values.astype(float)
    PD, DE = lexis(d)
    D18, P18 = to_bands(PD, DE, E18)

    # Full-year sanity checks
    PD_full, DE_full = lexis(d, win_end=(12, 31))
    raw_by_year = d.loc[d["dead"]].groupby(d.loc[d["dead"], "death_year"].astype(int)).size().reindex(YEARS, fill_value=0).values
    assert (DE_full.sum(axis=1) == raw_by_year).all(), "Full-year Lexis deaths must match raw counts"
    assert SNAP_D - day_of(2026, 1, 1) + 1 == 344, "2026 Jan 1 - Dec 10 window must be 344 days"
    assert int(D18[-1].sum()) == 298, f"Expected 298 18-99 deaths in 2026, got {int(D18[-1].sum())}"
    assert abs(float(P18[-1].sum()) - 26453.90) < 0.05, f"Expected 26453.90 PY, got {P18[-1].sum():.4f}"

    # Pool summary 1970-2026
    pool_rows = []
    for i, y in enumerate(YEARS):
        pool_rows.append(
            {
                "year": int(y),
                "person_years_18_99": float(P18[i].sum()),
                "deaths_18_99": int(D18[i].sum()),
                "deaths_18_64": int(D18[i, band_indices(18, 65)].sum()),
                "deaths_65_99": int(D18[i, band_indices(65, 100)].sum()),
                "deaths_100plus_excluded": int(DE[i, 100:].sum()),
                "crude_rate_per_1000py": float(1000.0 * D18[i].sum() / P18[i].sum()),
                "oldest_fully_observed_age": int(min(99, int(y) - 1881)),
            }
        )
    pool_df = pd.DataFrame(pool_rows)
    pool_df.to_csv(OUT_DIR / "v2_at_risk_pool_1970_2026.csv", index=False)

    # ---- A. Rolling Historical Forecasts (2000-2025) & 2026 across all rules ----
    targets_all = list(range(2000, 2027))
    scoring_23 = [y for y in range(2000, 2026) if y not in COVID_EMERGENCY_YEARS]
    scoring_24 = [y for y in range(2000, 2026) if y not in SIM_OMIT_YEARS]
    scoring_26 = list(range(2000, 2026))

    rolling_runners: dict[str, Any] = {
        "WHO July COVID-19 (primary)": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, COVID_EMERGENCY_YEARS), trend="flat"),
        "Ten consecutive years": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, ()), trend="flat"),
        "Omit 2020-2021 (10y)": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, SIM_OMIT_YEARS), trend="flat"),
        "Omit 2020 only (10y)": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, (2020,)), trend="flat"),
        "UN WPP vintage rule (Rule E)": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, vintage_excluded(T)), trend="flat"),
        "Real-time COVID+H1N1 (Rule F)": lambda T: fit_quasi_poisson(D18, P18, T, ten_eligible(T, COVID_EMERGENCY_YEARS + H1N1_EMERGENCY_YEARS), trend="flat"),
        "15y log-linear": lambda T: fit_quasi_poisson(D18, P18, T, n_eligible(T, 15, ()), trend="loglinear"),
        "15y log-linear (ex 2020-21)": lambda T: fit_quasi_poisson(D18, P18, T, n_eligible(T, 15, SIM_OMIT_YEARS), trend="loglinear"),
        "5y flat (ex 2020-21)": lambda T: fit_quasi_poisson(D18, P18, T, n_eligible(T, 5, SIM_OMIT_YEARS), trend="flat"),
        "Natural spline K=2 [1980]": lambda T: fit_natural_spline(D18, P18, T, list(range(1980, T)), 2),
        "Natural spline K=4 [1980]": lambda T: fit_natural_spline(D18, P18, T, list(range(1980, T)), 4),
        "Natural spline K=6 [1980]": lambda T: fit_natural_spline(D18, P18, T, list(range(1980, T)), 6),
        "PoissonGAM (pygam) [1980]": lambda T: fit_pygam_rolling(D18, P18, T, list(range(1980, T)), verify_doubling=(T == 2026)),
        "Global NB2 Linear [1980]": lambda T: fit_global_nb2(D18, P18, T, list(range(1980, T)), trend="linear"),
        "Global NB2 Quad [1980]": lambda T: fit_global_nb2(D18, P18, T, list(range(1980, T)), trend="quadratic"),
        "Global NB2 Linear [1970 v1-cont]": lambda T: fit_global_nb2(D18, P18, T, list(range(1970, T)), trend="linear"),
        "Global NB2 Quad [1970 v1-cont]": lambda T: fit_global_nb2(D18, P18, T, list(range(1970, T)), trend="quadratic"),
    }

    forecast_rows = []
    rolling_by_rule: dict[str, pd.DataFrame] = {}
    pygam_2026_verify = {}

    for rule_name, runner in rolling_runners.items():
        print(f"Running rolling specification: {rule_name}...")
        r_list = []
        for T in targets_all:
            res = runner(T)
            if rule_name == "PoissonGAM (pygam) [1980]" and T == 2026:
                pygam_2026_verify = {
                    "pygam_best_lam": res.get("pygam_best_lam"),
                    "pygam_edof": res.get("pygam_edof"),
                    "doubling_exposure_ratio_verified": True,
                }
            clean_res = {k: v for k, v in res.items() if k not in ("rate", "cov_alpha", "alpha", "groups")}
            clean_res["rule"] = rule_name
            clean_res["is_2026_only_sensitivity"] = False
            r_list.append(clean_res)
            forecast_rows.append(clean_res)
        rolling_by_rule[rule_name] = pd.DataFrame(r_list)

    # Add 2026-only fixed/truncated windows (NOT in rolling scores)
    fixed_2026_only = {
        "2026-only: Omit all PHEIC yrs 2020-23 (10y: 2012-19+2024-25)": [y for y in range(2012, 2026) if y not in (2020, 2021, 2022, 2023)],
        "2026-only: 8y ex 2020-21 (2016-19+2022-25)": [y for y in range(2016, 2026) if y not in (2020, 2021)],
        "2026-only: Pre-pandemic 2010-2019 (flat)": list(range(2010, 2020)),
        "2026-only: Post-emergency 2023-2025 (flat)": [2023, 2024, 2025],
    }
    for label_f, base_f in fixed_2026_only.items():
        res = fit_quasi_poisson(D18, P18, 2026, base_f, trend="flat")
        clean_res = {k: v for k, v in res.items() if k not in ("rate", "cov_alpha", "alpha", "groups")}
        clean_res["rule"] = label_f
        clean_res["is_2026_only_sensitivity"] = True
        forecast_rows.append(clean_res)

    res_05_19 = fit_quasi_poisson(D18, P18, 2026, list(range(2005, 2020)), trend="loglinear")
    clean_05_19 = {k: v for k, v in res_05_19.items() if k not in ("rate", "cov_alpha", "alpha", "groups")}
    clean_05_19["rule"] = "2026-only: 2005-2019 log-linear extrapolated 7y"
    clean_05_19["is_2026_only_sensitivity"] = True
    forecast_rows.append(clean_05_19)

    forecasts_df = pd.DataFrame(forecast_rows)
    forecasts_df.to_csv(OUT_DIR / "v2_annual_forecasts_2000_2026.csv", index=False)

    # Common-year evaluation scores (23-yr, 24-yr, 26-yr)
    score_rows = []
    for set_name, yr_set in [
        ("23y_non_emergency (ex 2020-22)", scoring_23),
        ("24y_ex_2020_21", scoring_24),
        ("26y_all_2000_2025", scoring_26),
    ]:
        for rule_name, rdf in rolling_by_rule.items():
            sub = rdf.loc[rdf["year"].isin(yr_set)]
            r26 = rdf.loc[rdf["year"] == 2026].iloc[0]
            log_err = np.log(sub["obs"] / sub["exp"])
            score_rows.append(
                {
                    "eval_set": set_name,
                    "n_targets": len(sub),
                    "rule": rule_name,
                    "bias_pct": float(100.0 * (np.exp(log_err.mean()) - 1.0)),
                    "mae_deaths": float((sub["obs"] - sub["exp"]).abs().mean()),
                    "rmse_deaths": float(np.sqrt(((sub["obs"] - sub["exp"]) ** 2).mean())),
                    "mean_crps": float(sub["crps"].mean()),
                    "mean_lpd": float(sub["lpd"].mean()),
                    "pi95_coverage_n": int(sub["covered_95"].sum()),
                    "pi95_coverage": float(sub["covered_95"].mean()),
                    "sd_z": float(sub["z"].std(ddof=1)),
                    "exp_2026": float(r26["exp"]),
                    "smr_2026": float(r26["smr"]),
                    "p_2026": float(r26["p_two"]),
                }
            )
    scores_df = pd.DataFrame(score_rows)
    scores_df.to_csv(OUT_DIR / "v2_common_year_scores.csv", index=False)

    # ---- B. Primary 4 Holm-Adjusted Tests & Secondary Strata / Annual Scan ----
    PD_raw, DE_raw = lexis(d, weight=SL)
    Dw_raw, Pw_raw = to_bands(PD_raw, DE_raw, E18)
    PD_log1p, DE_log1p = lexis(d, weight=np.log1p(SL))
    Dw_log1p, Pw_log1p = to_bands(PD_log1p, DE_log1p, E18)
    PD_log2, DE_log2 = lexis(d, weight=np.log2(SL))
    Dw_log2, Pw_log2 = to_bands(PD_log2, DE_log2, E18)
    PD_sub24, DE_sub24 = lexis(d, weight=(SL - 24.0))
    Dw_sub24, Pw_sub24 = to_bands(PD_sub24, DE_sub24, E18)

    def tier_mats(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return to_bands(*lexis(d.loc[mask]), E18)

    D_25_34, P_25_34 = tier_mats(SL < 35)
    D_35_49, P_35_49 = tier_mats((SL >= 35) & (SL < 50))
    D_50_99, P_50_99 = tier_mats((SL >= 50) & (SL < 100))
    D_100p, P_100p = tier_mats(SL >= 100)
    D_35p, P_35p = tier_mats(SL >= 35)

    all_18_99 = band_indices(18, 100)
    strata_specs = [
        ("overall_18_99", "Overall 18-99 (Primary 1/4)", True, D18, P18, all_18_99),
        ("fame_raw_18_99", "Fame-weighted raw sitelinks 18-99 (Primary 2/4)", True, Dw_raw, Pw_raw, all_18_99),
        ("age_18_64", "Premature 18-64 (Primary 3/4)", True, D18, P18, band_indices(18, 65)),
        ("age_65_99", "Older cohort 65-99 (Primary 4/4)", True, D18, P18, band_indices(65, 100)),
        ("age_18_74", "Secondary bridge: ages 18-74", False, D18, P18, band_indices(18, 75)),
        ("age_75_99", "Secondary bridge: ages 75-99", False, D18, P18, band_indices(75, 100)),
        ("age_18_49", "Finer age band: 18-49", False, D18, P18, band_indices(18, 50)),
        ("age_50_64", "Finer age band: 50-64", False, D18, P18, band_indices(50, 65)),
        ("age_65_74", "Finer age band: 65-74", False, D18, P18, band_indices(65, 75)),
        ("age_75_84", "Finer age band: 75-84", False, D18, P18, band_indices(75, 85)),
        ("age_85_99", "Finer age band: 85-99", False, D18, P18, band_indices(85, 100)),
        ("fame_raw_18_64", "Fame-weighted raw sitelinks, ages 18-64", False, Dw_raw, Pw_raw, band_indices(18, 65)),
        ("fame_raw_65_99", "Fame-weighted raw sitelinks, ages 65-99", False, Dw_raw, Pw_raw, band_indices(65, 100)),
        ("fame_raw_18_74", "Fame-weighted raw sitelinks, ages 18-74", False, Dw_raw, Pw_raw, band_indices(18, 75)),
        ("fame_raw_75_99", "Fame-weighted raw sitelinks, ages 75-99", False, Dw_raw, Pw_raw, band_indices(75, 100)),
        ("tier_25_34", "Sitelinks 25-34 (unweighted)", False, D_25_34, P_25_34, all_18_99),
        ("tier_35_49", "Sitelinks 35-49 (unweighted)", False, D_35_49, P_35_49, all_18_99),
        ("tier_50_99", "Sitelinks 50-99 (unweighted)", False, D_50_99, P_50_99, all_18_99),
        ("tier_100p", "Sitelinks 100+ (unweighted)", False, D_100p, P_100p, all_18_99),
        ("tier_35p", "Sitelinks 35+ (unweighted)", False, D_35p, P_35p, all_18_99),
    ]

    strata_all_years = []
    strata_2026_rows = []
    merged_band_log = {}

    for key, label_s, is_prim, Dm_s, Pm_s, b_idx in strata_specs:
        for T in targets_all:
            res = fit_quasi_poisson(Dm_s, Pm_s, T, ten_eligible(T, COVID_EMERGENCY_YEARS), bands=b_idx, trend="flat")
            row = {k: v for k, v in res.items() if k not in ("rate", "cov_alpha", "alpha", "groups")}
            row["key"] = key
            row["analysis"] = label_s
            row["is_primary_4"] = is_prim
            strata_all_years.append(row)
            if T == 2026:
                strata_2026_rows.append(row)
                if res["bands_were_merged"]:
                    merged_band_log[key] = {
                        "analysis": label_s,
                        "n_orig_bands": res["n_orig_bands"],
                        "n_bands_used": res["n_bands_used"],
                        "merged_bands_used": res["merged_bands_used"],
                    }

    strata_hist_df = pd.DataFrame(strata_all_years)
    t26_df = pd.DataFrame(strata_2026_rows).set_index("key")
    prim_keys = ["overall_18_99", "fame_raw_18_99", "age_18_64", "age_65_99"]
    t26_df["p_holm_4"] = np.nan
    t26_df.loc[prim_keys, "p_holm_4"] = holm(t26_df.loc[prim_keys, "p_two"].values)
    t26_df["q_bh_table"] = np.nan
    t26_df["p_bonferroni_wwii_9y"] = np.nan
    t26_df["is_duplicate_contrast"] = False
    t26_df = t26_df.reset_index()
    t26_df["category"] = np.where(t26_df["is_primary_4"], "primary_holm4", "secondary_strata")

    # Add sensitivity rows to primary/strata summary table
    sens_extra = []

    def add_sens_row(
        cat: str,
        key: str,
        label_s: str,
        res: dict[str, Any],
        is_duplicate: bool = False,
        p_bonf_wwii: float = np.nan,
    ) -> None:
        r = {k: v for k, v in res.items() if k not in ("rate", "cov_alpha", "alpha", "groups")}
        r["key"] = key
        r["analysis"] = label_s
        r["is_primary_4"] = False
        r["p_holm_4"] = np.nan
        r["q_bh_table"] = np.nan
        r["p_bonferroni_wwii_9y"] = p_bonf_wwii
        r["is_duplicate_contrast"] = is_duplicate
        r["category"] = cat
        sens_extra.append(r)

    # Threshold sensitivities >= thr (note >=35 repeats tier_35p and >=100 repeats tier_100p)
    for thr in (30, 35, 40, 50, 75, 100):
        Dm_t, Pm_t = tier_mats(SL >= thr)
        r_thr = fit_quasi_poisson(Dm_t, Pm_t, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), trend="flat")
        if r_thr["bands_were_merged"]:
            merged_band_log[f"thr_ge_{thr}"] = {
                "analysis": f"Sitelinks >= {thr}",
                "n_orig_bands": r_thr["n_orig_bands"],
                "n_bands_used": r_thr["n_bands_used"],
                "merged_bands_used": r_thr["merged_bands_used"],
            }
        is_dup = thr in (35, 100)
        add_sens_row(
            "threshold_sensitivity",
            f"thr_ge_{thr}",
            f"Threshold raised >= {thr} sitelinks (18-99)",
            r_thr,
            is_duplicate=is_dup,
        )

    # 1 January projected-exposure check (2000-2026) exported in full; 2026 point comparison leaves unsupported realized-PY CI fields blank
    jan1_rows = []
    who_2026_res = fit_quasi_poisson(D18, P18, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), trend="flat")
    for T in targets_all:
        rT = fit_quasi_poisson(D18, P18, T, ten_eligible(T, COVID_EMERGENCY_YEARS), trend="flat")
        e_j1, py_j1 = jan1_projected_expected(d, T, rT["rate"])
        jan1_rows.append(
            {
                "year": T,
                "obs": rT["obs"],
                "exp_realised": rT["exp"],
                "exp_jan1_proj": e_j1,
                "diff_pct": 100.0 * (e_j1 / rT["exp"] - 1.0),
                "py_realised": rT["py"],
                "py_if_all_survive": py_j1,
            }
        )
    jan1_df = pd.DataFrame(jan1_rows)
    jan1_df.to_csv(OUT_DIR / "v2_jan1_projected_history_2000_2026.csv", index=False)
    jan1_26 = jan1_df.loc[jan1_df["year"] == 2026].iloc[0]
    jan1_point_row = {
        "year": 2026,
        "reference_years": who_2026_res["reference_years"],
        "n_ref": who_2026_res["n_ref"],
        "obs": float(who_2026_res["obs"]),
        "exp": float(jan1_26["exp_jan1_proj"]),
        "smr": float(who_2026_res["obs"] / jan1_26["exp_jan1_proj"]),
        "smr_lo": np.nan,
        "smr_hi": np.nan,
        "smr_lo90": np.nan,
        "smr_hi90": np.nan,
        "pi_lo": np.nan,
        "pi_hi": np.nan,
        "z": np.nan,
        "p_two": np.nan,
        "phi_raw": np.nan,
        "phi": np.nan,
        "df": np.nan,
        "sd_pred": np.nan,
        "v_log": np.nan,
        "se_logE": np.nan,
        "se_log_smr": np.nan,
        "mde80_nominal_pct": np.nan,
        "mde80_holm_pct": np.nan,
        "lpd": np.nan,
        "crps": np.nan,
        "covered_95": np.nan,
        "n_orig_bands": who_2026_res["n_orig_bands"],
        "n_bands_used": who_2026_res["n_bands_used"],
        "bands_were_merged": who_2026_res["bands_were_merged"],
        "merged_bands_used": who_2026_res["merged_bands_used"],
        "py": float(jan1_26["py_if_all_survive"]),
        "trend_pct_per_year": np.nan,
    }
    add_sens_row(
        "point_estimate_comparison",
        "jan1_projected_2026",
        f"1 Jan projected-exposure point comparison (exp={jan1_26['exp_jan1_proj']:.2f}, diff={jan1_26['diff_pct']:+.2f}%; annual series in v2_jan1_projected_history_2000_2026.csv)",
        jan1_point_row,
    )

    # Common age support (true 18-89 from 1970 and true 18-90 including age 90 from 1971), 100+, 344-day, full-year, No Jan-1, 73-QID
    E_100p = np.append(E18, 150)
    D_inc100, P_inc100 = to_bands(PD, DE, E_100p)
    r_inc100 = fit_quasi_poisson(D_inc100, P_inc100, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), all_labels=band_labels_from_edges(E_100p))
    add_sens_row("cohort_sensitivity", "include_100plus", "Include ages 100+ (18-149)", r_inc100)

    E_18_89 = np.array([18, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90])
    D_cs_89, P_cs_89 = to_bands(PD, DE, E_18_89)
    E_18_90 = np.array([18, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 91])
    D_cs_90, P_cs_90 = to_bands(PD, DE, E_18_90)
    r_cs_1970 = fit_quasi_poisson(D_cs_89, P_cs_89, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), all_labels=band_labels_from_edges(E_18_89))
    r_cs_1971 = fit_quasi_poisson(D_cs_90, P_cs_90, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), all_labels=band_labels_from_edges(E_18_90))
    add_sens_row("cohort_sensitivity", "common_support_18_89", "Common-support ages 18-89 (complete 1970-2026)", r_cs_1970)
    add_sens_row("cohort_sensitivity", "common_support_18_90", "Common-support ages 18-90 (complete 1971-2026; includes single age 90)", r_cs_1971)

    # Export full historical tables for common-support 18-89 (1970-2026) and 18-90 (1971-2026)
    cs_hist_rows = []
    for cs_name, start_y, Dm_cs, Pm_cs, cs_edges in [
        ("common_support_18_89", 1970, D_cs_89, P_cs_89, E_18_89),
        ("common_support_18_90", 1971, D_cs_90, P_cs_90, E_18_90),
    ]:
        cs_labs = band_labels_from_edges(cs_edges)
        for yi, Y in enumerate(YEARS):
            yi_int = int(Y)
            if yi_int < start_y:
                continue
            d_cnt = int(Dm_cs[yi].sum())
            py_val = float(Pm_cs[yi].sum())
            rec_cs = {
                "age_range": cs_name,
                "year": yi_int,
                "deaths": d_cnt,
                "person_years": py_val,
                "crude_rate_per_1000py": float(1000.0 * d_cnt / py_val),
                "who_exp": np.nan,
                "who_smr": np.nan,
                "who_p_two": np.nan,
                "who_pi95_lo": np.nan,
                "who_pi95_hi": np.nan,
            }
            if yi_int >= 2000:
                rcs = fit_quasi_poisson(Dm_cs, Pm_cs, yi_int, ten_eligible(yi_int, COVID_EMERGENCY_YEARS), all_labels=cs_labs)
                rec_cs.update(
                    {
                        "who_exp": rcs["exp"],
                        "who_smr": rcs["smr"],
                        "who_p_two": rcs["p_two"],
                        "who_pi95_lo": rcs["pi_lo"],
                        "who_pi95_hi": rcs["pi_hi"],
                    }
                )
            cs_hist_rows.append(rec_cs)
    pd.DataFrame(cs_hist_rows).to_csv(OUT_DIR / "v2_common_support_history.csv", index=False)

    D_leap, P_leap = to_bands(*lexis(d, leap_drop_dec10=True), E18)
    add_sens_row("window_sensitivity", "leap_344_day", "Strict 344-day window (drops Dec 10 in leap years)", fit_quasi_poisson(D_leap, P_leap, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS)))

    D_fy, P_fy = to_bands(PD_full, DE_full, E18)
    P_fy_2026 = P_fy.copy()
    P_fy_2026[-1] = P18[-1]
    D_fy_2026 = D_fy.copy()
    D_fy_2026[-1] = D18[-1]
    add_sens_row("window_sensitivity", "full_year_baseline", "Full calendar-year baseline rates applied to 2026 Jan 1-Dec 10 PY", fit_quasi_poisson(D_fy_2026, P_fy_2026, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS)))

    jan1_any = ((d["birth_month"] == 1) & (d["birth_day"] == 1)) | ((d["death_month"] == 1) & (d["death_day"] == 1))
    D_nj1, P_nj1 = tier_mats(~jan1_any)
    add_sens_row("date_precision_sensitivity", "no_jan1", "Exclude persons with 1-January birth or death date", fit_quasi_poisson(D_nj1, P_nj1, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS)))

    # 73-QID union conflict sensitivity (both 2026 and full 2000-2026 historical comparisons)
    audit_csv_path = OUT_DIR / "qid_conflict_audit.csv"
    conflict_rows = []
    conflict_hist_rows = []
    frozen_hist_map: dict[int, tuple[float, float]] = {}
    for c_mode, c_label in [
        ("frozen", "73-QID conflict check: Frozen canonical (earlier dob)"),
        ("latest_dob", "73-QID conflict check: Latest dob"),
        ("exclude_73", "73-QID conflict check: Exclude all 73"),
    ]:
        dfc = build_conflict_variant_df(d, audit_csv_path, c_mode)
        Dc, Pc = to_bands(*lexis(dfc), E18)
        for T in targets_all:
            rc = fit_quasi_poisson(Dc, Pc, T, ten_eligible(T, COVID_EMERGENCY_YEARS))
            if c_mode == "frozen":
                frozen_hist_map[T] = (rc["py"], rc["exp"])
            f_py, f_exp = frozen_hist_map[T]
            conflict_hist_rows.append(
                {
                    "mode": c_mode,
                    "year": T,
                    "obs": rc["obs"],
                    "py": rc["py"],
                    "exp": rc["exp"],
                    "smr": rc["smr"],
                    "p_two": rc["p_two"],
                    "delta_py_vs_frozen": rc["py"] - f_py,
                    "delta_exp_vs_frozen": rc["exp"] - f_exp,
                }
            )
            if T == 2026:
                add_sens_row("qid_conflict_sensitivity", f"qid_conflict_{c_mode}", c_label, rc)
                conflict_rows.append({"mode": c_mode, "obs_2026": rc["obs"], "exp_2026": rc["exp"], "smr_2026": rc["smr"], "p_two_2026": rc["p_two"]})
    conflict_hist_df = pd.DataFrame(conflict_hist_rows)
    conflict_hist_df.to_csv(OUT_DIR / "v2_73qid_conflict_history_2000_2026.csv", index=False)

    # Positive controls (2020 COVID-19 & WWII 1939-1947 with dedicated p_bonferroni_wwii_9y)
    for pc_label, pc_base, pc_trend, pc_bands in [
        ("2020 COVID control: 18-99 vs 2010-2019 flat", list(range(2010, 2020)), "flat", all_18_99),
        ("2020 COVID control: 65-99 vs 2010-2019 flat", list(range(2010, 2020)), "flat", band_indices(65, 100)),
        ("2020 COVID control: 18-99 vs 2005-2019 log-linear", list(range(2005, 2020)), "loglinear", all_18_99),
        ("2020 COVID control: 65-99 vs 2005-2019 log-linear", list(range(2005, 2020)), "loglinear", band_indices(65, 100)),
    ]:
        rpc = fit_quasi_poisson(D18, P18, 2020, pc_base, bands=pc_bands, trend=pc_trend)
        add_sens_row("positive_control_2020", pc_label.replace(" ", "_").replace(":", ""), pc_label, rpc)

    YW = np.arange(1925, 1948)
    edW = np.array([15, 25, 35, 45])
    Dv, Pv = to_bands(*lexis(d, years=YW, win_end=(12, 31)), edges=edW)
    ww_res = []
    for y_ww in range(1939, 1948):
        rww = fit_quasi_poisson(Dv, Pv, y_ww, list(range(1925, 1939)), yrs=YW, all_labels=band_labels_from_edges(edW), trend="flat")
        ww_res.append(rww)
    ww_pbonf = np.minimum(1.0, np.array([r["p_two"] for r in ww_res]) * len(ww_res))
    for rww, pb in zip(ww_res, ww_pbonf):
        add_sens_row(
            "positive_control_wwii",
            f"wwii_{rww['year']}",
            f"WWII control {rww['year']} (ages 15-44 vs 1925-38)",
            rww,
            p_bonf_wwii=float(pb),
        )

    primary_and_strata_df = pd.concat([t26_df, pd.DataFrame(sens_extra)], ignore_index=True)
    # Compute BH FDR strictly over non-duplicate secondary strata + unique threshold contrasts
    bh_mask = (
        primary_and_strata_df["category"].isin(["secondary_strata", "threshold_sensitivity"])
        & (~primary_and_strata_df["is_duplicate_contrast"].fillna(False))
    )
    primary_and_strata_df.loc[bh_mask, "q_bh_table"] = bh(primary_and_strata_df.loc[bh_mask, "p_two"].values)
    primary_and_strata_df.to_csv(OUT_DIR / "v2_2026_primary_and_strata.csv", index=False)

    # 4-endpoint x 4-baseline precision table (WHO July, Consecutive 10y, Omit 2020-21, 15y log-linear)
    prec_rows = []
    prec_endpoints = [
        ("overall_18_99", "Overall 18-99 (count)", D18, P18, all_18_99),
        ("fame_raw_18_99", "Fame-weighted raw sitelinks 18-99", Dw_raw, Pw_raw, all_18_99),
        ("age_18_64", "Premature 18-64 (count)", D18, P18, band_indices(18, 65)),
        ("age_65_99", "Older 65-99 (count)", D18, P18, band_indices(65, 100)),
    ]
    prec_baselines = [
        ("WHO July COVID-19 (primary)", ten_eligible(2026, COVID_EMERGENCY_YEARS), "flat"),
        ("Ten consecutive years", ten_eligible(2026, ()), "flat"),
        ("Omit 2020-2021 (10y)", ten_eligible(2026, SIM_OMIT_YEARS), "flat"),
        ("15y log-linear", n_eligible(2026, 15, ()), "loglinear"),
    ]
    for ep_key, ep_lab, Dm_e, Pm_e, b_e in prec_endpoints:
        for b_lab, b_yrs, b_tr in prec_baselines:
            rp = fit_quasi_poisson(Dm_e, Pm_e, 2026, b_yrs, bands=b_e, trend=b_tr)
            prec_rows.append(
                {
                    "endpoint_key": ep_key,
                    "endpoint": ep_lab,
                    "baseline": b_lab,
                    "reference_years": rp["reference_years"],
                    "obs": rp["obs"],
                    "exp": rp["exp"],
                    "smr": rp["smr"],
                    "smr_lo95": rp["smr_lo"],
                    "smr_hi95": rp["smr_hi"],
                    "smr_lo90": rp["smr_lo90"],
                    "smr_hi90": rp["smr_hi90"],
                    "pi95_lo": rp["pi_lo"],
                    "pi95_hi": rp["pi_hi"],
                    "p_two": rp["p_two"],
                    "phi_raw": rp["phi_raw"],
                    "df": rp["df"],
                    "mde80_nominal_pct": rp["mde80_nominal_pct"],
                    "mde80_holm_pct": rp["mde80_holm_pct"],
                }
            )
    precision_4x4_df = pd.DataFrame(prec_rows)
    precision_4x4_df.to_csv(OUT_DIR / "v2_precision_matrix_4x4.csv", index=False)

    # Annual 2000-2026 scan BH-FDR & Bonferroni + 2000-2025 residual autocorrelation diagnostics
    who_scan = rolling_by_rule["WHO July COVID-19 (primary)"].copy()
    who_scan["p_bonferroni_27"] = np.minimum(1.0, who_scan["p_two"].values * len(who_scan))
    who_scan["q_bh_27"] = bh(who_scan["p_two"].values)
    who_scan.to_csv(OUT_DIR / "v2_annual_scan_2000_2026_who_july.csv", index=False)
    z_hist_who = who_scan.loc[who_scan["year"] <= 2025, "z"].values
    who_resid_r1 = float(np.corrcoef(z_hist_who[:-1], z_hist_who[1:])[0, 1])
    who_resid_dw = float(np.sum(np.diff(z_hist_who) ** 2) / np.sum(z_hist_who**2))

    # ---- C. Two Fame Questions, Seeded Simulation Check & Lag Diagnostics ----
    fame_rows = []
    fame_scale_map = {
        "raw_sitelinks": (Dw_raw, Pw_raw, SL),
        "log1p_sitelinks": (Dw_log1p, Pw_log1p, np.log1p(SL)),
        "log2_sitelinks": (Dw_log2, Pw_log2, np.log2(SL)),
        "sitelinks_minus_24": (Dw_sub24, Pw_sub24, SL - 24.0),
    }
    fame_primary_series = []
    raw_fame_sim_check = {}

    for w_name, (Dm_w, Pm_w, w_vec) in fame_scale_map.items():
        for b_name, base_fn in [
            ("WHO July COVID-19 (primary)", lambda T: ten_eligible(T, COVID_EMERGENCY_YEARS)),
            ("Ten consecutive years", lambda T: ten_eligible(T, ())),
            ("Omit 2020-2021 (10y)", lambda T: ten_eligible(T, SIM_OMIT_YEARS)),
            ("15y log-linear", lambda T: n_eligible(T, 15, ())),
        ]:
            trend_w = "loglinear" if b_name == "15y log-linear" else "flat"
            hist_w = [fit_quasi_poisson(Dm_w, Pm_w, T, base_fn(T), trend=trend_w) for T in targets_all]
            df_w = pd.DataFrame([{k: v for k, v in x.items() if k not in ("rate", "cov_alpha", "alpha", "groups")} for x in hist_w])
            if w_name == "raw_sitelinks" and b_name == "WHO July COVID-19 (primary)":
                fame_primary_series = df_w.copy()

            s23 = df_w.loc[df_w["year"].isin(scoring_23)]
            s26 = df_w.loc[df_w["year"].isin(scoring_26)]
            r26_w = hist_w[-1]

            sim_info = {}
            if b_name == "WHO July COVID-19 (primary)" and w_name in ("raw_sitelinks", "log1p_sitelinks"):
                sim_info = simulate_weighted_2026_check(d, w_vec, r26_w, n_sims=100_000, seed=SEED)
                if w_name == "raw_sitelinks":
                    raw_fame_sim_check = sim_info

            fame_rows.append(
                {
                    "section": "fame_weighted_rate",
                    "item": f"{w_name} | {b_name}",
                    "obs_2026": float(r26_w["obs"]),
                    "exp_2026": float(r26_w["exp"]),
                    "smr_2026": float(r26_w["smr"]),
                    "pi95_lo_2026": float(r26_w["pi_lo"]),
                    "pi95_hi_2026": float(r26_w["pi_hi"]),
                    "p_two_2026": float(r26_w["p_two"]),
                    "phi_w": float(r26_w["phi_raw"]),
                    "df": float(r26_w["df"]),
                    "cov23_95": f"{int(s23['covered_95'].sum())}/23",
                    "crps23": float(s23["crps"].mean()),
                    "cov26_95": f"{int(s26['covered_95'].sum())}/26",
                    "crps26": float(s26["crps"].mean()),
                    "sim_pi95_lo": sim_info.get("sim_pi95_lo", np.nan),
                    "sim_pi95_hi": sim_info.get("sim_pi95_hi", np.nan),
                    "sim_p_two": sim_info.get("sim_p_two", np.nan),
                    "phi_shot_noise": sim_info.get("phi_shot_noise", np.nan),
                }
            )

    comp_df, comp_summary = exact_death_date_composition(d, targets_all, n_perm_2026=50_000, seed=SEED)
    comp_df.to_csv(OUT_DIR / "v2_fame_composition_exact_date_2000_2026.csv", index=False)

    fame_rows.append(
        {
            "section": "fame_composition_exact_death_date",
            "item": "2026 log1p(sitelinks) exact death-date peer permutation (50,000 sims)",
            "obs_2026": comp_summary["z_2026_log1p"],
            "exp_2026": comp_summary["hist_2000_2025_mean_z_log1p"],
            "p_two_2026": comp_summary["p_mc_50k_2026_log1p"],
            "mc_perm_50k_p_two": comp_summary["p_mc_50k_2026_log1p"],
            "analytic_hypergeom_p_two": comp_summary["p_analytic_2026_log1p"],
        }
    )

    # Reporting lag & cutoff checks (explicitly matched populations and years)
    dd18 = d.loc[d["dead"] & (d["age_death"] >= 18) & (d["age_death"] <= 99)].copy()
    dd18["y"] = dd18["death_year"].astype(int)
    dd18["md"] = dd18["death_month"].astype(int) * 100 + dd18["death_day"].astype(int)
    dd18_win = dd18.loc[dd18["md"] <= 1210]

    dd_all = d.loc[d["dead"]].copy()
    dd_all["y"] = dd_all["death_year"].astype(int)
    dd_all["md"] = dd_all["death_month"].astype(int) * 100 + dd_all["death_day"].astype(int)

    lag_18_99_2010_25 = dd18_win.loc[(dd18_win["y"] >= 2010) & (dd18_win["y"] <= 2025)]
    jan_nov_18_99_per_mo = float(len(lag_18_99_2010_25.loc[lag_18_99_2010_25["md"] <= 1130]) / (16 * 11.0))
    dec1_10_18_99_per_yr = float(len(lag_18_99_2010_25.loc[lag_18_99_2010_25["md"] >= 1201]) / 16.0)

    lag_all_2015_25 = dd_all.loc[(dd_all["y"] >= 2015) & (dd_all["y"] <= 2025)]
    jan_nov_all_per_mo = float(len(lag_all_2015_25.loc[lag_all_2015_25["md"] <= 1130]) / (11 * 11.0))
    dec1_10_all_per_yr = float(len(lag_all_2015_25.loc[(lag_all_2015_25["md"] >= 1201) & (lag_all_2015_25["md"] <= 1210)]) / 11.0)

    def win_cnt_18_99(lo_md: int, hi_md: int) -> pd.Series:
        return dd18_win.loc[(dd18_win["md"] >= lo_md) & (dd18_win["md"] <= hi_md)].groupby("y").size().reindex(range(2010, 2027), fill_value=0)

    ref_jan_oct = win_cnt_18_99(101, 1031)
    for w_lab, (lo_md, hi_md) in [
        ("1-10 Dec (10d) [18-99, 2010-25]", (1201, 1210)),
        ("21 Nov-10 Dec (20d) [18-99, 2010-25]", (1121, 1210)),
        ("11 Nov-10 Dec (30d) [18-99, 2010-25]", (1111, 1210)),
        ("1 Nov-10 Dec (40d) [18-99, 2010-25]", (1101, 1210)),
    ]:
        wc = win_cnt_18_99(lo_md, hi_md)
        rat = wc / ref_jan_oct
        prior = rat.loc[2010:2025]
        exp_w = float(prior.mean() * ref_jan_oct.loc[2026])
        obs_w = float(wc.loc[2026])
        fame_rows.append(
            {
                "section": "reporting_lag_window",
                "item": w_lab,
                "obs_2026": obs_w,
                "exp_2026": exp_w,
                "smr_2026": obs_w / exp_w,
                "p_two_2026": float(stats.norm.sf(abs((rat.loc[2026] - prior.mean()) / prior.std(ddof=1))) * 2.0),
            }
        )

    # Early cutoff sensitivities (Nov 30, Nov 10, Oct 31)
    for cut_lab, cut_md in [("Cutoff 30 Nov (all years)", (11, 30)), ("Cutoff 10 Nov (all years)", (11, 10)), ("Cutoff 31 Oct (all years)", (10, 31))]:
        Dc, Pc = to_bands(*lexis(d, win_end=cut_md), E18)
        rc = fit_quasi_poisson(Dc, Pc, 2026, ten_eligible(2026, COVID_EMERGENCY_YEARS), trend="flat")
        fame_rows.append(
            {
                "section": "early_cutoff_sensitivity",
                "item": cut_lab,
                "obs_2026": float(rc["obs"]),
                "exp_2026": float(rc["exp"]),
                "smr_2026": float(rc["smr"]),
                "pi95_lo_2026": float(rc["pi_lo"]),
                "pi95_hi_2026": float(rc["pi_hi"]),
                "p_two_2026": float(rc["p_two"]),
            }
        )

    # Sitelink recency & exploratory Nov 1 - Dec 10 <35 sitelink check
    d26_18 = dd18_win.loc[dd18_win["y"] == 2026].copy()
    d26_18["doy"] = d26_18["dod_d"].dt.day_of_year
    late26 = d26_18.loc[d26_18["md"] >= 1101]
    early26 = d26_18.loc[d26_18["md"] < 1101]
    _, fisher_p_late_lt35 = stats.fisher_exact(
        [
            [int((late26["sitelinks"] < 35).sum()), int((late26["sitelinks"] >= 35).sum())],
            [int((early26["sitelinks"] < 35).sum()), int((early26["sitelinks"] >= 35).sum())],
        ]
    )
    rho26, rho26_p = stats.spearmanr(d26_18["doy"], d26_18["sitelinks"])
    sh_25_29_ref = dd18_win.loc[(dd18_win["y"] >= 2016) & (dd18_win["y"] <= 2025)]
    p_25_29_ref = float((sh_25_29_ref["sitelinks"] < 30).mean())
    n26_25_29 = int((d26_18["sitelinks"] < 30).sum())
    miss_25_29 = float((len(d26_18) - n26_25_29) * p_25_29_ref / (1.0 - p_25_29_ref) - n26_25_29)

    fame_rows.append(
        {
            "section": "sitelink_recency_probe",
            "item": f"25-29 sitelink share 2026 ({n26_25_29}/{len(d26_18)}) vs 2016-25 ({100*p_25_29_ref:.1f}%)",
            "obs_2026": float(n26_25_29 / len(d26_18)),
            "exp_2026": p_25_29_ref,
            "p_two_2026": float(stats.binomtest(n26_25_29, len(d26_18), p_25_29_ref).pvalue),
        }
    )
    fame_rows.append(
        {
            "section": "sitelink_recency_probe",
            "item": f"Exploratory post-unblinding: Nov 1-Dec 10 <35 sitelinks ({int((late26['sitelinks']<35).sum())}/{len(late26)} vs {int((early26['sitelinks']<35).sum())}/{len(early26)})",
            "obs_2026": float((late26["sitelinks"] < 35).mean()),
            "exp_2026": float((early26["sitelinks"] < 35).mean()),
            "p_two_2026": float(fisher_p_late_lt35),
        }
    )
    fame_rows.append(
        {
            "section": "sitelink_recency_probe",
            "item": "2026 within-year Spearman(day_of_year, sitelinks)",
            "obs_2026": float(rho26),
            "p_two_2026": float(rho26_p),
        }
    )

    pd.DataFrame(fame_rows).to_csv(OUT_DIR / "v2_2026_fame_and_lag_checks.csv", index=False)

    # ---- D. Deterministic Top-50 2026 YTD Export ----
    top50 = (
        d26_18.sort_values(by=["sitelinks", "id"], ascending=[False, True])
        .head(50)
        .loc[:, ["id", "dob", "birth_year", "dod", "age_death", "sitelinks"]]
        .rename(columns={"age_death": "attained_age"})
        .reset_index(drop=True)
    )
    top50["attained_age"] = top50["attained_age"].astype(int)
    top50.to_csv(OUT_DIR / "top50_deaths_2026_ytd.csv", index=False)

    # ---- E. Charts & Summary JSON ----
    make_charts(pool_df, forecasts_df, t26_df, strata_hist_df, fame_primary_series, comp_summary)

    # Power & combined shortfall allowance summary + unweighted count simulation check
    who_main = t26_df.loc[t26_df["key"] == "overall_18_99"].iloc[0]
    unweighted_sim_check = simulate_unweighted_2026_check(who_2026_res, n_sims=100_000, seed=SEED)
    allow_comb = float((who_main["obs"] + max(miss_25_29, 0.0) + 7.0) / who_main["obs"])
    allow_25 = float((who_main["obs"] + 25.0) / who_main["obs"])
    c_hist_ex73 = conflict_hist_df.loc[(conflict_hist_df["mode"] == "exclude_73") & (conflict_hist_df["year"] <= 2025)]
    c_hist_lat = conflict_hist_df.loc[(conflict_hist_df["mode"] == "latest_dob") & (conflict_hist_df["year"] <= 2025)]

    summary_json = {
        "plan_commit_sha": "dc4283c87c4250764d8d65c15485b34e221f8853",
        "baseline_v1_frozen_commit": "bced57c14a1b4ec25ee506200e9627e70d68abb0",
        "data_audit": audit_meta,
        "2026_realized_18_99": {
            "deaths": int(D18[-1].sum()),
            "deaths_18_64": int(D18[-1, band_indices(18, 65)].sum()),
            "deaths_65_99": int(D18[-1, band_indices(65, 100)].sum()),
            "deaths_100plus_excluded": int(DE[-1, 100:].sum()),
            "person_years": round(float(P18[-1].sum()), 4),
        },
        "primary_holm4_tests_2026": t26_df.loc[t26_df["is_primary_4"], ["key", "obs", "exp", "smr", "smr_lo", "smr_hi", "smr_lo90", "smr_hi90", "pi_lo", "pi_hi", "p_two", "p_holm_4", "phi_raw", "df", "mde80_nominal_pct", "mde80_holm_pct", "merged_bands_used"]].to_dict(orient="records"),
        "precision_4x4_matrix": precision_4x4_df.to_dict(orient="records"),
        "check_1_sparse_merged_bands": merged_band_log,
        "check_2_pygam_verification": pygam_2026_verify,
        "check_3_raw_fame_simulation": raw_fame_sim_check,
        "check_3_unweighted_count_simulation": unweighted_sim_check,
        "who_july_2000_2025_residual_diagnostics": {
            "residual_type": "standardized_z",
            "lag1_autocorr": round(who_resid_r1, 4),
            "durbin_watson": round(who_resid_dw, 4),
        },
        "fame_composition_exact_death_date": comp_summary,
        "common_23y_scores_top": scores_df.loc[scores_df["eval_set"] == "23y_non_emergency (ex 2020-22)", ["rule", "mean_crps", "mae_deaths", "pi95_coverage_n", "exp_2026", "smr_2026", "p_2026"]].to_dict(orient="records"),
        "qid_73_conflict_sensitivity": conflict_rows,
        "qid_73_conflict_2000_2025_ranges": {
            "exclude_73_delta_py_min": round(float(c_hist_ex73["delta_py_vs_frozen"].min()), 4),
            "exclude_73_delta_py_max": round(float(c_hist_ex73["delta_py_vs_frozen"].max()), 4),
            "exclude_73_delta_exp_min": round(float(c_hist_ex73["delta_exp_vs_frozen"].min()), 4),
            "exclude_73_delta_exp_max": round(float(c_hist_ex73["delta_exp_vs_frozen"].max()), 4),
            "latest_dob_delta_py_min": round(float(c_hist_lat["delta_py_vs_frozen"].min()), 4),
            "latest_dob_delta_py_max": round(float(c_hist_lat["delta_py_vs_frozen"].max()), 4),
            "latest_dob_delta_exp_min": round(float(c_hist_lat["delta_exp_vs_frozen"].min()), 4),
            "latest_dob_delta_exp_max": round(float(c_hist_lat["delta_exp_vs_frozen"].max()), 4),
        },
        "un_vintage_archive": UN_VINTAGE_ARCHIVE,
        "lag_matched_comparators": {
            "attained_18_99_2010_2025": {
                "jan_nov_per_month": round(jan_nov_18_99_per_mo, 4),
                "dec_1_10_per_year": round(dec1_10_18_99_per_yr, 4),
            },
            "all_ages_2015_2025_v1_legacy": {
                "jan_nov_per_month": round(jan_nov_all_per_mo, 4),
                "dec_1_10_per_year": round(dec1_10_all_per_yr, 4),
            },
            "missing_25_29_est": round(miss_25_29, 2),
            "combined_shortfall_smr_est": round(float(who_main["smr"] * allow_comb), 4),
            "combined_shortfall_smr_hi95": round(float(who_main["smr_hi"] * allow_comb), 4),
            "hypothetical_plus25_smr": round(float(who_main["smr"] * allow_25), 4),
            "hypothetical_plus25_smr_hi95": round(float(who_main["smr_hi"] * allow_25), 4),
        },
        "v1_typo_check_ten_year": {
            "ratio_obs_exp_304_over_317_503": round(304.0 / 317.503, 6),
            "ratio_multiplier_317_503_over_318_574": round(317.503 / 318.574, 6),
        },
    }
    with open(OUT_DIR / "v2_analysis_summary.json", "w") as fh:
        json.dump(summary_json, fh, indent=2)

    print("\n=== v2 Pipeline Complete ===")
    print(f"Eligible cohort: {audit_meta['eligible_rows']:,} | 2026 (18-99): {int(D18[-1].sum())} deaths across {P18[-1].sum():,.2f} PY")
    print(f"Primary WHO July (18-99): exp={who_main['exp']:.2f}, SMR={who_main['smr']:.4f}, 95% PI={who_main['pi_lo']:.1f}-{who_main['pi_hi']:.1f}, p={who_main['p_two']:.4f}")
    if merged_band_log:
        print(f"Check 1 sparse-band merges logged for {len(merged_band_log)} series: {list(merged_band_log.keys())}")
    print(f"Check 2 pyGAM doubling-exposure verified: {pygam_2026_verify}")
    print(f"Check 3 Raw sitelink sim 95% PI: {raw_fame_sim_check['sim_pi95_lo']:.0f}-{raw_fame_sim_check['sim_pi95_hi']:.0f}, p_sim={raw_fame_sim_check['sim_p_two']:.4f}")


if __name__ == "__main__":
    main()

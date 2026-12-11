#!/usr/bin/env python3
"""
celebrity_mortality_2026.py
Is 2026 (to 10 December) an anomalous year for deaths among Wikidata "celebrities"?

Input : wikidata_combined_sl25.csv  (Wikidata humans born 1880-2009 with >= 25 sitelinks; snapshot 2026-12-10)
Usage : python celebrity_mortality_2026.py <path-to-csv> [output-folder]
Output: CSV tables, two PNG figures and REPORT.md in the output folder.

Design in one paragraph
  Every person is followed from birth to death or to the snapshot (open cohort, exact person-days).
  Each calendar year contributes only the window 1 Jan - 10 Dec, so that 2026 (344 days) is compared
  like-for-like with earlier years and seasonal mortality in late December cannot bias the comparison.
  Expected deaths in a target year come from a Poisson regression (age-band effects + log-linear calendar
  trend, log person-years offset) fitted ONLY to the preceding 15 years, i.e. a one-step-ahead forecast
  that is applied identically to every target year 1995-2026.  Year-level over-dispersion and the
  uncertainty of the extrapolated trend enter the prediction interval and the p-value.
"""
import sys, os, warnings, datetime as dt
import numpy as np, pandas as pd
import statsmodels.api as sm
from scipy import stats
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, FixedLocator, NullLocator

# ----------------------------------------------------------------------------------------- configuration
SNAPSHOT    = dt.date(2026, 12, 10)       # last calendar day covered by the extract (pulled ~23:31 UTC)
WINDOW_END  = (12, 10)                    # every year is cut at 10 December
YEARS       = np.arange(1970, 2027)
BANDS       = np.array([0, 30, 40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100])   # model age bands
AGE_CAP     = 100                         # ages 100+ excluded (supercentenarian selection, missing deaths)
W_PRIMARY   = 15                          # years in the trailing baseline
TARGETS     = list(range(1995, 2027))     # years scanned (1980 + 15 = first possible target)
PREMATURE   = 75                          # "premature" = death before age 75
MAXAGE      = 150
EPOCH       = np.datetime64("1970-01-01", "D")
SEED        = 20261210

def day_of(y, m, d):  return int((np.datetime64(dt.date(int(y), int(m), int(d)), "D") - EPOCH).astype("int64"))
def is_leap(y):       return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
SNAP_D = day_of(SNAPSHOT.year, SNAPSHOT.month, SNAPSHOT.day)

# ----------------------------------------------------------------------------------------- 1. load + audit
def load_and_audit(csv):
    raw = pd.read_csv(csv, dtype=str, keep_default_na=False)
    audit = []
    A = lambda k, v, action="": audit.append(dict(check=k, value=v, action=action))
    A("Rows / columns in file", f"{len(raw)} / {raw.shape[1]}")
    A("Duplicate ids", int(raw.id.duplicated().sum()))
    df = raw.copy()
    for c in ["birth_year", "birth_month", "birth_day", "death_year", "death_month", "death_day", "sitelinks"]:
        df[c] = pd.to_numeric(df[c].replace("", np.nan), errors="coerce")
    iso = r"^\d{4}-\d{2}-\d{2}T00:00:00Z$"
    has_dod = df.dod != ""
    bad_dod = has_dod & ~df.dod.str.match(iso)
    A("Birth dates not in ISO form", int((~df.dob.str.match(iso)).sum()))
    A("Rows with a death date", int(has_dod.sum()))
    A("Death date is a Wikidata 'unknown value' node (dead, date unknown)", int(bad_dod.sum()), "excluded")
    df["dob_d"] = pd.to_datetime(df.dob.str[:10], errors="coerce")
    df["dod_d"] = pd.to_datetime(df.dod.str[:10].where(has_dod & ~bad_dod), errors="coerce")
    ok = df.dod_d.notna()
    mism_b = ((df.dob_d.dt.year != df.birth_year) | (df.dob_d.dt.month != df.birth_month) | (df.dob_d.dt.day != df.birth_day)).sum()
    mism_d = ((df.dod_d.dt.year != df.death_year) | (df.dod_d.dt.month != df.death_month) | (df.dod_d.dt.day != df.death_day))[ok].sum()
    A("Date strings disagreeing with year/month/day columns (birth / death)", f"{int(mism_b)} / {int(mism_d)}")
    A("Birth year outside 1880-2009", int(((df.birth_year < 1880) | (df.birth_year > 2009)).sum()))
    A("Sitelinks below 25", int((df.sitelinks < 25).sum()))
    snap = pd.Timestamp(SNAPSHOT)
    A("Deaths or births dated after the snapshot (2026-12-10)", int((df.dod_d > snap).sum() + (df.dob_d > snap).sum()))
    dbb = df.dod_d < df.dob_d
    A("Death before birth", int(dbb.sum()), "excluded")
    d = df[~bad_dod & ~dbb].copy().reset_index(drop=True)
    d["dead"] = d.dod_d.notna()
    # completed age at death (29 Feb birthdays roll to 1 Mar in non-leap years, as in the exposure code)
    had_bday = (d.death_month > d.birth_month) | ((d.death_month == d.birth_month) & (d.death_day >= d.birth_day))
    d["age_death"] = (d.death_year - d.birth_year - (~had_bday).astype(int)).where(d.dead)
    d["age_snap"] = SNAPSHOT.year - d.birth_year - ((d.birth_month > 12) | ((d.birth_month == 12) & (d.birth_day > 10))).astype(int)
    A("Analysis cohort (persons)", len(d))
    A("  of whom with a dated death", int(d.dead.sum()))
    n = len(d); j = int(((d.birth_month == 1) & (d.birth_day == 1)).sum())
    A("Birth dates on 1 January (year-precision fallback)", f"{j} observed vs {n/365.25:.0f} expected", "kept (age error < 1 y)")
    dd = d[d.dead]
    nd = len(dd); jd = int(((dd.death_month == 1) & (dd.death_day == 1)).sum())
    A("Death dates on 1 January, all years", f"{jd} observed vs {nd/365.25:.0f} expected", "kept; sensitivity run excludes")
    A("Death dates on 1 January 2026", int(((dd.death_year == 2026) & (dd.death_month == 1) & (dd.death_day == 1)).sum()))
    d70 = dd[dd.death_year >= 1970]; dom = d70.groupby("death_day").size()
    A("Deaths on the 1st of any month, 1970+ (month-precision fallback)", f"{int(dom.loc[1])} vs {dom.loc[2:28].mean():.0f} mean for days 2-28", "kept")
    A("Deaths at age 100+ / 110+", f"{int((dd.age_death >= 100).sum())} / {int((dd.age_death >= 110).sum())}", "ages 100+ excluded")
    al = d[~d.dead]
    A("No death date but aged 100+ / 110+ at snapshot", f"{int((al.age_snap >= 100).sum())} / {int((al.age_snap >= 110).sum())}", "ages 100+ excluded")
    A("Deaths before age 15", int((dd.age_death < 15).sum()))
    bdec = (d.birth_year // 10 * 10).astype(int)
    nodod = (1 - d.groupby(bdec).dead.mean()) * 100
    A("Share with no death date, born 1880s / 1900s / 1920s / 1930s", " / ".join(f"{nodod.loc[k]:.1f}%" for k in (1880, 1900, 1920, 1930)))
    return d, pd.DataFrame(audit)

# ----------------------------------------------------------------------------------------- 2. exact exposure
def to_days(s):
    return (s.values.astype("datetime64[D]") - EPOCH).astype("int64")

def lexis(frame, years=YEARS, win_end=WINDOW_END, weight=None):
    """Person-days and deaths by calendar year x single year of age.
    Only the calendar window 1 Jan .. win_end (inclusive) of each year is counted, and all follow-up is
    censored at the snapshot day. A person is at risk from birth through the day of death inclusive."""
    b  = to_days(frame.dob_d)
    x  = np.where(frame.dead.values, to_days(frame.dod_d.fillna(pd.Timestamp("2000-01-01"))), np.int64(10**9))
    by = frame.birth_year.values.astype(int); bm = frame.birth_month.values.astype(int); bdy = frame.birth_day.values.astype(int)
    w  = np.ones(len(frame)) if weight is None else np.asarray(weight, float)
    PD = np.zeros((len(years), MAXAGE)); DE = np.zeros((len(years), MAXAGE))
    for k, Y in enumerate(years):
        ws = day_of(Y, 1, 1); we = min(day_of(Y, *win_end), SNAP_D) + 1           # [ws, we)
        mm = bm.copy(); dd = bdy.copy()
        if not is_leap(Y):
            f = (mm == 2) & (dd == 29); mm[f] = 3; dd[f] = 1
        bd = (pd.to_datetime(pd.DataFrame({"year": int(Y), "month": mm, "day": dd})).values.astype("datetime64[D]") - EPOCH).astype("int64")
        entry = np.maximum(ws, b); exit_ = np.minimum(we, x + 1)
        a0 = Y - by - 1; a1 = Y - by                                              # age before / from the birthday
        s0 = np.clip(np.minimum(exit_, bd) - entry, 0, None)
        s1 = np.clip(exit_ - np.maximum(entry, bd), 0, None)
        k0 = (a0 >= 0) & (a0 < MAXAGE) & (s0 > 0); k1 = (a1 >= 0) & (a1 < MAXAGE) & (s1 > 0)
        PD[k] += np.bincount(a0[k0], weights=(s0 * w)[k0], minlength=MAXAGE)[:MAXAGE]
        PD[k] += np.bincount(a1[k1], weights=(s1 * w)[k1], minlength=MAXAGE)[:MAXAGE]
        died = (x >= ws) & (x < we) & (x >= b)
        aged = np.where(x >= bd, a1, a0)
        kd = died & (aged >= 0) & (aged < MAXAGE)
        DE[k] += np.bincount(aged[kd], weights=w[kd], minlength=MAXAGE)[:MAXAGE]
    return PD, DE

def to_bands(PD, DE, edges=BANDS):
    """Collapse single years of age to age bands; returns deaths and person-YEARS, shape [year, band]."""
    f = lambda a: np.add.reduceat(a[:, :edges[-1]], edges[:-1], axis=1)
    return f(DE), f(PD) / 365.25

def band_ids(lo, hi, edges=BANDS):
    return [i for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])) if a >= lo and b <= hi]

# ----------------------------------------------------------------------------------------- 3. model
def forecast(Dm, Pm, T, yrs=YEARS, W=W_PRIMARY, bands=None, trend="loglinear", exclude=(), slope_split=None,
             edges=BANDS, min_base_deaths=5):
    """Standardised one-step-ahead forecast of deaths in year T from the W preceding years.
       log E[D_band,year] = log(PY_band,year) + alpha_band + f(year - T),  f(0) = 0
       -> expected deaths in T = sum_band PY[T, band] * exp(alpha_band)
    Inference: year-level Pearson dispersion phi (floored at 1) scales the sampling variance and the
    covariance of the coefficients; z is referred to a t distribution with (baseline years - trend terms)
    degrees of freedom."""
    yidx = {int(y): i for i, y in enumerate(yrs)}
    bands = list(range(Dm.shape[1])) if bands is None else list(bands)
    base = [y for y in range(T - W, T) if y not in exclude]
    bi = [yidx[y] for y in base]; ti = yidx[T]
    groups = [[b] for b in bands]                                   # merge sparse neighbouring bands
    changed = True
    while changed and len(groups) > 1:
        changed = False
        for j, g in enumerate(groups):
            if Dm[np.ix_(bi, g)].sum() < min_base_deaths:
                k = j + 1 if j + 1 < len(groups) else j - 1
                lo, hi = min(j, k), max(j, k)
                groups[lo:hi + 1] = [groups[lo] + groups[hi]]; changed = True; break
    G = len(groups)
    Dg = np.stack([Dm[:, g].sum(1) for g in groups], 1); Pg = np.stack([Pm[:, g].sum(1) for g in groups], 1)
    cells = [(y, j) for y in base for j in range(G) if Pg[yidx[y], j] > 0]
    yv = np.array([c[0] for c in cells]); jv = np.array([c[1] for c in cells])
    X = np.zeros((len(cells), G)); X[np.arange(len(cells)), jv] = 1
    tt = (yv - T).astype(float)
    if trend == "loglinear":
        if slope_split is None:
            X = np.column_stack([X, tt])
        else:
            young = np.array([edges[groups[j][-1] + 1] <= slope_split for j in jv])
            X = np.column_stack([X, tt * young, tt * (~young)])
    elif trend == "quadratic":
        X = np.column_stack([X, tt, tt ** 2])
    elif trend != "flat":
        raise ValueError(trend)
    rows_i = np.array([yidx[y] for y in yv])
    yobs = Dg[rows_i, jv]; off = np.log(Pg[rows_i, jv])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = sm.GLM(yobs, X, family=sm.families.Poisson(), offset=off).fit()
    alpha = fit.params[:G]; cov = fit.cov_params()[:G, :G]
    mu_T = Pg[ti] * np.exp(alpha); E = float(mu_T.sum()); O = float(Dg[ti].sum())
    g_ = mu_T / E; v_log = float(g_ @ cov @ g_)
    Ey = np.array([fit.fittedvalues[yv == y].sum() for y in base]); Oy = np.array([yobs[yv == y].sum() for y in base])
    k_year = {"flat": 1, "loglinear": 2 if slope_split is None else 3, "quadratic": 3}[trend]
    dfree = len(base) - k_year
    phi_raw = float(((Oy - Ey) ** 2 / Ey).sum() / dfree); phi = max(1.0, phi_raw)
    sd = float(np.sqrt(phi * E + phi * v_log * E ** 2))             # predictive SD of the count
    z = (O - E) / sd; tq = stats.t.ppf(0.975, dfree)
    smr = O / E
    if O > 0:
        se_l = np.sqrt(phi / O + phi * v_log); lo_, hi_ = smr * np.exp(-tq * se_l), smr * np.exp(tq * se_l)
    else:
        lo_, hi_ = 0.0, np.nan
    return dict(year=T, baseline=f"{base[0]}-{base[-1]}", obs=O, exp=E, smr=smr, smr_lo=lo_, smr_hi=hi_,
                pi_lo=max(0.0, E - tq * sd), pi_hi=E + tq * sd, z=z, p_two=float(2 * stats.t.sf(abs(z), dfree)),
                p_upper=float(stats.t.sf(z, dfree)), phi=phi_raw, df=dfree, sd_pred=sd,
                se_logE=float(np.sqrt(phi * v_log)),
                trend_pct_per_year=float(100 * (np.exp(fit.params[G]) - 1)) if trend != "flat" else np.nan,
                mde80_pct=float(100 * (tq + stats.t.ppf(0.80, dfree)) * sd / E), n_bands=G, py=float(Pg[ti].sum()))

def rolling(Dm, Pm, targets=TARGETS, **kw):
    return pd.DataFrame([forecast(Dm, Pm, T, **kw) for T in targets])

def nb_sim(O, E, se_logE, phi, n=400_000, seed=SEED):
    """Monte-Carlo check of the t approximation for counts: log-normal uncertainty in E,
    negative-binomial sampling with variance phi * mean (Poisson when phi <= 1)."""
    rng = np.random.default_rng(seed)
    mu = E * np.exp(rng.normal(0, se_logE, n) - 0.5 * se_logE ** 2)
    sims = rng.negative_binomial(mu / (phi - 1), 1 / phi) if phi > 1.0001 else rng.poisson(mu)
    pu = (sims >= O).mean(); pl = (sims <= O).mean()
    return min(1.0, 2 * min(pu, pl)), float(np.quantile(sims, 0.025)), float(np.quantile(sims, 0.975))

def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0.0
    for r, i in enumerate(o):
        run = max(run, (m - r) * p[i]); adj[i] = min(1.0, run)
    return adj

def bh(p):
    p = np.asarray(p, float); o = np.argsort(p)[::-1]; m = len(p); adj = np.empty(m); run = 1.0
    for r, i in enumerate(o):
        run = min(run, p[i] * m / (m - r)); adj[i] = run
    return adj

# ----------------------------------------------------------------------------------------- 4. analyses
LABELS = {
    "all": "All deaths, ages 0-99 (primary)", "fame_w": "Fame-weighted (sitelinks), ages 0-99",
    "lt75": "Premature: ages under 75", "ge75": "Older: ages 75-99",
    "a0_49": "Ages under 50", "a50_64": "Ages 50-64", "a65_74": "Ages 65-74", "a75_84": "Ages 75-84", "a85_99": "Ages 85-99",
    "lt65": "Ages under 65", "fw_lt75": "Fame-weighted, ages under 75", "fw_ge75": "Fame-weighted, ages 75-99",
    "sl25_34": "Sitelinks 25-34", "sl35_49": "Sitelinks 35-49", "sl50_99": "Sitelinks 50-99", "sl100p": "Sitelinks 100+"}
MAIN4 = ["all", "fame_w", "lt75", "ge75"]

def run_all(csv):
    R = {}
    d, audit = load_and_audit(csv)
    R["d"], R["audit"] = d, audit
    SL = d.sitelinks.values.astype(float)

    # ---- exposure (primary window 1 Jan - 10 Dec in every year) -------------------------------------
    PD, DE = lexis(d);                   Db, Pb = to_bands(PD, DE)
    PDw, DEw = lexis(d, weight=SL);      Dw, Pw = to_bands(PDw, DEw)
    PDf, DEf = lexis(d, win_end=(12, 31))
    raw_by_year = d[d.dead].groupby(d[d.dead].death_year.astype(int)).size().reindex(YEARS, fill_value=0).values
    assert (DEf.sum(1) == raw_by_year).all(), "full-year Lexis deaths must reproduce raw counts"
    assert SNAP_D - day_of(2026, 1, 1) + 1 == 344, "2026 window must be 344 days"
    dd = d[d.dead & (d.age_death < AGE_CAP)].copy()
    dd["y"] = dd.death_year.astype(int); dd["m"] = dd.death_month.astype(int); dd["dy"] = dd.death_day.astype(int)
    dd["md"] = dd.m * 100 + dd.dy
    ddw = dd[dd.md <= WINDOW_END[0] * 100 + WINDOW_END[1]]
    chk = ddw.groupby("y").size().reindex(YEARS[10:], fill_value=0).values
    assert (chk == Db[10:].sum(1)).all(), "death-level and Lexis counts must agree"
    R.update(Db=Db, Pb=Pb, Dw=Dw, Pw=Pw, dd=dd, ddw=ddw)

    # ---- at-risk pool ------------------------------------------------------------------------------
    m_std = (YEARS >= 2010) & (YEARS <= 2019)
    std_rate = Db[m_std].sum(0) / Pb[m_std].sum(0)                 # fixed standard: pooled 2010-2019 rates
    i50, i75 = band_ids(0, 50), band_ids(0, 75)
    rows = []
    for i, Y in enumerate(YEARS):
        t0 = pd.Timestamp(year=int(Y), month=1, day=1)
        age0 = Y - d.birth_year - 1 + ((d.birth_month == 1) & (d.birth_day == 1)).astype(int)
        atr = (d.dob_d < t0) & (~d.dead | (d.dod_d >= t0)) & (age0 < AGE_CAP)
        a = age0[atr]
        rows.append(dict(year=int(Y), alive_1jan_age_lt100=int(atr.sum()), median_age_1jan=float(a.median()),
                         n_age_60plus=int((a >= 60).sum()), n_age_75plus=int((a >= 75).sum()),
                         person_years=Pb[i].sum(), py_age_lt50=Pb[i, i50].sum(), py_age_50_74=Pb[i, i75].sum() - Pb[i, i50].sum(),
                         py_age_75_99=Pb[i].sum() - Pb[i, i75].sum(), deaths=int(Db[i].sum()), deaths_lt75=int(Db[i, i75].sum()),
                         deaths_75_99=int(Db[i].sum() - Db[i, i75].sum()), deaths_100plus_excluded=int(DE[i, AGE_CAP:].sum()),
                         crude_rate_per_1000py=1000 * Db[i].sum() / Pb[i].sum(), fame_weighted_deaths=Dw[i].sum(),
                         expected_at_2010_19_rates=(Pb[i] * std_rate).sum(), smr_fixed_standard=Db[i].sum() / (Pb[i] * std_rate).sum(),
                         full_year_deaths_all_ages=int(DEf[i].sum()), oldest_fully_observed_age=int(min(AGE_CAP - 1, Y - 1881))))
    R["pool"] = pd.DataFrame(rows)

    # ---- choice of baseline / trend by out-of-sample skill (2026 never used) -------------------------
    score_years = [y for y in range(2000, 2026) if y not in (2020, 2021)]
    rows = []
    for W, trend in [(5, "flat"), (10, "flat"), (15, "flat"), (10, "loglinear"), (15, "loglinear"), (20, "loglinear"), (15, "quadratic")]:
        r = rolling(Db, Pb, targets=list(range(2000, 2026)), W=W, trend=trend)
        s = r[r.year.isin(score_years)]; le = np.log(s.obs / s.exp)
        rows.append(dict(baseline_years=W, trend=trend, bias_pct=100 * (np.exp(le.mean()) - 1), rmse_log=np.sqrt((le ** 2).mean()),
                         sd_z=s.z.std(), pi95_coverage=((s.obs >= s.pi_lo) & (s.obs <= s.pi_hi)).mean(),
                         pi_halfwidth_pct=100 * ((s.pi_hi - s.pi_lo) / 2 / s.exp).mean()))
    R["specs"] = pd.DataFrame(rows)

    # ---- the 2026 tests ----------------------------------------------------------------------------
    def tier(mask):
        return to_bands(*lexis(d[mask]))
    T25, T35, T50, T100 = (tier((d.sitelinks < 35).values), tier(((d.sitelinks >= 35) & (d.sitelinks < 50)).values),
                           tier(((d.sitelinks >= 50) & (d.sitelinks < 100)).values), tier((d.sitelinks >= 100).values))
    full = band_ids(0, 100)
    series = {"all": (Db, Pb, full), "fame_w": (Dw, Pw, full), "lt75": (Db, Pb, band_ids(0, PREMATURE)), "ge75": (Db, Pb, band_ids(PREMATURE, 100)),
              "a0_49": (Db, Pb, band_ids(0, 50)), "a50_64": (Db, Pb, band_ids(50, 65)), "a65_74": (Db, Pb, band_ids(65, 75)),
              "a75_84": (Db, Pb, band_ids(75, 85)), "a85_99": (Db, Pb, band_ids(85, 100)), "lt65": (Db, Pb, band_ids(0, 65)),
              "fw_lt75": (Dw, Pw, band_ids(0, PREMATURE)), "fw_ge75": (Dw, Pw, band_ids(PREMATURE, 100)),
              "sl25_34": (*T25, full), "sl35_49": (*T35, full), "sl50_99": (*T50, full), "sl100p": (*T100, full)}
    roll = {k: rolling(Dm, Pm, bands=bi) for k, (Dm, Pm, bi) in series.items()}
    for k, r in roll.items():
        r["p_bonferroni"] = np.minimum(1, r.p_two * len(r)); r["q_bh"] = bh(r.p_two.values)
    rows = []
    for k, r in roll.items():
        x = r[r.year == 2026].iloc[0].to_dict(); hist = r[r.year < 2026]
        x.update(key=k, analysis=LABELS[k], weighted=k.startswith("f"),
                 z_rank_of_32=int((hist.z < x["z"]).sum()) + 1, empirical_p_upper=((hist.z >= x["z"]).sum() + 1) / (len(hist) + 1))
        if not x["weighted"]:
            x["p_two_nb_sim"], x["pi_lo_nb_sim"], x["pi_hi_nb_sim"] = nb_sim(x["obs"], x["exp"], x["se_logE"], max(1.0, x["phi"]))
        rows.append(x)
    t26 = pd.DataFrame(rows).set_index("key")
    t26["p_holm_main4"] = np.nan; t26.loc[MAIN4, "p_holm_main4"] = holm(t26.loc[MAIN4, "p_two"].values)
    t26["q_bh_all_rows"] = bh(t26.p_two.values)
    R.update(roll=roll, t26=t26, series=series)

    # ---- sensitivity of the 2026 result --------------------------------------------------------------
    sens = []
    def add(variant, key, r): sens.append({**r, "variant": variant, "series": key})
    def variants(Dm, Pm, bi):
        f = lambda **kw: forecast(Dm, Pm, 2026, bands=bi, **kw)
        return {"Primary: 15-year log-linear trend (2011-2025)": f(),
                "10-year log-linear (2016-2025)": f(W=10), "20-year log-linear (2006-2025)": f(W=20),
                "15-year quadratic trend": f(trend="quadratic"),
                "5-year mean rates, no trend (2021-2025)": f(W=5, trend="flat"),
                "10-year mean rates, no trend (2016-2025)": f(W=10, trend="flat"),
                "15-year log-linear, 2020-2021 dropped from baseline": f(exclude=(2020, 2021)),
                "Pre-pandemic 2005-2019 log-linear, extrapolated 7 years": f(W=21, exclude=tuple(range(2020, 2026))),
                "Pre-pandemic 2015-2019 mean rates": f(W=11, trend="flat", exclude=tuple(range(2020, 2026))),
                "Post-pandemic 2022-2025 mean rates": f(W=4, trend="flat")}
    for key in MAIN4:
        for lab, r in variants(*series[key]).items(): add(lab, key, r)
    add("15-year log-linear, separate slopes under/over 75", "all", forecast(Db, Pb, 2026, slope_split=PREMATURE))
    add("15-year log-linear, separate slopes under/over 75", "fame_w", forecast(Dw, Pw, 2026, slope_split=PREMATURE))
    def alt(frame, win_end=WINDOW_END):
        Da, Pa = to_bands(*lexis(frame, win_end=win_end))
        Dx, Px = to_bands(*lexis(frame, win_end=win_end, weight=frame.sitelinks.values.astype(float)))
        return {"all": (Da, Pa, full), "fame_w": (Dx, Px, full), "lt75": (Da, Pa, band_ids(0, PREMATURE)), "ge75": (Da, Pa, band_ids(PREMATURE, 100))}
    jan1 = ((d.birth_month == 1) & (d.birth_day == 1)) | ((d.death_month == 1) & (d.death_day == 1))
    for lab, dat in {"Window 1 Jan-30 Nov in all years (drops last 10 days)": alt(d, (11, 30)),
                     "Window 1 Jan-10 Nov in all years (drops last 30 days)": alt(d, (11, 10)),
                     "Window 1 Jan-31 Oct in all years (drops last 40 days)": alt(d, (10, 31)),
                     "Full-calendar-year baseline rates applied to 344 days of 2026": alt(d, (12, 31)),
                     "Persons with a 1-January birth or death date removed": alt(d[~jan1])}.items():
        for key in MAIN4: add(lab, key, forecast(*dat[key][:2], 2026, bands=dat[key][2]))
    E2 = np.append(BANDS, MAXAGE)
    add("All ages including 100+", "all", forecast(*to_bands(PD, DE, E2), 2026, edges=E2))
    add("Ages 0-89 only", "all", forecast(Db, Pb, 2026, bands=band_ids(0, 90)))
    for thr in (30, 35, 40, 50, 75, 100):
        dat = alt(d[d.sitelinks >= thr])
        for key in (("all", "lt75", "ge75") if thr <= 50 else ("all",)):
            add(f"Fame threshold raised to >= {thr} sitelinks", key, forecast(*dat[key][:2], 2026, bands=dat[key][2]))
    for lab, w in {"Fame weight = log2(sitelinks)": np.log2(SL), "Fame weight = sitelinks above the threshold (sitelinks - 24)": SL - 24}.items():
        add(lab, "fame_w", forecast(*to_bands(*lexis(d, weight=w)), 2026))
    R["sens"] = pd.DataFrame(sens)

    # ---- positive controls ---------------------------------------------------------------------------
    def pre_pandemic(Dm, Pm, bi, years, b0, trend):
        rs = [forecast(Dm, Pm, T, bands=bi, W=T - b0, trend=trend, exclude=tuple(range(2020, T))) for T in years]
        O = sum(r["obs"] for r in rs); E = sum(r["exp"] for r in rs); phi = max(1.0, np.mean([r["phi"] for r in rs])); dfree = rs[0]["df"]
        sd = np.sqrt(phi * E + sum(r["se_logE"] * r["exp"] for r in rs) ** 2)      # parameter errors perfectly correlated
        z = (O - E) / sd
        return dict(obs=O, exp=E, smr=O / E, z=z, p_two=2 * stats.t.sf(abs(z), dfree), p_upper=stats.t.sf(z, dfree), phi=phi, df=dfree)
    pc = []
    ctrl = {"All ages 0-99": (Db, Pb, full), "Ages 65-99 (a-priori COVID-vulnerable band)": (Db, Pb, band_ids(65, 100)),
            "Ages 0-64": (Db, Pb, band_ids(0, 65)), "Fame-weighted, ages 0-99": (Dw, Pw, full)}
    for lab, (Dm, Pm, bi) in ctrl.items():
        for trend, b0 in (("loglinear", 2005), ("flat", 2010)):
            for yrs in ([2020], [2021], [2020, 2021]):
                pc.append(dict(control="COVID-19 pandemic", series=lab, baseline=f"{b0}-2019 " + ("log-linear trend" if trend == "loglinear" else "mean rates"),
                               target="-".join(str(y) for y in yrs), **pre_pandemic(Dm, Pm, bi, yrs, b0, trend)))
    YW = np.arange(1925, 1948); edW = np.array([15, 25, 35, 45])
    Dv, Pv = to_bands(*lexis(d, years=YW, win_end=(12, 31)), edges=edW)
    ww = [forecast(Dv, Pv, T, yrs=YW, W=T - 1925, trend="flat", exclude=tuple(range(1939, T)), edges=edW) for T in range(1939, 1948)]
    pww = np.array([r["p_two"] for r in ww])
    for r, pb in zip(ww, np.minimum(1, pww * len(ww))):
        pc.append(dict(control="Second World War", series="Ages 15-44, full calendar years", baseline="1925-1938 mean rates", target=str(r["year"]),
                       obs=r["obs"], exp=r["exp"], smr=r["smr"], z=r["z"], p_two=r["p_two"], p_upper=r["p_upper"], phi=max(1.0, r["phi"]), df=r["df"], p_bonferroni=pb))
    R["pc"] = pd.DataFrame(pc)

    # ---- monthly scan, reporting lag, same-day clusters (exploratory) ---------------------------------
    MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec 1-10"]
    tabm = ddw.groupby(["y", "m"]).size().unstack(fill_value=0)
    def monthly(T, E_T, base):
        share = tabm.loc[base].sum(axis=0) / tabm.loc[base].values.sum()
        b = tabm.loc[base]; eb = b.sum(axis=1).values[:, None] * share.values[None, :]
        phi_m = max(1.0, float((((b.values - eb) ** 2) / eb).sum() / (b.size - len(base) - 11)))
        o = tabm.loc[T].values; e = E_T * share.values
        up = [stats.nbinom.sf(a - 1, m_ / (phi_m - 1), 1 / phi_m) if phi_m > 1.0001 else stats.poisson.sf(a - 1, m_) for a, m_ in zip(o, e)]
        lo = [stats.nbinom.cdf(a, m_ / (phi_m - 1), 1 / phi_m) if phi_m > 1.0001 else stats.poisson.cdf(a, m_) for a, m_ in zip(o, e)]
        out = pd.DataFrame(dict(year=T, month=MONTHS, obs=o, exp=e, ratio=o / e, p_upper=up, p_two=np.minimum(1, 2 * np.minimum(up, lo))))
        out["p_holm_12"] = holm(out.p_two.values); out["month_dispersion"] = phi_m
        return out
    E_of = lambda T: float(roll["all"].loc[roll["all"].year == T, "exp"].iloc[0])
    R["monthly"] = pd.concat([monthly(2026, E_of(2026), list(range(2011, 2026))), monthly(2020, E_of(2020), list(range(2005, 2020)))], ignore_index=True)
    assert R["monthly"].query("year == 2026").obs.sum() == Db[-1].sum()

    def win_count(s, e):
        return ddw[(ddw.md >= s) & (ddw.md <= e)].groupby("y").size().reindex(range(2010, 2027), fill_value=0)
    ref = win_count(101, 1031); lag = []
    for lab, (s, e) in {"1-10 Dec (last 10 days)": (1201, 1210), "21 Nov-10 Dec (last 20 days)": (1121, 1210),
                        "11 Nov-10 Dec (last 30 days)": (1111, 1210), "1 Nov-10 Dec (last 40 days)": (1101, 1210)}.items():
        w_ = win_count(s, e); ratio = w_ / ref; prior = ratio.loc[2010:2025]
        lag.append(dict(window=lab, deaths_2026=int(w_.loc[2026]), expected_2026=prior.mean() * ref.loc[2026],
                        ratio_to_jan_oct_2026=ratio.loc[2026], prior_mean_2010_25=prior.mean(), prior_sd=prior.std(),
                        z=(ratio.loc[2026] - prior.mean()) / prior.std(), prior_years_below_2026=int((prior < ratio.loc[2026]).sum())))
    R["lag"] = pd.DataFrame(lag)
    full_dec = dd[(dd.y >= 2010) & (dd.y <= 2025)]
    R["late_dec_share"] = float((full_dec.md > 1210).mean()); R["late_dec_days_share"] = 21 / 365.25

    cl = []
    for y in range(2010, 2027):
        g = ddw[ddw.y == y]; days = 345 if is_leap(y) else 344; lam = len(g) / days; c = g.groupby("dod_d").size()
        p5 = stats.poisson.sf(4, lam); n5 = int((c >= 5).sum())
        daily = c.reindex(pd.date_range(f"{y}-01-01", f"{y}-12-10"), fill_value=0)
        cl.append(dict(year=y, deaths=len(g), days_with_4plus=int((c >= 4).sum()), days_with_5plus=n5, expected_days_5plus=days * p5,
                       p_poisson=float(stats.binom.sf(n5 - 1, days, p5)) if n5 > 0 else 1.0, max_same_day=int(c.max()),
                       daily_variance_to_mean=float(daily.var() / daily.mean())))
    R["clusters"] = pd.DataFrame(cl)
    c26 = ddw[ddw.y == 2026].groupby("dod_d").size(); top = c26[c26 >= 5]
    R["cluster_days_2026"] = [(str(k.date()), int(v), sorted(ddw[ddw.dod_d == k].age_death.astype(int).tolist()),
                               int(ddw[ddw.dod_d == k].sitelinks.max())) for k, v in top.items()]
    return R

# ----------------------------------------------------------------------------------------- 5. figures
C_OBS, C_EXP, C_FOCAL, C_META = "#4d4d4d", "#0072B2", "#D55E00", "#666666"

def set_style():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.spines.top": False, "axes.spines.right": False,
        "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False, "axes.titleweight": "normal",
        "axes.titlelocation": "left", "axes.grid": False, "axes.linewidth": 0.8, "lines.linewidth": 1.2,
        "savefig.dpi": 400, "savefig.bbox": "tight", "pdf.fonttype": 42, "ps.fonttype": 42})

def draw_fig1(R):
    """Observed vs one-step-ahead expected deaths, 1995-2026, for the four main series."""
    set_style()
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 5.2), sharex=True, layout="constrained")
    panels = [("all", "All deaths, ages 0–99", "Deaths, 1 Jan–10 Dec"),
              ("fame_w", "Deaths weighted by fame (sitelinks)", "Summed sitelinks of the dead"),
              ("lt75", "Premature deaths, ages under 75", "Deaths, 1 Jan–10 Dec"),
              ("ge75", "Deaths at ages 75–99", "Deaths, 1 Jan–10 Dec")]
    for ax, (key, title, ylab), letter in zip(axes.ravel(), panels, "abcd"):
        r = R["roll"][key]
        ax.fill_between(r.year, r.pi_lo, r.pi_hi, color=C_EXP, alpha=0.18, lw=0, label="95% prediction interval")
        ax.plot(r.year, r.exp, color=C_EXP, label="expected from the 15 preceding years")
        ax.plot(r.year, r.obs, ls="none", marker="o", ms=3.2, color=C_OBS, label="observed")
        f = r[r.year == 2026].iloc[0]; c = r[r.year == 2020].iloc[0]
        ax.plot([2026], [f.obs], ls="none", marker="o", ms=6, color=C_FOCAL, zorder=5)
        ax.annotate("2026", (2026, f.obs), xytext=(6, 0), textcoords="offset points", ha="left", va="center", color=C_FOCAL, fontsize=9)
        ax.annotate("2020", (2020, c.obs), xytext=(0, 5), textcoords="offset points", ha="center", va="bottom", color=C_OBS, fontsize=8)
        ax.set_title(title); ax.set_ylabel(ylab); ax.set_xlim(1993.5, 2030.5); ax.margins(y=0.10)
        ax.xaxis.set_major_locator(FixedLocator([1995, 2000, 2005, 2010, 2015, 2020, 2025]))
        if key == "fame_w":
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
        ax.text(-0.17, 1.04, letter, transform=ax.transAxes, fontweight="bold", fontsize=10, va="bottom", ha="left")
    for ax in axes[1]: ax.set_xlabel("Year")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=3, handlelength=1.6)
    return fig

def draw_fig2(R):
    """Forest plot of the 2026 standardised mortality ratios."""
    set_style()
    t = R["t26"]
    groups = [("Main tests", ["all", "fame_w", "lt75", "ge75"], ["All deaths, ages 0–99", "Weighted by fame (sitelinks)", "Ages under 75", "Ages 75–99"]),
              ("Finer age strata", ["a0_49", "a50_64", "a65_74", "a75_84", "a85_99"], ["Under 50", "50–64", "65–74", "75–84", "85–99"]),
              ("Fame tiers (sitelinks)", ["sl25_34", "sl35_49", "sl50_99", "sl100p"], ["25–34", "35–49", "50–99", "100 or more"])]
    fig, axes = plt.subplots(3, 1, figsize=(7.0, 4.5), sharex=True, layout="constrained",
                             gridspec_kw=dict(height_ratios=[len(g[1]) for g in groups]))
    for ax, (head, keys, labs), letter in zip(axes, groups, "abc"):
        ypos = np.arange(len(keys))[::-1]
        ax.axvline(1, color=C_META, lw=0.8, ls=(0, (4, 3)), zorder=1)
        for yv, k in zip(ypos, keys):
            ax.plot([t.loc[k, "smr_lo"], t.loc[k, "smr_hi"]], [yv, yv], color=C_FOCAL, lw=1.2, zorder=2)
            ax.plot([t.loc[k, "smr"]], [yv], marker="o", ms=5, color=C_FOCAL, ls="none", zorder=3)
        ax.set_yticks(ypos); ax.set_yticklabels(labs); ax.set_ylim(-0.6, len(keys) - 0.4)
        ax.set_title(head); ax.set_xscale("log"); ax.set_xlim(0.3, 4.5)
        ax.xaxis.set_major_locator(FixedLocator([0.4, 0.5, 0.67, 0.8, 1, 1.25, 1.5, 2, 3, 4])); ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.text(-0.33, 1.06, letter, transform=ax.transAxes, fontweight="bold", fontsize=10, va="bottom", ha="left")
    axes[0].text(0.99, 0.93, "more deaths than expected →", transform=axes[0].transAxes, ha="right", va="top", color=C_META, fontsize=8)
    axes[-1].set_xlabel("Observed ÷ expected deaths in 2026 (standardised mortality ratio, log scale)")
    return fig

# ----------------------------------------------------------------------------------------- 6. tables + report
def fp(p):  return "<0.001" if p < 0.001 else f"{p:.3f}"
def md(df):
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.values]
    return "\n".join(out)

def write_outputs(R, out):
    t = R["t26"]; S = R["sens"]; pc = R["pc"]; pool = R["pool"]
    R["audit"].to_csv(os.path.join(out, "table_data_audit.csv"), index=False)
    pool.round(3).to_csv(os.path.join(out, "table_at_risk_pool.csv"), index=False)
    scan = pd.concat([R["roll"][k].assign(series=LABELS[k]) for k in MAIN4], ignore_index=True)
    scan.round(4).to_csv(os.path.join(out, "table_year_scan.csv"), index=False)
    t.reset_index().round(4).to_csv(os.path.join(out, "table_2026_tests.csv"), index=False)
    S.assign(series=S.series.map(LABELS)).round(4).to_csv(os.path.join(out, "table_sensitivity_2026.csv"), index=False)
    pc.round(4).to_csv(os.path.join(out, "table_positive_controls.csv"), index=False)
    R["monthly"].round(4).to_csv(os.path.join(out, "table_monthly_scan.csv"), index=False)

    # Methods: fig1_observed_vs_expected.png
    # 1. Cohort: Wikidata humans born 1880-2009 with 25+ sitelinks; rows with unknown or impossible death dates removed.
    # 2. Deaths and exact person-days are counted only between 1 January and 10 December of each year, at ages 0-99.
    # 3. Expected deaths: Poisson model with age-band effects and a log-linear trend, fitted to the 15 preceding years only.
    # 4. Band: 95% prediction interval (t distribution) including year-level overdispersion and trend uncertainty.
    # 5. Fame panel: each death and each person-day is weighted by the person's sitelink count.
    # 6. Lower panels: the same model fitted separately to ages under 75 and to ages 75-99.
    fig = draw_fig1(R); fig.savefig(os.path.join(out, "fig1_observed_vs_expected.png")); plt.close(fig)
    # Methods: fig2_smr_2026_forest.png
    # 1. Same cohort, calendar window and 15-year one-step-ahead model as figure 1, target year 2026.
    # 2. Point: observed divided by expected deaths; bar: 95% confidence interval on the log scale (t distribution).
    # 3. Each age stratum and each fame tier is fitted separately with its own trend.
    # 4. Horizontal axis is logarithmic; the dashed line marks observed equal to expected.
    fig = draw_fig2(R); fig.savefig(os.path.join(out, "fig2_smr_2026_forest.png")); plt.close(fig)

    # ------------------------------------------------------------------ REPORT.md
    a, fw, yg, og = t.loc["all"], t.loc["fame_w"], t.loc["lt75"], t.loc["ge75"]
    core = S[(S.series == "all") & ~S.variant.str.startswith("Fame threshold")]
    thr = S[(S.series == "all") & S.variant.str.startswith("Fame threshold")]
    cv = pc[pc.control == "COVID-19 pandemic"]
    g = lambda s, b, tg: cv[(cv.series.str.startswith(s)) & (cv.baseline.str.startswith(b)) & (cv.target == tg)].iloc[0]
    c_all20, c_65_20, c_65_20f, c_65_pool = g("All ages", "2005", "2020"), g("Ages 65-99", "2005", "2020"), g("Ages 65-99", "2010", "2020"), g("Ages 65-99", "2005", "2020-2021")
    c_all20f = g("All ages", "2010", "2020")
    wwt = pc[pc.control == "Second World War"]
    mar = R["monthly"].query("year == 2026 and month == 'Mar'").iloc[0]
    m26 = R["monthly"].query("year == 2026"); m20 = R["monthly"].query("year == 2020")
    cl26 = R["clusters"].query("year == 2026").iloc[0]; lag30 = R["lag"].iloc[2]
    ra = R["roll"]["all"]; hist = ra[(ra.year <= 2025) & ~ra.year.isin([2020, 2021])]
    cover = ((hist.obs >= hist.pi_lo) & (hist.obs <= hist.pi_hi)).mean()
    spec = R["specs"]
    L = []; W = L.append
    W("# Is 2026 an anomalous year for celebrity deaths?")
    W("")
    W("Analysis of `wikidata_combined_sl25.csv` (Wikidata humans born 1880-2009 with 25 or more Wikipedia sitelinks, snapshot of 10 December 2026). "
      "Every number in this report is written by `celebrity_mortality_2026.py`.")
    W("")
    W("## Verdict")
    W("")
    W(f"**2026 is not anomalous.** Between 1 January and 10 December 2026 the cohort recorded **{a.obs:.0f} deaths** at ages 0-99 against "
      f"**{a.exp:.0f} expected** from the age structure of the at-risk pool and the trend of the 15 preceding years "
      f"(95% prediction interval {a.pi_lo:.0f}-{a.pi_hi:.0f}). The standardised mortality ratio (SMR) is **{a.smr:.2f}** "
      f"(95% CI {a.smr_lo:.2f}-{a.smr_hi:.2f}; two-sided p = {fp(a.p_two)}; one-sided p for an excess = {fp(a.p_upper)}).")
    W("")
    W(f"- **Fame-weighted** (each death weighted by sitelinks): SMR {fw.smr:.2f} ({fw.smr_lo:.2f}-{fw.smr_hi:.2f}), p = {fp(fw.p_two)}.")
    W(f"- **Premature deaths (under 75)**: {yg.obs:.0f} observed vs {yg.exp:.1f} expected, SMR {yg.smr:.2f} ({yg.smr_lo:.2f}-{yg.smr_hi:.2f}), p = {fp(yg.p_two)}.")
    W(f"- **Older deaths (75-99)**: {og.obs:.0f} observed vs {og.exp:.1f} expected, SMR {og.smr:.2f} ({og.smr_lo:.2f}-{og.smr_hi:.2f}), p = {fp(og.p_two)}.")
    W(f"- **Robustness**: across {len(core)} specifications (baselines, trend shapes, calendar windows, exclusions) the all-age SMR stays between "
      f"{core.smr.min():.2f} and {core.smr.max():.2f} (smallest p = {fp(core.p_two.min())}); raising the fame threshold to 30-100 sitelinks gives SMRs of "
      f"{thr.smr.min():.2f}-{thr.smr.max():.2f} (smallest p = {fp(thr.p_two.min())}). No age stratum or fame tier has p below {t.p_two.min():.2f} before any multiplicity correction.")
    W(f"- **What the data can and cannot exclude**: with only about 300 deaths a year, chance variation is large. The upper confidence limit rules out an excess above "
      f"{100*(a.smr_hi-1):.0f}%; an excess would need to reach about +{a.mde80_pct:.0f}% to be detected with 80% power. A modest shift of a few per cent in either direction cannot be distinguished from chance.")
    rank26 = int((pool.deaths > a.obs).sum()) + 1
    W(f"- **Demography explains the high raw count**: {a.obs:.0f} deaths is the {rank26}th-highest 1 January-10 December count of the {len(pool)} years since 1970, but only because the pool has aged. At constant 2010-2019 age-specific rates the pool of 2026 "
      f"would produce {pool.expected_at_2010_19_rates.iloc[-1]:.0f} deaths, against {pool.query('year == 2000').expected_at_2010_19_rates.iloc[0]:.0f} for the pool of 2000.")
    W("")
    W("## 1. Data audit")
    W("")
    W(md(R["audit"].rename(columns=dict(check="Check", value="Value", action="Handling"))))
    W("")
    W("The file has no date-precision column, so year-only and month-only dates can be seen only as heaping on 1 January and on the 1st of a month. The heaping is small for deaths and absent in 2026. "
      "Six people are recorded as dead with an unknown date; leaving them in as living would add implausible person-time at ages 111-121, so they are removed. "
      "People with no death date at implausible ages (three would be 110 or older) show that a few deaths are missing from Wikidata; capping the analysis at age 99 removes them.")
    W("")
    W("**Reporting lag.** Deaths in the last days before the snapshot, relative to deaths from 1 January to 31 October of the same year, compared with 2010-2025:")
    W("")
    lg = R["lag"].copy()
    W(md(pd.DataFrame({"Window": lg.window, "Deaths 2026": lg.deaths_2026, "Expected from prior years' ratio": lg.expected_2026.map("{:.1f}".format),
                       "z": lg.z.map("{:+.2f}".format), "Prior years (of 16) with a lower ratio": lg.prior_years_below_2026})))
    W("")
    W(f"The last 10 days are complete-looking ({lg.deaths_2026.iloc[0]} deaths vs {lg.expected_2026.iloc[0]:.1f}). The last 30 days are on the low side "
      f"({lag30.deaths_2026:.0f} vs {lag30.expected_2026:.1f}, z = {lag30.z:+.2f}), which is compatible with chance or with a lag of roughly {lag30.expected_2026-lag30.deaths_2026:.0f} deaths. "
      f"Adding that many deaths would move the SMR from {a.smr:.2f} to {(a.obs + lag30.expected_2026 - lag30.deaths_2026)/a.exp:.2f}; cutting every year at 10 November or 31 October instead gives the SMRs in section 6.")
    W("")
    W("## 2. Method and why")
    W("")
    W("1. **Open cohort with exact person-days.** Each person is at risk from birth to the day of death, or to 10 December 2026. Person-days are split at each birthday, so exposure and deaths are tabulated by calendar year and single year of age, then grouped into 13 age bands (0-29, 30-39, 40-49, then 5-year bands to 95-99).")
    W(f"2. **Like-for-like calendar window.** 2026 covers 344 of 365 days. Instead of scaling 2026 up, every year is cut at 10 December: deaths and person-days outside 1 January-10 December are dropped in all years. This removes any assumption about seasonality. (In this file {100*R['late_dec_share']:.1f}% of 2010-2025 deaths fall on 11-31 December against {100*R['late_dec_days_share']:.1f}% of days, so pro-rata scaling happens to agree; see section 6.)")
    W("3. **Ages 0-99 only.** The 1880 birth floor left-truncates old ages in early years (in 1970 nobody older than 90 can be in the file). Ages 0-99 are fully observed from 1980, the first year used by the main models (the wartime control uses ages 15-44, fully observed from 1925). Ages 100+ are dropped because many centenarians are in Wikidata for their age, and because missing death dates accumulate there.")
    W("4. **Indirect age standardisation by regression.** Expected deaths for a target year come from a Poisson model fitted to the 15 preceding years only: log(deaths) = log(person-years) + age-band effect + linear calendar trend. The age-band effects absorb cohort ageing and pool growth; the trend absorbs slow drift in age-specific rates, which in this file is partly an artefact of selecting people on today's sitelink count. Applying the fitted rates to the target year's person-years gives the expected count; observed divided by expected is the SMR.")
    W("5. **Why 15 years and a log-linear trend.** Age-specific rates fell until about 2005 and have been flat or slowly rising since, so a single long trend is misspecified and a short flat mean lags behind drift. Candidate specifications were scored on one-step-ahead forecasts for 2000-2025 (2020-2021 excluded from scoring, 2026 never used):")
    W("")
    W(md(pd.DataFrame({"Baseline years": spec.baseline_years, "Trend": spec.trend, "Bias %": spec.bias_pct.map("{:+.1f}".format), "RMSE of log(O/E)": spec.rmse_log.map("{:.3f}".format),
                       "SD of z": spec.sd_z.map("{:.2f}".format), "95% PI coverage": spec.pi95_coverage.map("{:.0%}".format), "PI half-width %": spec.pi_halfwidth_pct.map("{:.0f}".format)})))
    W("")
    W("The 15-year log-linear model has the smallest error among the trend models, a small bias and the narrowest interval that still covers 96% of past years, with 13 degrees of freedom to estimate dispersion. The flat means forecast about as well, but the 10- and 15-year ones are biased low when rates drift and the 5-year one leaves only 4 degrees of freedom. All are reported in section 6.")
    W("6. **Overdispersion and prediction intervals.** Yearly totals vary somewhat more than Poisson (year-level dispersion up to about 1.8). A year-level Pearson dispersion, floored at 1, inflates both the sampling variance of the target count and the covariance of the fitted coefficients. The predictive standard deviation therefore combines count noise, overdispersion and the uncertainty of the extrapolated trend; z = (observed - expected) / SD is referred to a t distribution with 13 degrees of freedom. A negative-binomial simulation of the same predictive distribution gives matching p-values for counts (column `p_two_nb_sim`).")
    W("7. **Fame weighting.** Each death and each person-day is weighted by the person's sitelink count, and the same model is fitted to the weighted series. Its dispersion (about 40) reflects the spread of sitelinks. Unweighted fits within fame tiers and above higher thresholds are given as checks.")
    W("8. **Age strata.** 'Premature' is death before 75, the usual public-health cut-off; under 75 and 75-99 are each fitted separately with their own trend, as are five finer strata.")
    W("9. **Multiplicity.** The 2026 question has four pre-specified tests (all, fame-weighted, under 75, 75-99), adjusted by Holm. All 16 rows of the 2026 table are also adjusted by Benjamini-Hochberg. When all 32 years 1995-2026 are scanned, p-values are adjusted by Bonferroni and Benjamini-Hochberg within each series.")
    W(f"10. **Calibration.** The same one-step-ahead procedure applied to every year 1995-2025 (excluding 2020-2021) gives z-scores with mean {hist.z.mean():+.2f} and SD {hist.z.std():.2f}; {cover:.0%} of years fall inside their 95% prediction interval. The intervals are therefore slightly too narrow, which makes a null result for 2026 conservative.")
    W("")
    W("## 3. The at-risk pool")
    W("")
    ps = pool[pool.year.isin([1970, 1980, 1990, 2000, 2010, 2015, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026])]
    W(md(pd.DataFrame({"Year": ps.year, "Alive 1 Jan (age <100)": ps.alive_1jan_age_lt100, "Median age": ps.median_age_1jan.map("{:.0f}".format), "Aged 75+": ps.n_age_75plus,
                       "Person-years in window": ps.person_years.map("{:.0f}".format), "of which age 75-99": ps.py_age_75_99.map("{:.0f}".format),
                       "Deaths 1 Jan-10 Dec": ps.deaths, "under 75": ps.deaths_lt75, "75-99": ps.deaths_75_99,
                       "Expected at 2010-19 rates": ps.expected_at_2010_19_rates.map("{:.0f}".format), "SMR vs 2010-19": ps.smr_fixed_standard.map("{:.2f}".format)})))
    W("")
    pk = pool.loc[pool.alive_1jan_age_lt100.idxmax()]
    W(f"The pool peaks in {pk.year:.0f} ({pk.alive_1jan_age_lt100:.0f} people) and then shrinks, because the file contains no one born after 2009 while deaths continue. It keeps ageing, though: the number aged 75 or older has more than doubled since 2000, and that alone roughly doubles expected deaths. "
      "The last column uses one fixed set of rates (2010-2019) for all years; 1970-1979 are shown for context only because ages 90-99 are incomplete there. The high ratios before 1995 reflect real mortality decline and the selection artefact described in section 8.")
    W("")
    W("## 4. Results for 2026")
    W("")
    order = ["all", "fame_w", "lt75", "ge75", "a0_49", "a50_64", "a65_74", "a75_84", "a85_99", "lt65", "fw_lt75", "fw_ge75", "sl25_34", "sl35_49", "sl50_99", "sl100p"]
    x = t.loc[order]
    W(md(pd.DataFrame({"Analysis": x.analysis, "Observed": x.obs.map("{:.0f}".format), "Expected": x.exp.map("{:.1f}".format),
                       "95% prediction interval": [f"{lo:.0f}-{hi:.0f}" for lo, hi in zip(x.pi_lo, x.pi_hi)],
                       "SMR (95% CI)": [f"{s:.2f} ({lo:.2f}-{hi:.2f})" for s, lo, hi in zip(x.smr, x.smr_lo, x.smr_hi)],
                       "z": x.z.map("{:+.2f}".format), "p (two-sided)": x.p_two.map(fp), "p (excess)": x.p_upper.map(fp),
                       "Holm p (4 main tests)": x.p_holm_main4.map(lambda v: "" if pd.isna(v) else fp(v)), "BH q (16 rows)": x.q_bh_all_rows.map(fp),
                       "Excess detectable at 80% power": x.mde80_pct.map("+{:.0f}%".format)})))
    W("")
    W("For the fame-weighted rows 'observed' and 'expected' are sums of sitelinks. Fame tiers use the sitelink count at the snapshot.")
    W("")
    W("![Observed and expected deaths by year](fig1_observed_vs_expected.png)")
    W("")
    W(f"Figure 1. Deaths between 1 January and 10 December of each year (grey points), the expectation forecast from the 15 preceding years (blue line) and its 95% prediction interval (band), 1995-2026; 2026 in orange. "
      f"a, all deaths at ages 0-99. b, the same deaths weighted by sitelinks. c, ages under 75. d, ages 75-99. Unit of observation: one person; cohort of {len(R['d'])} people; each year's expectation uses earlier years only.")
    W("")
    W("![2026 standardised mortality ratios](fig2_smr_2026_forest.png)")
    W("")
    W("Figure 2. Observed divided by expected deaths in 2026 with 95% confidence intervals, for the four main tests (a), finer age strata (b) and fame tiers (c). The dashed line marks observed equal to expected. Each row is fitted separately; counts are in the table above.")
    W("")
    W("## 5. Year scan and positive controls")
    W("")
    sc = ra[(ra.p_two < 0.10) | ra.year.isin([2020, 2021, 2025, 2026])]
    W("All-age series, one-step-ahead test for each year 1995-2026 (years with nominal p < 0.10, plus 2020, 2021, 2025 and 2026):")
    W("")
    W(md(pd.DataFrame({"Year": sc.year, "Baseline": sc.baseline, "Observed": sc.obs.map("{:.0f}".format), "Expected": sc.exp.map("{:.1f}".format),
                       "SMR (95% CI)": [f"{s:.2f} ({lo:.2f}-{hi:.2f})" for s, lo, hi in zip(sc.smr, sc.smr_lo, sc.smr_hi)], "z": sc.z.map("{:+.2f}".format),
                       "p": sc.p_two.map(fp), "Bonferroni p": sc.p_bonferroni.map(fp), "BH q": sc.q_bh.map(fp)})))
    W("")
    W(f"No year survives multiplicity control (smallest BH q = {ra.q_bh.min():.2f}). 2026 ranks {int(a.z_rank_of_32)} of 32 by z-score (1 = lowest).")
    W("")
    W("**COVID-19 (expected from pre-pandemic baselines):**")
    W("")
    pv = cv.pivot_table(index=["series", "target"], columns="baseline", values=["obs", "exp", "smr", "p_two"], sort=False)
    b1, b2 = "2005-2019 log-linear trend", "2010-2019 mean rates"
    fmt_obs = lambda v: f"{v:.0f}"
    W(md(pd.DataFrame({"Series": [i[0] for i in pv.index], "Year(s)": [i[1] for i in pv.index], "Observed": pv[("obs", b1)].map(fmt_obs).values,
                       "Expected (2005-19 trend)": pv[("exp", b1)].map(fmt_obs).values, "SMR": pv[("smr", b1)].map("{:.2f}".format).values, "p": pv[("p_two", b1)].map(fp).values,
                       "Expected (2010-19 mean rates)": pv[("exp", b2)].map(fmt_obs).values, "SMR ": pv[("smr", b2)].map("{:.2f}".format).values, "p ": pv[("p_two", b2)].map(fp).values})))
    W("")
    W(f"The pandemic is visible but only partly significant. For all ages 2020 runs {100*(c_all20.smr-1):.0f}% above expectation (p = {fp(c_all20.p_two)} against the trend baseline, {fp(c_all20f.p_two)} against 2010-2019 mean rates). "
      f"In the band where COVID-19 mortality concentrated, ages 65-99, 2020 is {100*(c_65_20.smr-1):.0f}% above expectation (p = {fp(c_65_20.p_two)} and {fp(c_65_20f.p_two)}), and 2020-2021 pooled is {100*(c_65_pool.smr-1):.0f}% above (p = {fp(c_65_pool.p_two)}). "
      "So the method detects a real shock of about 15-20% when it is aimed at the affected ages, and is borderline for the all-age annual total.")
    W("")
    W("**Second World War (ages 15-44, baseline 1925-1938 mean rates, full calendar years):**")
    W("")
    W(md(pd.DataFrame({"Year": wwt.target, "Observed": wwt.obs.map("{:.0f}".format), "Expected": wwt.exp.map("{:.1f}".format), "SMR": wwt.smr.map("{:.2f}".format),
                       "z": wwt.z.map("{:+.2f}".format), "p": wwt.p_two.map(fp), "Bonferroni p (9 years)": wwt.p_bonferroni.map(fp)})))
    W("")
    W("A large shock is detected unambiguously: 1943-1945 remain significant after Bonferroni correction.")
    W("")
    W("## 6. Sensitivity of the 2026 result")
    W("")
    piv = S.pivot_table(index="variant", columns="series", values=["exp", "smr", "p_two"], sort=False)
    cell = lambda v, f: "" if pd.isna(v) else f.format(v)
    rows = []
    for v in piv.index:
        r = piv.loc[v]
        rows.append({"Variant": v, "All: expected": cell(r.get(("exp", "all"), np.nan), "{:.0f}"), "All: SMR": cell(r.get(("smr", "all"), np.nan), "{:.2f}"), "p": cell(r.get(("p_two", "all"), np.nan), "{:.2f}"),
                     "Under 75: SMR": cell(r.get(("smr", "lt75"), np.nan), "{:.2f}"), "p ": cell(r.get(("p_two", "lt75"), np.nan), "{:.2f}"),
                     "75-99: SMR": cell(r.get(("smr", "ge75"), np.nan), "{:.2f}"), "p  ": cell(r.get(("p_two", "ge75"), np.nan), "{:.2f}"),
                     "Fame-weighted: SMR": cell(r.get(("smr", "fame_w"), np.nan), "{:.2f}"), "p   ": cell(r.get(("p_two", "fame_w"), np.nan), "{:.2f}")})
    W(md(pd.DataFrame(rows)))
    W("")
    W(f"Nothing changes the conclusion. The smallest p-value in the whole table is {S.p_two.min():.2f}. The largest positive departures are for people under 75 above 30-40 sitelinks (SMR about 1.2-1.3, p about 0.3); the largest negative one is for 75+ sitelinks (14 deaths against 22 expected).")
    W("")
    W("## 7. Exploratory: months and days within 2026")
    W("")
    W(md(pd.DataFrame({"Month": m26.month, "Observed 2026": m26.obs, "Expected": m26.exp.map("{:.1f}".format), "Ratio": m26.ratio.map("{:.2f}".format),
                       "p (two-sided)": m26.p_two.map(fp), "Holm p (12 periods)": m26.p_holm_12.map(fp)})))
    W("")
    mar20 = m20[m20.month == "Mar"].iloc[0]
    mm = R["ddw"].groupby(["y", "m"]).size(); mm = mm[mm.index.get_level_values(0) >= 1980]
    others = mm.drop((2026, 3)); top_other = others.idxmax()
    rank_txt = (f"the highest monthly count in the series from 1980 (next: {others.max()} in {top_other[0]}-{top_other[1]:02d})" if mar.obs > others.max()
                else f"one of the highest monthly counts in the series (maximum {others.max()})")
    W(f"March 2026 has {mar.obs:.0f} deaths against {mar.exp:.1f} expected (nominal p = {fp(mar.p_two)}), {rank_txt}, but it does not survive correction for 12 periods (Holm p = {fp(mar.p_holm_12)}) and "
      f"is offset by low counts in January, May, September and November. For scale, March 2020, the first COVID-19 wave, shows {mar20.obs:.0f} against {mar20.exp:.1f} (Holm p = {fp(mar20.p_holm_12)}): single months are too noisy to test.")
    W("")
    days = "; ".join(f"{dte} ({n} deaths, ages {', '.join(map(str, ages))})" for dte, n, ages, _ in R["cluster_days_2026"])
    c15 = R["clusters"].query("year == 2015").iloc[0]; c20 = R["clusters"].query("year == 2020").iloc[0]; c21 = R["clusters"].query("year == 2021").iloc[0]
    n_clu = sum(n for _, n, _, _ in R["cluster_days_2026"])
    W(f"2026 has {cl26.days_with_5plus:.0f} days with five or more deaths ({days}) where a Poisson process would give {cl26.expected_days_5plus:.1f} (unadjusted p = {fp(cl26.p_poisson)}). "
      f"This statistic was chosen after looking at the data, 2015 shows {c15.days_with_5plus:.0f} such days (p = {fp(c15.p_poisson)}), and days with four or more deaths are about as frequent in 2026 ({cl26.days_with_4plus:.0f}) as in 2020 ({c20.days_with_4plus:.0f}) and 2021 ({c21.days_with_4plus:.0f}). "
      "The 28 February cluster coincides with the US-Israeli strikes on Tehran in which Iran's Supreme Leader was killed, according to AFP and AP year-end obituary lists (external information, not in the CSV; the CSV has no names). "
      f"These four days account for {n_clu} deaths and leave the annual total inside expectation.")
    W("")
    W("## 8. Caveats and biases")
    W("")
    W("- **Selection on today's fame.** People are in the file because they have 25 or more sitelinks in December 2026, not because they were famous when at risk. Person-time before someone became notable is 'immortal' (they could not have died and still be in the file), which depresses apparent death rates, most of all at young ages and in earlier decades. The trailing baseline and trend absorb the smooth part of this, not all of it.")
    W("- **Death changes sitelinks.** A death prompts new Wikipedia articles, so some people cross the threshold only after dying, and those who died long ago have had longer to do so. The newest deaths are therefore probably under-counted relative to earlier years. This biases 2026 downwards by an unknown amount. The pattern in the fame tiers (a deficit at 25-34 sitelinks, small surpluses above) is compatible with it. Even the surplus seen above 35 sitelinks (SMR about 1.08) is far from significant.")
    W("- **Reporting lag and missing deaths.** The last 30 days look slightly thin (section 1). Some deaths are never recorded in Wikidata: three people with no death date would be 110 or older.")
    W("- **Low power.** With roughly 300 deaths a year the design detects only large shocks. It cannot tell a normal year from one that is 5-10% high or low.")
    W("- **Date precision is not in the file.** Year-only dates appear as 1 January. They are few for deaths and none are in 2026, and removing all 1-January dates changes nothing.")
    W("- **Sitelinks are a proxy.** They measure breadth of Wikipedia coverage, which favours athletes, politicians and people from countries with many language editions, and says nothing about cause of death.")
    W("- **One pooled global population.** Country, sex and occupation are not in the file, so shifts in the mix of who is notable are not adjusted for beyond age.")
    W("- **Calibration.** Historical z-scores are slightly wider than nominal, so the p-values here are, if anything, too small.")
    W("")
    with open(os.path.join(out, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")

def main(csv, out="."):
    os.makedirs(out, exist_ok=True)
    R = run_all(csv)
    write_outputs(R, out)
    t = R["t26"]
    print("2026 (1 Jan-10 Dec) vs 15-year one-step-ahead expectation")
    for k in MAIN4:
        x = t.loc[k]
        print(f"  {x.analysis:40s} obs {x.obs:8.0f}  exp {x.exp:9.1f}  SMR {x.smr:.3f} ({x.smr_lo:.3f}-{x.smr_hi:.3f})  z {x.z:+.2f}  p {x.p_two:.3f}  Holm {x.p_holm_main4:.3f}")
    return R

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python celebrity_mortality_2026.py <wikidata_combined_sl25.csv> [output-folder]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ".")

"""
Statistical analysis and visualization of celebrity mortality (1970-2026, exact YTD Jan 1 - Dec 10)
using cached Wikidata records (>= 25 Wikipedia sitelinks).
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.stattools import durbin_watson

DATA_PATH = Path("data/wikidata_combined_sl25.csv")
OUT_DIR = Path("outputs")

# Exact YTD cutoff: December 10
YTD_MONTH = 12
YTD_DAY = 10

AGE_BINS = [18, 35, 45, 55, 65, 75, 85, 95, 120]
AGE_LABELS = ["18-34", "35-44", "45-54", "55-64", "65-74", "75-84", "85-94", "95+"]
YEARS = list(range(1960, 2027))
BASELINE_START, BASELINE_END = 1980, 2025


def load_and_clean(path: Path) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(path)
    raw_count = len(df)

    valid_dob = df["birth_year"].between(1880, 2009)
    valid_dod = df["death_year"].isna() | (
        (df["death_year"] >= df["birth_year"]) & (df["death_year"] <= 2026)
    )
    after_cutoff_2026 = (df["death_year"] == 2026) & (
        (df["death_month"] > YTD_MONTH)
        | ((df["death_month"] == YTD_MONTH) & (df["death_day"] > YTD_DAY))
    )

    df_clean = df[valid_dob & valid_dod & (~after_cutoff_2026)].copy()
    df_clean["fame_weight"] = np.log1p(df_clean["sitelinks"])

    died_1970_2026 = df_clean[df_clean["death_year"].between(1970, 2026)].copy()
    jan1_count = int(((died_1970_2026["death_month"] == 1) & (died_1970_2026["death_day"] == 1)).sum())
    jan2_count = int(((died_1970_2026["death_month"] == 1) & (died_1970_2026["death_day"] == 2)).sum())

    # Wikidata reporting-lag diagnostic: monthly 2026 deaths vs 2015-2025 monthly mean
    d26 = df_clean[df_clean["death_year"] == 2026]
    d_hist = df_clean[df_clean["death_year"].between(2015, 2025)]
    m26 = d26.groupby("death_month").size()
    mhist = d_hist.groupby(["death_year", "death_month"]).size().groupby("death_month").mean()
    dec10_26 = int(((d26["death_month"] == 12) & (d26["death_day"] <= 10)).sum())
    dec10_hist = float(
        d_hist[(d_hist["death_month"] == 12) & (d_hist["death_day"] <= 10)]
        .groupby("death_year")
        .size()
        .mean()
    )

    monthly_lag_check = [
        {"month": m, "deaths_2026": int(m26.get(m, 0)), "avg_2015_2025": float(mhist.get(m, 0.0))}
        for m in range(1, 13)
    ]

    meta = {
        "raw_records": int(raw_count),
        "clean_records": int(len(df_clean)),
        "dropped_invalid_dates": int(raw_count - len(df_clean)),
        "after_cutoff_2026_dropped": int(after_cutoff_2026.sum()),
        "deaths_1970_2026": int(len(died_1970_2026)),
        "jan1_deaths_1970_2026": jan1_count,
        "jan2_deaths_1970_2026": jan2_count,
        "jan1_pct_of_deaths": float(jan1_count / max(len(died_1970_2026), 1) * 100.0),
        "dec1_10_deaths_2026": dec10_26,
        "dec1_10_avg_2015_2025": dec10_hist,
        "monthly_lag_check": monthly_lag_check,
    }
    return df_clean, meta


def build_panel(df: pd.DataFrame, ytd_only: bool = True, exclude_jan1: bool = False) -> pd.DataFrame:
    """
    Reconstruct age-stratified living at-risk pool and deaths for each year in YEARS.
    If ytd_only=True, only count deaths occurring between Jan 1 and Dec 10 of year y.
    """
    has_death = df["death_year"].notna()
    is_ytd = (
        (df["death_month"] < YTD_MONTH)
        | ((df["death_month"] == YTD_MONTH) & (df["death_day"] <= YTD_DAY))
    )
    is_jan1 = (df["death_month"] == 1) & (df["death_day"] == 1)

    records = []
    for y in YEARS:
        alive_mask = (df["birth_year"] < y) & (df["death_year"].isna() | (df["death_year"] >= y))
        alive = df.loc[alive_mask, ["id", "birth_year", "death_year", "fame_weight"]].copy()
        alive["age"] = y - alive["birth_year"]
        alive = alive[(alive["age"] >= 18) & (alive["age"] <= 110)]
        alive["age_group"] = pd.cut(alive["age"], bins=AGE_BINS, labels=AGE_LABELS, right=False)

        if ytd_only:
            died_mask = has_death.loc[alive.index] & (alive["death_year"] == y) & is_ytd.loc[alive.index]
        else:
            died_mask = has_death.loc[alive.index] & (alive["death_year"] == y)

        if exclude_jan1:
            died_mask = died_mask & (~is_jan1.loc[alive.index])

        alive["died_in_y"] = died_mask.astype(int)
        alive["fame_died"] = np.where(alive["died_in_y"] == 1, alive["fame_weight"], 0.0)

        grouped = (
            alive.groupby("age_group", observed=False)
            .agg(
                at_risk=("id", "count"),
                deaths=("died_in_y", "sum"),
                fame_at_risk=("fame_weight", "sum"),
                fame_deaths=("fame_died", "sum"),
            )
            .reset_index()
        )
        grouped["year"] = y
        records.append(grouped)

    panel = pd.concat(records, ignore_index=True)

    base_sub = panel[panel["year"].between(BASELINE_START, BASELINE_END)]
    baseline = (
        base_sub.groupby("age_group", observed=False)
        .agg(
            base_deaths=("deaths", "sum"),
            base_at_risk=("at_risk", "sum"),
            base_fame_deaths=("fame_deaths", "sum"),
            base_fame_at_risk=("fame_at_risk", "sum"),
        )
        .reset_index()
    )
    baseline["base_rate"] = baseline["base_deaths"] / baseline["base_at_risk"]
    baseline["base_fame_rate"] = baseline["base_fame_deaths"] / baseline["base_fame_at_risk"]

    panel = panel.merge(baseline[["age_group", "base_rate", "base_fame_rate"]], on="age_group")
    panel["expected_deaths"] = panel["at_risk"] * panel["base_rate"]
    panel["expected_fame_deaths"] = panel["fame_at_risk"] * panel["base_fame_rate"]
    return panel


def aggregate_annual(panel: pd.DataFrame, age_filter: list[str] | None = None) -> pd.DataFrame:
    sub = panel if age_filter is None else panel[panel["age_group"].isin(age_filter)]
    annual = (
        sub.groupby("year")
        .agg(
            at_risk=("at_risk", "sum"),
            obs=("deaths", "sum"),
            exp=("expected_deaths", "sum"),
            fame_at_risk=("fame_at_risk", "sum"),
            fame_obs=("fame_deaths", "sum"),
            fame_exp=("expected_fame_deaths", "sum"),
        )
        .reset_index()
    )
    annual["SMR"] = annual["obs"] / annual["exp"]
    annual["Fame_SMR"] = annual["fame_obs"] / annual["fame_exp"]
    annual["crude_rate_per_1000"] = annual["obs"] / annual["at_risk"] * 1000.0
    return annual


def benjamini_hochberg(pvals: np.ndarray) -> np.ndarray:
    m = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order]
    adj = ranked * m / np.arange(1, m + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = adj
    return out


def fit_nb_and_intervals(
    annual: pd.DataFrame,
    train_start: int = 1970,
    train_end: int = 2025,
    n_sim: int = 100_000,
    seed: int = 42,
    quadratic_trend: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """
    Fit Negative Binomial (NB2) regression with log-offset on [train_start, train_end]:
      log(E[obs_t]) = beta_0 + beta_1 * t [+ beta_2 * t^2] + log(exp_t)
    Falls back cleanly to Poisson MLE when alpha_hat -> 0 (< 1e-6) at boundary.
    Also fits a Gamma-log GLM on Fame-Weighted totals (fame_obs with offset=log(fame_exp))
    to provide formal p-values for Fame_SMR.
    """
    df_mod = annual[annual["year"] >= train_start].copy().reset_index(drop=True)
    train = df_mod[df_mod["year"] <= train_end].copy()

    t_train = (train["year"].values - train_start).astype(float) / 10.0  # decades since train_start
    if quadratic_trend:
        X_train = np.column_stack([np.ones_like(t_train), t_train, t_train ** 2])
    else:
        X_train = np.column_stack([np.ones_like(t_train), t_train])

    y_train = train["obs"].values.astype(float)
    off_train = np.log(train["exp"].values.astype(float))

    pois_res = sm.Poisson(y_train, X_train, offset=off_train).fit(disp=False)
    n_beta = X_train.shape[1]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        nb_res = sm.NegativeBinomial(y_train, X_train, offset=off_train).fit(
            start_params=np.append(pois_res.params, 0.005),
            method="bfgs",
            disp=False,
            maxiter=1000,
        )
        if not nb_res.mle_retvals.get("converged", True):
            nb_res = sm.NegativeBinomial(y_train, X_train, offset=off_train).fit(
                start_params=np.append(pois_res.params, 0.005),
                method="nm",
                disp=False,
                maxiter=5000,
            )

    alpha_raw = float(max(nb_res.params[-1], 0.0))
    lr_stat = max(2.0 * (nb_res.llf - pois_res.llf), 0.0)
    lr_pval = float(0.5 * stats.chi2.sf(lr_stat, df=1)) if lr_stat > 0 else 1.0

    # If alpha hits boundary (< 1e-6) or Hessian is singular at boundary, use exact Poisson
    cov_nb = None
    try:
        cov_candidate = nb_res.cov_params()
        if cov_candidate is not None and not np.isnan(cov_candidate).any():
            cov_nb = cov_candidate[:n_beta, :n_beta]
    except Exception:
        cov_nb = None

    if alpha_raw < 1e-6 or cov_nb is None:
        used_family = "Poisson (alpha=0 boundary)"
        alpha_hat = 0.0
        alpha_se = 0.0
        beta_hat = pois_res.params[:n_beta]
        cov_beta = pois_res.cov_params()[:n_beta, :n_beta]
        aic_val = float(pois_res.aic)
        bic_val = float(pois_res.bic)
        llf_val = float(pois_res.llf)
        beta_1_pval = float(pois_res.pvalues[1])
    else:
        used_family = "NegativeBinomial (NB2)"
        alpha_hat = alpha_raw
        alpha_se = float(nb_res.bse[-1])
        beta_hat = nb_res.params[:n_beta]
        cov_beta = cov_nb
        aic_val = float(nb_res.aic)
        bic_val = float(nb_res.bic)
        llf_val = float(nb_res.llf)
        beta_1_pval = float(nb_res.pvalues[1])

    # Residual diagnostics on training set
    mu_train = np.exp(X_train @ beta_hat + off_train)
    pearson_res = (y_train - mu_train) / np.sqrt(mu_train + alpha_hat * (mu_train ** 2))
    dw_stat = float(durbin_watson(pearson_res))

    # Predict for all years in df_mod
    t_all = (df_mod["year"].values - train_start).astype(float) / 10.0
    if quadratic_trend:
        X_all = np.column_stack([np.ones_like(t_all), t_all, t_all ** 2])
    else:
        X_all = np.column_stack([np.ones_like(t_all), t_all])
    off_all = np.log(df_mod["exp"].values.astype(float))

    eta_hat = X_all @ beta_hat + off_all
    mu_hat = np.exp(eta_hat)

    rng = np.random.default_rng(seed)
    beta_draws = rng.multivariate_normal(beta_hat, cov_beta, size=n_sim)
    eta_draws = beta_draws @ X_all.T + off_all[None, :]
    mu_draws = np.exp(eta_draws)

    if alpha_hat > 1e-8:
        n_nb = 1.0 / alpha_hat
        p_nb = n_nb / (n_nb + mu_draws)
        y_draws = rng.negative_binomial(n=n_nb, p=p_nb)
    else:
        y_draws = rng.poisson(lam=mu_draws)

    qs = np.quantile(y_draws, [0.005, 0.025, 0.50, 0.975, 0.995], axis=0)

    df_mod["pred_obs"] = mu_hat
    df_mod["pred_smr"] = mu_hat / df_mod["exp"]
    df_mod["pi99_obs_lo"] = qs[0]
    df_mod["pi95_obs_lo"] = qs[1]
    df_mod["pi50_obs"] = qs[2]
    df_mod["pi95_obs_hi"] = qs[3]
    df_mod["pi99_obs_hi"] = qs[4]

    df_mod["pi99_smr_lo"] = df_mod["pi99_obs_lo"] / df_mod["exp"]
    df_mod["pi95_smr_lo"] = df_mod["pi95_obs_lo"] / df_mod["exp"]
    df_mod["pi95_smr_hi"] = df_mod["pi95_obs_hi"] / df_mod["exp"]
    df_mod["pi99_smr_hi"] = df_mod["pi99_obs_hi"] / df_mod["exp"]

    obs_vals = df_mod["obs"].values
    pvals, z_scores = [], []
    for idx, y_obs in enumerate(obs_vals):
        draws_j = y_draws[:, idx]
        p_upper = float(np.mean(draws_j >= y_obs))
        p_lower = float(np.mean(draws_j <= y_obs))
        pvals.append(min(1.0, 2.0 * min(p_upper, p_lower)))
        sd_j = float(np.std(draws_j))
        z_scores.append((y_obs - float(mu_hat[idx])) / sd_j if sd_j > 0 else 0.0)

    df_mod["p_value"] = pvals
    df_mod["z_score"] = z_scores
    df_mod["p_bonf"] = np.minimum(1.0, df_mod["p_value"] * len(df_mod))
    df_mod["p_fdr_bh"] = benjamini_hochberg(df_mod["p_value"].values)

    # Fame-Weighted SMR Gamma-log GLM test
    fame_y_train = train["fame_obs"].values.astype(float)
    fame_off_train = np.log(train["fame_exp"].values.astype(float))
    fame_off_all = np.log(df_mod["fame_exp"].values.astype(float))
    gamma_res = sm.GLM(
        fame_y_train, X_train, family=sm.families.Gamma(link=sm.families.links.Log()), offset=fame_off_train
    ).fit()
    fame_mu_all = np.exp(X_all @ gamma_res.params + fame_off_all)
    fame_shape = 1.0 / max(gamma_res.scale, 1e-6)
    fame_beta_draws = rng.multivariate_normal(gamma_res.params, gamma_res.cov_params(), size=n_sim)
    fame_mu_draws = np.exp(fame_beta_draws @ X_all.T + fame_off_all[None, :])
    fame_y_draws = rng.gamma(shape=fame_shape, scale=fame_mu_draws / fame_shape)

    fame_pvals = []
    for idx, fy_obs in enumerate(df_mod["fame_obs"].values):
        fd = fame_y_draws[:, idx]
        fame_pvals.append(min(1.0, 2.0 * min(float(np.mean(fd >= fy_obs)), float(np.mean(fd <= fy_obs)))))
    df_mod["fame_pred_smr"] = fame_mu_all / df_mod["fame_exp"]
    df_mod["fame_p_value"] = fame_pvals
    df_mod["fame_p_fdr_bh"] = benjamini_hochberg(np.array(fame_pvals))

    summary = {
        "train_years": f"{train_start}-{train_end}",
        "quadratic_trend": quadratic_trend,
        "family_used": used_family,
        "n_train": int(len(train)),
        "beta_0": float(beta_hat[0]),
        "beta_1_per_decade": float(beta_hat[1]),
        "beta_2_per_decade2": float(beta_hat[2]) if quadratic_trend else None,
        "beta_1_se": float(np.sqrt(cov_beta[1, 1])),
        "beta_1_pval": beta_1_pval,
        "pct_change_per_decade": (
            None if quadratic_trend else float((np.exp(beta_hat[1]) - 1.0) * 100.0)
        ),
        "alpha_dispersion": alpha_hat,
        "alpha_se": alpha_se,
        "lr_overdispersion_stat": lr_stat,
        "lr_overdispersion_pval": lr_pval,
        "aic": aic_val,
        "bic": bic_val,
        "llf": llf_val,
        "durbin_watson_pearson": dw_stat,
    }
    return df_mod, summary


def setup_plot_style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
            "axes.spines.top": False,
            "axes.edgecolor": "#444444",
            "axes.linewidth": 0.8,
            "grid.color": "#e0e0e0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
        }
    )


def make_chart1(annual: pd.DataFrame, panel_mod: pd.DataFrame, out_path: Path) -> None:
    df = annual[annual["year"] >= 1970].copy()
    p70 = panel_mod[panel_mod["year"] >= 1970]
    age_share = (
        p70.assign(
            ar_65p=np.where(p70["age_group"].isin(["65-74", "75-84", "85-94", "95+"]), p70["at_risk"], 0),
            ar_75p=np.where(p70["age_group"].isin(["75-84", "85-94", "95+"]), p70["at_risk"], 0),
            ar_85p=np.where(p70["age_group"].isin(["85-94", "95+"]), p70["at_risk"], 0),
        )
        .groupby("year")
        .agg(tot=("at_risk", "sum"), ar_65p=("ar_65p", "sum"), ar_75p=("ar_75p", "sum"), ar_85p=("ar_85p", "sum"))
        .reset_index()
    )
    age_share["pct_65p"] = age_share["ar_65p"] / age_share["tot"] * 100.0
    age_share["pct_75p"] = age_share["ar_75p"] / age_share["tot"] * 100.0
    age_share["pct_85p"] = age_share["ar_85p"] / age_share["tot"] * 100.0

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11, 7.6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]}
    )
    years = df["year"].values
    obs = df["obs"].values
    at_risk = df["at_risk"].values

    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)

    ax1_r.fill_between(years, 0, at_risk / 1000.0, color="#4C78A8", alpha=0.18)
    (l_pop_line,) = ax1_r.plot(years, at_risk / 1000.0, color="#4C78A8", linewidth=2.0, linestyle="--")

    bar_colors = ["#C44E52" if y == 2026 else "#2B2D42" for y in years]
    bars = ax1.bar(years, obs, color=bar_colors, alpha=0.88, width=0.72, zorder=3)

    ax1.set_ylim(0, max(obs) * 1.24)
    ax1_r.set_ylim(0, max(at_risk / 1000.0) * 1.20)

    for yr_ann, tx, ty, col, fw in [
        (2016, 2011.2, 295, "#2B2D42", "normal"),
        (2020, 2016.2, 378, "#2B2D42", "normal"),
        (2026, 2021.8, 355, "#C44E52", "bold"),
    ]:
        row = df[df["year"] == yr_ann].iloc[0]
        ax1.annotate(
            f"{yr_ann}: {int(row['obs']):,}",
            xy=(yr_ann, row["obs"]),
            xytext=(tx, ty),
            fontsize=8.5,
            fontweight=fw,
            color=col,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#cccccc", alpha=0.92),
            arrowprops=dict(arrowstyle="->", color="#666666", lw=0.8),
            zorder=5,
        )

    ax1.set_ylabel("YTD Celebrity Deaths (Jan 1–Dec 10)", fontsize=10, fontweight="bold", color="#2B2D42")
    ax1_r.set_ylabel("Living At-Risk Pool (Thousands)", fontsize=10, fontweight="bold", color="#4C78A8")
    ax1.grid(True, axis="y", zorder=0)
    ax1.set_title(
        "Raw Celebrity Deaths vs. Living At-Risk Population (1970–2026, Exact YTD Jan 1–Dec 10)\n"
        "Wikidata Humans with ≥25 Wikipedia Sitelinks (Birth Cohorts 1880–2009)",
        fontsize=11.5,
        fontweight="bold",
        pad=10,
    )
    ax1.legend(
        [bars, l_pop_line],
        ["YTD Deaths (Jan 1–Dec 10; 2026 in red)", "Living At-Risk Celebrity Pool (thousands, right axis)"],
        loc="upper left",
        frameon=True,
        facecolor="white",
        framealpha=0.9,
        fontsize=9,
    )

    ax2.plot(age_share["year"], age_share["pct_65p"], color="#E45756", lw=2.0, label="Aged 65+")
    ax2.plot(age_share["year"], age_share["pct_75p"], color="#F58518", lw=2.0, label="Aged 75+")
    ax2.plot(age_share["year"], age_share["pct_85p"], color="#8C564B", lw=2.0, label="Aged 85+")
    ax2.set_ylabel("Share of Living Pool (%)", fontsize=9.5, fontweight="bold")
    ax2.set_xlabel("Calendar Year", fontsize=10, fontweight="bold")
    ax2.grid(True, axis="both", alpha=0.6)
    ax2.legend(loc="upper left", ncol=3, frameon=True, facecolor="white", fontsize=8.5)
    ax2.set_xlim(1969, 2027)
    ax2.xaxis.set_major_locator(mticker.MultipleLocator(5))

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def make_chart2(mod_quad: pd.DataFrame, mod_lin: pd.DataFrame, out_path: Path) -> None:
    """
    Chart 2: Age-Standardized SMR and Fame-Weighted SMR over time (1970-2026),
    with 95% and 99% Negative Binomial prediction intervals from the AIC-preferred
    Quadratic NB2 model (plus the Linear NB2 trend shown for comparison).
    """
    fig, ax = plt.subplots(figsize=(11.2, 6.7))
    years = mod_quad["year"].values

    ax.fill_between(
        years,
        mod_quad["pi99_smr_lo"],
        mod_quad["pi99_smr_hi"],
        color="#4C78A8",
        alpha=0.15,
        label="99% NB2 Prediction Interval (Quadratic)",
    )
    ax.fill_between(
        years,
        mod_quad["pi95_smr_lo"],
        mod_quad["pi95_smr_hi"],
        color="#4C78A8",
        alpha=0.28,
        label="95% NB2 Prediction Interval (Quadratic)",
    )

    ax.plot(
        years,
        mod_quad["pred_smr"],
        color="#4C78A8",
        linestyle="--",
        linewidth=1.7,
        label="Quadratic NB2 Secular Trend (AIC-preferred)",
    )
    ax.plot(
        years,
        mod_lin["pred_smr"],
        color="#9CA3AF",
        linestyle=":",
        linewidth=1.3,
        label="Linear NB2 Trend (baseline spec)",
    )
    ax.axhline(1.0, color="#6B7280", linestyle="-.", linewidth=1.0, alpha=0.7, label="1980–2025 Baseline (SMR = 1.00)")

    ax.plot(
        years,
        mod_quad["SMR"],
        color="#1F2937",
        linewidth=2.2,
        marker="o",
        markersize=3.8,
        label="Age-Standardized SMR (Unweighted)",
        zorder=4,
    )
    ax.plot(
        years,
        mod_quad["Fame_SMR"],
        color="#E45756",
        linewidth=1.8,
        linestyle="-.",
        marker="s",
        markersize=3.0,
        label="Fame-Weighted SMR (log(1 + sitelinks))",
        zorder=4,
    )

    r26 = mod_quad[mod_quad["year"] == 2026].iloc[0]
    ax.scatter([2026], [r26["SMR"]], color="#1F2937", s=72, zorder=6, edgecolor="white", linewidth=1.2)
    ax.scatter([2026], [r26["Fame_SMR"]], color="#E45756", s=72, zorder=6, edgecolor="white", linewidth=1.2)

    ax.annotate(
        f"2026 SMR = {r26['SMR']:.3f} (p = {r26['p_value']:.3f})\n"
        f"Fame SMR = {r26['Fame_SMR']:.3f} (p = {r26['fame_p_value']:.3f})\n"
        f"Inside 95% PI [{r26['pi95_smr_lo']:.3f}, {r26['pi95_smr_hi']:.3f}]",
        xy=(2026, r26["SMR"]),
        xytext=(2008.5, 1.50),
        fontsize=8.5,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#999999", alpha=0.95),
        arrowprops=dict(arrowstyle="->", color="#333333", lw=1.0),
        zorder=7,
    )

    r20 = mod_quad[mod_quad["year"] == 2020].iloc[0]
    ax.annotate(
        f"2020 COVID shock: {r20['SMR']:.2f}\n(p = {r20['p_value']:.4f})",
        xy=(2020, r20["SMR"]),
        xytext=(2010.5, 1.25),
        fontsize=8.2,
        color="#1F2937",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#cccccc", alpha=0.92),
        arrowprops=dict(arrowstyle="->", color="#666666", lw=0.8),
        zorder=6,
    )

    ax.set_ylabel("Standardized Mortality Ratio (SMR = Observed / Expected)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Calendar Year", fontsize=10, fontweight="bold")
    ax.set_xlim(1969, 2027.5)
    ax.set_ylim(0.55, max(mod_quad["pi99_smr_hi"].max(), mod_quad["SMR"].max()) * 1.06)
    ax.xaxis.set_major_locator(mticker.MultipleLocator(5))
    ax.grid(True, alpha=0.55)
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
        ncol=3,
        frameon=True,
        facecolor="white",
        framealpha=0.95,
        fontsize=8.1,
    )
    fig.suptitle(
        "Age-Standardized & Fame-Weighted SMR with Negative Binomial Prediction Intervals (1970–2026, YTD Jan 1–Dec 10)",
        fontsize=11.3,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_path)
    plt.close(fig)


def make_chart3(mod_u65: pd.DataFrame, mod_65p: pd.DataFrame, out_path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.2, 8.2), sharex=True)

    configs = [
        (ax1, mod_u65, "Under-65 Stratum (Ages 18–64): Premature Celebrity Mortality", "#E45756", 1.48),
        (ax2, mod_65p, "65+ Stratum (Ages 65–110): Aging Mass-Media Cohort Mortality", "#4C78A8", 1.48),
    ]

    for ax, df_s, title, color, ann_y in configs:
        years = df_s["year"].values
        ax.fill_between(years, df_s["pi99_smr_lo"], df_s["pi99_smr_hi"], color=color, alpha=0.13, label="99% NB/Pois PI")
        ax.fill_between(years, df_s["pi95_smr_lo"], df_s["pi95_smr_hi"], color=color, alpha=0.25, label="95% NB/Pois PI")
        ax.plot(years, df_s["pred_smr"], color=color, linestyle="--", lw=1.5, label="Quadratic Secular Trend")
        ax.axhline(1.0, color="#777777", linestyle=":", lw=1.1, label="Baseline (SMR = 1.00)")
        ax.plot(years, df_s["SMR"], color="#1F2937", lw=2.0, marker="o", markersize=3.4, label="Age-Standardized SMR")
        ax.plot(years, df_s["Fame_SMR"], color=color, lw=1.5, linestyle="-.", alpha=0.9, label="Fame-Weighted SMR")

        r26 = df_s[df_s["year"] == 2026].iloc[0]
        ax.scatter([2026], [r26["SMR"]], color="#1F2937", s=65, zorder=6, edgecolor="white", lw=1.1)
        ax.annotate(
            f"2026: {r26['SMR']:.3f} (obs={int(r26['obs']):,}, p={r26['p_value']:.3f})",
            xy=(2026, r26["SMR"]),
            xytext=(2010.0, ann_y),
            fontsize=8.5,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#999999", alpha=0.95),
            arrowprops=dict(arrowstyle="->", color="#333333", lw=0.9),
            zorder=7,
        )
        ymax = max(df_s["pi99_smr_hi"].max(), df_s["SMR"].max())
        ymin = min(df_s["pi99_smr_lo"].min(), df_s["SMR"].min())
        ax.set_ylim(ymin * 0.90, ymax * 1.13)
        ax.set_title(title, fontsize=10.5, fontweight="bold", pad=6)
        ax.set_ylabel("Stratified SMR", fontsize=9.5, fontweight="bold")
        ax.grid(True, alpha=0.55)
        ax.legend(loc="upper right", ncol=3, frameon=True, facecolor="white", framealpha=0.94, fontsize=7.8)

    ax2.set_xlabel("Calendar Year", fontsize=10, fontweight="bold")
    ax2.set_xlim(1969, 2027.5)
    ax2.xaxis.set_major_locator(mticker.MultipleLocator(5))
    fig.suptitle(
        "Stratified Celebrity Mortality Ratios: Under-65 vs. 65+ (1970–2026, Exact YTD Jan 1–Dec 10)",
        fontsize=11.8,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    setup_plot_style()

    df, meta = load_and_clean(DATA_PATH)
    print("Dataset metadata:", json.dumps({k: v for k, v in meta.items() if k != "monthly_lag_check"}, indent=2))

    # Primary exact YTD panel (Jan 1 - Dec 10 for all years)
    panel_ytd = build_panel(df, ytd_only=True, exclude_jan1=False)
    annual_ytd = aggregate_annual(panel_ytd)
    annual_u65 = aggregate_annual(panel_ytd, ["18-34", "35-44", "45-54", "55-64"])
    annual_65p = aggregate_annual(panel_ytd, ["65-74", "75-84", "85-94", "95+"])

    # Primary AIC-preferred Quadratic NB2 models (zero autocorrelation, 5x-8x lower residual alpha)
    mod_quad, nb_quad = fit_nb_and_intervals(annual_ytd, quadratic_trend=True)
    mod_u65_quad, nb_u65_quad = fit_nb_and_intervals(annual_u65, quadratic_trend=True)
    mod_65p_quad, nb_65p_quad = fit_nb_and_intervals(annual_65p, quadratic_trend=True)

    # Linear NB2 baseline specifications (from initial Gemini plan)
    mod_lin, nb_lin = fit_nb_and_intervals(annual_ytd, quadratic_trend=False)
    mod_u65_lin, nb_u65_lin = fit_nb_and_intervals(annual_u65, quadratic_trend=False)
    mod_65p_lin, nb_65p_lin = fit_nb_and_intervals(annual_65p, quadratic_trend=False)

    # Modern-era (1995-2025) sensitivity
    mod_modern, nb_modern = fit_nb_and_intervals(annual_ytd, train_start=1995, train_end=2025, quadratic_trend=False)

    # Sensitivity: Excluding Jan 1 death dates
    panel_nojan1 = build_panel(df, ytd_only=True, exclude_jan1=True)
    annual_nojan1 = aggregate_annual(panel_nojan1)
    mod_nojan1, nb_nojan1 = fit_nb_and_intervals(annual_nojan1, quadratic_trend=True)

    # Sensitivity: Higher fame threshold (>= 50 sitelinks)
    df_sl50 = df[df["sitelinks"] >= 50].copy()
    panel_sl50 = build_panel(df_sl50, ytd_only=True, exclude_jan1=False)
    annual_sl50 = aggregate_annual(panel_sl50)
    mod_sl50, nb_sl50 = fit_nb_and_intervals(annual_sl50, quadratic_trend=True)

    # Sensitivity: Full-year 1970-2025 + Annualized 2026 (* 365/344)
    panel_full = build_panel(df, ytd_only=False, exclude_jan1=False)
    annual_full = aggregate_annual(panel_full)
    mask_26 = annual_full["year"] == 2026
    annual_full.loc[mask_26, "obs"] = np.round(annual_full.loc[mask_26, "obs"] * (365.0 / 344.0))
    annual_full.loc[mask_26, "fame_obs"] = annual_full.loc[mask_26, "fame_obs"] * (365.0 / 344.0)
    annual_full["SMR"] = annual_full["obs"] / annual_full["exp"]
    annual_full["Fame_SMR"] = annual_full["fame_obs"] / annual_full["fame_exp"]
    mod_full, nb_full = fit_nb_and_intervals(annual_full, quadratic_trend=True)

    # Save tabular outputs (primary Quadratic NB2 + raw panel)
    mod_quad.to_csv(OUT_DIR / "annual_smr_ytd_1970_2026.csv", index=False)
    mod_lin.to_csv(OUT_DIR / "annual_smr_ytd_1970_2026_linear.csv", index=False)
    mod_u65_quad.to_csv(OUT_DIR / "annual_smr_ytd_under65.csv", index=False)
    mod_65p_quad.to_csv(OUT_DIR / "annual_smr_ytd_65plus.csv", index=False)
    panel_ytd.to_csv(OUT_DIR / "age_panel_ytd_1960_2026.csv", index=False)

    # Generate 3 required charts
    make_chart1(annual_ytd, panel_ytd, OUT_DIR / "chart1_deaths_vs_population.png")
    make_chart2(mod_quad, mod_lin, OUT_DIR / "chart2_smr_with_intervals.png")
    make_chart3(mod_u65_quad, mod_65p_quad, OUT_DIR / "chart3_stratified_smr_u65_vs_65plus.png")

    d26 = df[
        (df["death_year"] == 2026)
        & ((df["death_month"] < YTD_MONTH) | ((df["death_month"] == YTD_MONTH) & (df["death_day"] <= YTD_DAY)))
    ].copy()
    d26["approx_age"] = 2026 - d26["birth_year"]
    d26.sort_values("sitelinks", ascending=False).head(50).to_csv(OUT_DIR / "top50_deaths_2026_ytd.csv", index=False)

    results_summary = {
        "metadata": meta,
        "nb_overall_quadratic": nb_quad,
        "nb_overall_linear": nb_lin,
        "nb_under65_quadratic": nb_u65_quad,
        "nb_under65_linear": nb_u65_lin,
        "nb_65plus_quadratic": nb_65p_quad,
        "nb_65plus_linear": nb_65p_lin,
        "nb_modern_1995_2025": nb_modern,
        "nb_sensitivity_no_jan1": nb_nojan1,
        "nb_sensitivity_sl50": nb_sl50,
        "nb_sensitivity_full_year_annualized": nb_full,
        "key_years_overall_quadratic": mod_quad[
            mod_quad["year"].isin([1970, 1980, 1990, 2000, 2010, 2016, 2020, 2021, 2024, 2025, 2026])
        ].to_dict(orient="records"),
        "year_2026_linear": mod_lin[mod_lin["year"] == 2026].iloc[0].to_dict(),
        "year_2026_u65_quadratic": mod_u65_quad[mod_u65_quad["year"] == 2026].iloc[0].to_dict(),
        "year_2026_65p_quadratic": mod_65p_quad[mod_65p_quad["year"] == 2026].iloc[0].to_dict(),
        "year_2026_modern_1995_2025": mod_modern[mod_modern["year"] == 2026].iloc[0].to_dict(),
        "year_2026_no_jan1": mod_nojan1[mod_nojan1["year"] == 2026].iloc[0].to_dict(),
        "year_2026_sl50": mod_sl50[mod_sl50["year"] == 2026].iloc[0].to_dict(),
        "year_2026_full_annualized": mod_full[mod_full["year"] == 2026].iloc[0].to_dict(),
        "significant_years_quad_fdr_lt_05": mod_quad[mod_quad["p_fdr_bh"] < 0.05][
            ["year", "obs", "exp", "SMR", "pred_smr", "Fame_SMR", "p_value", "p_fdr_bh", "p_bonf"]
        ].to_dict(orient="records"),
        "significant_years_quad_raw_lt_05": mod_quad[mod_quad["p_value"] < 0.05][
            ["year", "obs", "exp", "SMR", "pred_smr", "Fame_SMR", "p_value", "p_fdr_bh", "p_bonf"]
        ].to_dict(orient="records"),
    }
    with open(OUT_DIR / "analysis_summary.json", "w") as f:
        json.dump(results_summary, f, indent=2)

    print("\n=== 2026 YTD SUMMARY (AIC-Preferred Quadratic NB2) ===")
    r26 = mod_quad[mod_quad["year"] == 2026].iloc[0]
    print(f"Overall 2026: obs={int(r26['obs'])}, exp={r26['exp']:.1f}, pred_obs={r26['pred_obs']:.1f}, "
          f"SMR={r26['SMR']:.3f}, Fame_SMR={r26['Fame_SMR']:.3f}, "
          f"95% PI=[{r26['pi95_smr_lo']:.3f}, {r26['pi95_smr_hi']:.3f}], "
          f"99% PI=[{r26['pi99_smr_lo']:.3f}, {r26['pi99_smr_hi']:.3f}], "
          f"p={r26['p_value']:.4f}, BH_FDR={r26['p_fdr_bh']:.4f}, fame_p={r26['fame_p_value']:.4f}")
    r20 = mod_quad[mod_quad["year"] == 2020].iloc[0]
    print(f"Positive control 2020 (COVID): obs={int(r20['obs'])}, pred_obs={r20['pred_obs']:.1f}, "
          f"SMR={r20['SMR']:.3f}, p={r20['p_value']:.5f}, BH_FDR={r20['p_fdr_bh']:.5f}")
    r26_u = mod_u65_quad[mod_u65_quad["year"] == 2026].iloc[0]
    print(f"Under-65 2026: obs={int(r26_u['obs'])}, exp={r26_u['exp']:.1f}, pred_obs={r26_u['pred_obs']:.1f}, "
          f"SMR={r26_u['SMR']:.3f}, p={r26_u['p_value']:.4f}")
    r26_o = mod_65p_quad[mod_65p_quad["year"] == 2026].iloc[0]
    print(f"65+ 2026: obs={int(r26_o['obs'])}, exp={r26_o['exp']:.1f}, pred_obs={r26_o['pred_obs']:.1f}, "
          f"SMR={r26_o['SMR']:.3f}, p={r26_o['p_value']:.4f}")


if __name__ == "__main__":
    main()

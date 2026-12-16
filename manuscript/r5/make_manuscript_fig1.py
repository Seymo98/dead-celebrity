"""Regenerate the revised neutral-title Figure 1 from a v2.0 checkout.

Usage:
    python make_manuscript_fig1.py [/path/to/dead-celebrity-v2.0]
"""
import argparse
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "checkout",
        nargs="?",
        type=Path,
        default=here.parents[1],
        help="Path to the dead-celebrity v2.0 checkout (defaults to repository root).",
    )
    checkout = parser.parse_args().checkout.resolve()

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(checkout))
    import analyze_mortality as v2

    v2.set_plot_style()
    pool_df = pd.read_csv(checkout / "outputs" / "v2_at_risk_pool_1970_2026.csv")
    forecasts_df = pd.read_csv(checkout / "outputs" / "v2_annual_forecasts_2000_2026.csv")

    c_obs = "#333333"
    c_exp = "#0072B2"
    c_2026 = "#D55E00"

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10.5, 7.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.15]}
    )
    yrs_p = pool_df["year"].values
    ax1.axvspan(1970, 1979.5, color="#f0f0f0", alpha=0.9, zorder=0)
    ax1.plot(
        yrs_p,
        pool_df["person_years_18_99"],
        color=c_exp,
        lw=2.0,
        label="Realized person-years at risk (ages 18-99, 1 Jan-10 Dec)",
    )
    ax1.scatter(
        [2026],
        [pool_df.loc[pool_df["year"] == 2026, "person_years_18_99"].iloc[0]],
        color=c_2026,
        s=55,
        zorder=5,
    )
    ax1.set_ylabel("Person-years (18-99)")
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}"))
    ax1.set_title("A. Living At-Risk Pool (Frozen 10 Dec 2026 Extract, Birth Years 1880-2009)")
    ax1.text(
        1974.8,
        pool_df["person_years_18_99"].max() * 0.87,
        "1970-79 partial 1880+\nage 90+ support",
        fontsize=7.5,
        ha="center",
        color="#555555",
    )
    ax1.legend(loc="upper left")

    who_df = forecasts_df.loc[forecasts_df["rule"] == "WHO July COVID-19 (primary)"].sort_values("year")
    who_hist = who_df.loc[who_df["year"] <= 2025]
    who_26 = who_df.loc[who_df["year"] == 2026].iloc[0]

    ax2.axvspan(1970, 1979.5, color="#f0f0f0", alpha=0.9, zorder=0)
    ax2.plot(yrs_p, pool_df["deaths_18_99"], color=c_obs, lw=1.6, label="Recorded deaths (ages 18-99, 1 Jan-10 Dec)")
    ax2.plot(
        who_hist["year"],
        who_hist["exp"],
        color=c_exp,
        ls="--",
        lw=1.6,
        label="WHO July COVID-19 rule expected (1-step-ahead 2000-2025)",
    )
    ax2.fill_between(
        who_hist["year"],
        who_hist["pi_lo"],
        who_hist["pi_hi"],
        color=c_exp,
        alpha=0.14,
        label="95% Student-t (df=9) count PI (2000-2025)",
    )
    ax2.errorbar(
        [2026],
        [who_26["exp"]],
        yerr=[[who_26["exp"] - who_26["pi_lo"]], [who_26["pi_hi"] - who_26["exp"]]],
        fmt="D",
        color=c_exp,
        ms=5.5,
        capsize=4,
        label=f"2026 expected: {who_26['exp']:.1f} (95% PI {who_26['pi_lo']:.0f}-{who_26['pi_hi']:.0f})",
    )
    ax2.scatter(
        [2026],
        [who_26["obs"]],
        color=c_2026,
        s=70,
        zorder=6,
        label=f"2026 observed: {int(who_26['obs'])} (p = {who_26['p_two']:.3f})",
    )
    d2020 = int(pool_df.loc[pool_df["year"] == 2020, "deaths_18_99"].iloc[0])
    ax2.annotate(
        f"2020 COVID-19 ({d2020})",
        xy=(2020, d2020),
        xytext=(2011.5, d2020 + 22),
        arrowprops={"arrowstyle": "->", "color": "#444", "lw": 0.9},
        fontsize=8,
    )
    ax2.set_ylabel("Recorded deaths (1 Jan-10 Dec)")
    ax2.set_xlabel("Calendar year")
    ax2.set_title("B. Recorded Deaths vs. Retrospective One-Year WHO July Expected Counts (18-99)")
    ax2.legend(loc="upper left", ncol=1)
    fig.suptitle("Recorded deaths and person-years at risk, 1970-2026", fontsize=11.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    out_path = here / "chart1_deaths_vs_population.png"
    fig.savefig(out_path)
    plt.close(fig)
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()

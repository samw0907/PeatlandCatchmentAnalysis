# src/06_prioritise.py
"""Restoration priority ranking of catchment units (decisions D7a-D7c).

Weighted additive index over three groups of indicators, each scaled 0-1 (min-max after
clipping at the 5th/95th percentile across units):
- Need: drained share of mire; NDVI excess on drained mire (Stage 5); open-mire dryness
  (minus the moisture anomaly; low confidence, weight 0 in the scenarios).
- Feasibility: nutrient-poor share of drained mire; share of drained mire that is still
  mire vegetation (not turvekangas).
- Benefit: drained mire area; lake position (traced down the unit chain: 1 if the first
  lake >= 10 ha is Lestijarvi, partial credit if another lake comes first and buffers,
  0 for the outlet unit below the lake; D7d); near-natural mire area in the unit.
Units with no drained mire score 0 on need and feasibility. Scenarios from config (main:
equal group weights). Sensitivity: indicator weights drawn uniformly over the simplex
(Dirichlet(1)); per unit the median rank and the share of runs in the top 10%.
Outputs: data/stats/unit_priority.gpkg and .csv, outputs/figures/priority.png.
"""
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

from utils import load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MIRE = ["korpi", "rame", "neva", "turvekangas"]
INDICATORS = {  # name: group
    "drained_share": "need",
    "ndvi_excess": "need",
    "dryness_open": "need",
    "poor_share": "feasibility",
    "not_turvekangas_share": "feasibility",
    "drained_mire_km2": "benefit",
    "lake_first": "benefit",
    "near_natural_mire_km2": "benefit",
}
GROUP_COLOURS = {"need": "#c0504d", "feasibility": "#4f81bd", "benefit": "#9bbb59"}


def lake_position(units, main_lake, via_other):
    """1 if the first lake >= 10 ha reached down the unit chain is the main lake,
    via_other if another lake comes first, 0 below the main lake (outlet unit).
    units.first_lake is per hop (0 = flows into the next unit without a lake)."""
    u = units.set_index("unit_id")

    def trace(i):
        seen = set()
        while i and i not in seen:
            seen.add(i)
            if u.at[i, "first_lake"]:
                return int(u.at[i, "first_lake"])
            i = int(u.at[i, "downstream_id"])
        return 0

    first = {i: trace(i) for i in u.index}
    return {i: 1.0 if f == main_lake else (via_other if f else 0.0) for i, f in first.items()}


def raw_indicators(cfg):
    sdir = path(cfg, "stats_dir")
    units = gpd.read_file(path(cfg, "catchment_dir") / "units.gpkg")
    lakes = gpd.read_file(path(cfg, "catchment_dir") / "lakes.gpkg")
    main_lake = int(lakes.loc[lakes.is_main, "lake_id"].iloc[0])
    lu = pd.read_csv(sdir / "unit_stats.csv")
    s2 = pd.read_csv(sdir / "unit_s2.csv")
    d = units[["unit_id", "geometry"]].merge(lu, on="unit_id").merge(
        s2, on="unit_id")
    dr_pct = d[[f"drained_{g}_pct" for g in MIRE]].sum(axis=1)
    has_dr = dr_pct > 0
    raw = pd.DataFrame(index=d.index)
    raw["drained_share"] = d.drained_share_of_mire_pct
    raw["ndvi_excess"] = d.ndvi_excess_drained
    raw["dryness_open"] = -d.moist_anom_open
    raw["poor_share"] = (d.drained_poor_pct / dr_pct).where(has_dr)
    raw["not_turvekangas_share"] = (dr_pct - d.drained_turvekangas_pct).div(dr_pct).where(has_dr)
    raw["drained_mire_km2"] = d.land_km2 * dr_pct / 100
    raw["lake_first"] = d.unit_id.map(
        lake_position(units, main_lake, cfg["prioritise"]["via_other_lake_credit"]))
    raw["near_natural_mire_km2"] = d.near_natural_mire_km2
    return d, raw, has_dr


def scale(raw, has_dr, clip_pct):
    x = pd.DataFrame(index=raw.index)
    for c in raw:
        v = raw[c]
        if c == "lake_first":
            x[c] = v
            continue
        lo, hi = np.nanpercentile(v, clip_pct)
        x[c] = ((v.clip(lo, hi) - lo) / (hi - lo)) if hi > lo else 0.0
    # Missing moisture (no open mire) is neutral; no drained mire -> nothing to restore.
    x["dryness_open"] = x["dryness_open"].fillna(x["dryness_open"].median())
    for c, g in INDICATORS.items():
        if g in ("need", "feasibility"):
            x.loc[~has_dr, c] = 0.0
    return x.fillna(0.0)


def indicator_weights(scn, moisture_weight):
    w = {}
    for g in ("need", "feasibility", "benefit"):
        names = [c for c, gg in INDICATORS.items() if gg == g]
        if g == "need":
            names = [c for c in names if c != "dryness_open"]
        within = scn.get("within", {}) if g == "benefit" else {}
        for c in names:
            w[c] = scn[g] * within.get(c, 1 / len(names))
    w["dryness_open"] = moisture_weight
    total = sum(w.values())
    return pd.Series({c: w[c] / total for c in INDICATORS})


def rank(score):
    return score.rank(ascending=False, method="min").astype(int)


def figure(cfg, d, x, w_main, out, top_n):
    fig = plt.figure(figsize=(16, 12))
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 1.1])
    lakes = gpd.read_file(path(cfg, "catchment_dir") / "lakes.gpkg")
    top = d[d.rank_main <= top_n]
    for k, (col, title, cmap) in enumerate([
            ("score_main", "Priority score (equal group weights)", "YlOrRd"),
            ("p_top10", "Share of 10,000 random weightings in top 10%", "Purples")]):
        ax = fig.add_subplot(gs[k, 0])
        d.plot(column=col, ax=ax, cmap=cmap, legend=True, edgecolor="#666666",
               linewidth=0.3, legend_kwds={"shrink": 0.6})
        lakes.plot(ax=ax, color="#2b5d9b", linewidth=0)
        top.boundary.plot(ax=ax, color="black", linewidth=1.4)
        for _, r in top.iterrows():
            p = r.geometry.representative_point()
            ax.annotate(str(r.rank_main), (p.x, p.y), ha="center", va="center", fontsize=7,
                        fontweight="bold")
        ax.set_title(title + f"; top {top_n} outlined, labelled by rank", fontsize=11)
        ax.set_axis_off()
    ax = fig.add_subplot(gs[:, 1])
    t = d.nsmallest(25, "rank_main").iloc[::-1]
    left = np.zeros(len(t))
    for g, colr in GROUP_COLOURS.items():
        cols = [c for c, gg in INDICATORS.items() if gg == g]
        contrib = (x.loc[t.index, cols] * w_main[cols]).sum(axis=1).values
        ax.barh(range(len(t)), contrib, left=left, color=colr, label=g)
        left += contrib
    for i, (_, r) in enumerate(t.iterrows()):
        ax.text(left[i] + 0.005, i, f"top10 in {r.p_top10:.0%} of runs", va="center",
                fontsize=8)
    ax.set_yticks(range(len(t)))
    ax.set_yticklabels([f"#{r.rank_main}  unit {r.unit_id}" for _, r in t.iterrows()],
                       fontsize=8)
    ax.set_xlim(0, left.max() * 1.35)
    ax.set_xlabel("Score contribution by group")
    ax.set_title("Top 25 units: what drives the score", fontsize=11)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def main():
    cfg = load_config()
    pc = cfg["prioritise"]
    d, raw, has_dr = raw_indicators(cfg)
    x = scale(raw, has_dr, pc["clip_pct"])
    n = len(d)
    top_n = int(round(pc["top_share"] * n))
    print(f"Units: {n}, with drained mire: {has_dr.sum()}, top {top_n} = top "
          f"{pc['top_share']:.0%}")

    weights = {}
    for name, scn in pc["scenarios"].items():
        w = indicator_weights(scn, pc["moisture_weight"])
        weights[name] = w
        d[f"score_{name}"] = (x * w).sum(axis=1)
        d[f"rank_{name}"] = rank(d[f"score_{name}"])
    main_name = pc["main_scenario"]
    d["score_main"], d["rank_main"] = d[f"score_{main_name}"], d[f"rank_{main_name}"]
    print("Indicator weights by scenario:")
    print(pd.DataFrame(weights).round(3).to_string())

    rng = np.random.default_rng(pc["seed"])
    W = rng.dirichlet(np.ones(len(INDICATORS)), pc["monte_carlo_runs"])
    S = x[list(INDICATORS)].values @ W.T
    R = (-S).argsort(axis=0).argsort(axis=0) + 1
    d["mc_median_rank"] = np.median(R, axis=1)
    d["p_top10"] = (R <= top_n).mean(axis=1)

    for c in x:
        d[f"x_{c}"] = x[c]
        d[f"raw_{c}"] = raw[c]
    print("Spearman rank correlation between scenarios and Monte Carlo median rank:")
    rc = [c for c in d.columns if c.startswith("rank_") and c != "rank_main"] + ["mc_median_rank"]
    print(d[rc].corr(method="spearman").round(2).to_string())

    cols = ["unit_id", "kind", "area_km2", "rank_main", "score_main", "rank_need_first",
            "rank_water_protection", "mc_median_rank", "p_top10", "raw_drained_share",
            "raw_ndvi_excess", "raw_poor_share", "raw_not_turvekangas_share",
            "raw_drained_mire_km2", "raw_lake_first", "raw_near_natural_mire_km2"]
    top = d.nsmallest(top_n, "rank_main")[cols]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(f"Top {top_n} (main scenario):")
        print(top.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    robust = d[d.p_top10 >= 0.5].sort_values("p_top10", ascending=False)
    print(f"Units in the top {top_n} in >= 50% of random weightings: {len(robust)}: "
          f"{robust.unit_id.tolist()}")
    in_all = d[(d.rank_main <= top_n) & (d.rank_need_first <= top_n)
               & (d.rank_water_protection <= top_n)]
    print(f"Units in the top {top_n} under all three scenarios: {in_all.unit_id.tolist()}")

    sdir = path(cfg, "stats_dir")
    out = d.sort_values("rank_main")
    out.to_file(sdir / "unit_priority.gpkg", driver="GPKG")
    out.drop(columns="geometry").to_csv(sdir / "unit_priority.csv", index=False)
    figdir = path(cfg, "outputs") / "figures"
    figure(cfg, d, x, weights[main_name], figdir / "priority.png", top_n)
    print(f"figure: {figdir / 'priority.png'}")


if __name__ == "__main__":
    main()

# src/04_landuse_stats.py
"""Land use, peatland and drainage statistics per catchment unit.

Sources (see planning/DECISIONS.md D4, D4b):
- GTK/Luke Peatland site types of Finland 1.0/2023 (10 m): site type + drained/undrained,
  grouped into mire group (korpi / rame / neva-letto / turvekangas / peat field) and
  fertility (rich / medium / poor).
- CORINE Land Cover 2018 FI (20 m): general land use (national zip downloaded and clipped
  to the AOI on first run).
- NLS narrow watercourses (< 2 m): ditch density, m per ha of land.
- GTK mire naturalness classification polygons: area-weighted naturalness class (0-5)
  and drainage %.

All shares are % of the unit's land area (NLS lake and pond cells excluded). Rasters are
resampled to the 2 m unit grid by nearest neighbour; the 10 m and 20 m grids nest exactly.
Outputs: data/stats/unit_stats.gpkg and .csv, data/raw/gtk/mire_naturalness.gpkg,
outputs/figures/unit_landuse.png.
"""
import time

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.windows import from_bounds

from utils import FERTILITY, GROUPS, ROOT, load_config, on_grid, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CORINE = {  # CORINE level-4 codes -> land use group
    "built": lambda c: c // 1000 == 1 and c // 10 != 131,
    "extraction": lambda c: c // 10 == 131,
    "agriculture": lambda c: c // 1000 == 2,
    "forest_mineral": lambda c: c in (3111, 3121, 3123, 3131, 3133),
    "forest_peat": lambda c: c in (3112, 3122, 3132),
    "transitional_mineral": lambda c: c in (3241, 3242, 3244, 3246),
    "transitional_peat": lambda c: c == 3243,
    "open_other": lambda c: c // 100 in (32, 33) and c // 10 != 324,
    "marsh": lambda c: c // 10 == 411,
    "peatbog": lambda c: c == 4121,
    "peat_production": lambda c: c == 4122,
    "water": lambda c: c // 1000 == 5,
}


def counts_by_unit(units, land, values, n_units, n_values):
    idx = units[land].astype(np.int64) * n_values + values[land].astype(np.int64)
    return np.bincount(idx, minlength=(n_units + 1) * n_values).reshape(n_units + 1, n_values)


def fetch_naturalness(url, bbox, out_path):
    feats, offset = [], 0
    while True:
        r = requests.get(url + "/query", params={
            "geometry": ",".join(map(str, bbox)), "geometryType": "esriGeometryEnvelope",
            "inSR": 3067, "outSR": 3067, "spatialRel": "esriSpatialRelIntersects",
            "outFields": "*", "returnGeometry": "true", "resultOffset": offset,
            "resultRecordCount": 500, "f": "geojson"}, timeout=180)
        r.raise_for_status()
        page = r.json().get("features", [])
        feats += page
        if len(page) < 500:
            break
        offset += 500
    g = gpd.GeoDataFrame.from_features(feats, crs=3067)
    g.to_file(out_path)
    print(f"Mire naturalness polygons: {len(g)}")
    return g


def fetch_corine(cfg):
    """Download the national CORINE 2018 zip (273 MB), clip to the AOI bbox, write the class
    table, delete the zip. Skipped when the clipped files exist."""
    lu = cfg["landuse"]
    out, cls_out = ROOT / lu["corine"], ROOT / lu["corine_classes"]
    if out.exists() and cls_out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    zp = out.parent / "clc2018_fi20m.zip"
    if not zp.exists():
        print("Downloading CORINE 2018 national zip (273 MB)", flush=True)
        with requests.get(lu["corine_url"], stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(zp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    with rasterio.open(f"/vsizip/{zp.as_posix()}/Clc2018_FI20m.tif") as src:
        win = from_bounds(*cfg["aoi"]["bbox"], transform=src.transform)
        win = win.round_offsets().round_lengths()
        a = src.read(1, window=win)
        profile = dict(driver="GTiff", dtype="uint8", count=1, width=a.shape[1],
                       height=a.shape[0], crs="EPSG:3067", nodata=src.nodata,
                       transform=src.window_transform(win), tiled=True, blockxsize=512,
                       blockysize=512, compress="deflate")
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(a, 1)
    gpd.read_file(f"/vsizip/{zp.as_posix()}/Clc2018_FI20m.tif.vat.dbf").drop(
        columns="geometry", errors="ignore").to_csv(cls_out, index=False)
    zp.unlink()


def main():
    t0 = time.time()
    cfg = load_config()
    fetch_corine(cfg)
    lu = cfg["landuse"]
    cdir = path(cfg, "catchment_dir")
    sdir = path(cfg, "stats_dir")
    figdir = path(cfg, "outputs") / "figures"
    figdir.mkdir(exist_ok=True)

    with rasterio.open(cdir / "units.tif") as s:
        units = s.read(1)
        T, shape, bounds = s.transform, s.shape, s.bounds
    with rasterio.open(path(cfg, "flow_dir") / "lake_mask.tif") as s:
        water = s.read(1, window=from_bounds(*bounds, transform=s.transform)) == 1
    land = (units > 0) & ~water
    gdf = gpd.read_file(cdir / "units.gpkg").sort_values("unit_id").reset_index(drop=True)
    n = int(units.max())
    land_px = np.bincount(units[land], minlength=n + 1).astype(float)
    land_px[land_px == 0] = np.nan

    # GTK peatland site types
    dr = on_grid(ROOT / lu["gtk_drained"], T, shape, "uint16")
    und = on_grid(ROOT / lu["gtk_undrained"], T, shape, "uint16")
    both = (dr > 0) & (und > 0) & land
    print(f"GTK: {both.sum()} cells coded both drained and undrained (drained code used)")
    cls = np.where(dr > 0, dr, und)
    del dr, und, both
    cnt = counts_by_unit(units, land, cls, n, 4000)
    del cls
    pct = lambda c: 100 * c[1:] / land_px[1:, None] if c.ndim == 2 else 100 * c[1:] / land_px[1:]  # noqa: E731
    stats = pd.DataFrame({"unit_id": np.arange(1, n + 1), "land_km2": land_px[1:] * 4 / 1e6})
    for status, base in (("undrained", 2000), ("drained", 3000)):
        for grp, codes in GROUPS.items():
            if grp == "mineral":
                continue
            stats[f"{status}_{grp}_pct"] = pct(cnt[:, [base + c for c in codes]].sum(1))
        for fert, codes in FERTILITY.items():
            stats[f"{status}_{fert}_pct"] = pct(cnt[:, [base + c for c in codes]].sum(1))
    mire_codes = [c for g in ("korpi", "rame", "neva", "turvekangas") for c in GROUPS[g]]
    und_mire = cnt[:, [2000 + c for c in mire_codes]].sum(1)
    dr_peat = cnt[:, [3000 + c for c in mire_codes]].sum(1)
    fields = cnt[:, [b + c for b in (2000, 3000) for c in GROUPS["peatfield"]]].sum(1)
    stats["peat_pct"] = pct(und_mire + dr_peat + fields)
    stats["undrained_mire_pct"] = pct(und_mire)
    stats["drained_peat_pct"] = pct(dr_peat)
    stats["peat_field_pct"] = pct(fields)
    with np.errstate(invalid="ignore", divide="ignore"):
        stats["drained_share_of_mire_pct"] = 100 * dr_peat[1:] / (dr_peat[1:] + und_mire[1:])
    print(f"GTK done: {(time.time() - t0) / 60:.1f} min", flush=True)

    # CORINE 2018
    clc_cls = pd.read_csv(ROOT / lu["corine_classes"])
    clc = on_grid(ROOT / lu["corine"], T, shape, "uint8")
    ccnt = counts_by_unit(units, land, clc, n, 256)
    del clc
    for name, test in CORINE.items():
        vals = [int(v) for v, l4 in zip(clc_cls.Value, clc_cls.LEVEL4) if test(int(l4))]
        stats[f"clc_{name}_pct"] = pct(ccnt[:, vals].sum(1))
    print(f"CORINE done: {(time.time() - t0) / 60:.1f} min", flush=True)

    # Ditch density (NLS narrow watercourses)
    ug = gdf[["unit_id", "geometry"]]
    ditches = gpd.read_file(path(cfg, "nls_dir") / "streams.gpkg")
    ditches = ditches[ditches.kohdeluokka == lu["ditch_class"]]
    ditches = ditches[ditches.intersects(ug.union_all().envelope)]
    parts = gpd.overlay(ditches[["geometry"]], ug, how="intersection", keep_geom_type=True)
    dlen = parts.assign(m=parts.length).groupby("unit_id").m.sum()
    stats["ditch_m_per_ha"] = stats.unit_id.map(dlen).fillna(0) / (stats.land_km2 * 100)
    print(f"Ditch density done: {(time.time() - t0) / 60:.1f} min", flush=True)

    # GTK mire naturalness classification
    nat_path = ROOT / "data/raw/gtk/mire_naturalness.gpkg"
    nat = gpd.read_file(nat_path) if nat_path.exists() else fetch_naturalness(
        lu["naturalness_url"], cfg["aoi"]["bbox"], nat_path)
    nat = nat[["luonnontilaisuusluokka", "ojitusprosentti", "geometry"]]
    nat = nat.assign(geometry=nat.buffer(0))
    ov = gpd.overlay(nat, ug, how="intersection", keep_geom_type=True)
    ov["a"] = ov.area
    agg = ov.groupby("unit_id").apply(lambda d: pd.Series({
        "mire_poly_km2": d.a.sum() / 1e6,
        "naturalness_mean": np.average(d.luonnontilaisuusluokka, weights=d.a),
        "mire_poly_drained_pct": np.average(d.ojitusprosentti, weights=d.a),
        "near_natural_mire_km2": d.a[d.luonnontilaisuusluokka >= 3].sum() / 1e6,
    }), include_groups=False)
    stats = stats.merge(agg, left_on="unit_id", right_index=True, how="left")
    stats["mire_poly_km2"] = stats.mire_poly_km2.fillna(0)
    stats["near_natural_mire_km2"] = stats.near_natural_mire_km2.fillna(0)

    out = gdf.merge(stats, on="unit_id")
    num = out.select_dtypes("number").columns
    out[num] = out[num].round(4)
    out.to_file(sdir / "unit_stats.gpkg")
    out.drop(columns="geometry").to_csv(sdir / "unit_stats.csv", index=False)

    # Summary and cross-checks
    w = out.land_km2
    tot = lambda c: (out[c] * w).sum() / 100  # noqa: E731
    print(f"Units: {len(out)}, land {w.sum():.1f} km2")
    print(f"Catchment totals (km2): peat {tot('peat_pct'):.1f} = undrained mire "
          f"{tot('undrained_mire_pct'):.1f} + drained peat {tot('drained_peat_pct'):.1f} + "
          f"peat fields {tot('peat_field_pct'):.1f}; drained turvekangas "
          f"{tot('drained_turvekangas_pct'):.1f}")
    print(f"Drained share of mire (catchment): "
          f"{100 * tot('drained_peat_pct') / (tot('drained_peat_pct') + tot('undrained_mire_pct')):.1f}%")
    print("CORINE (km2): " + ", ".join(f"{k} {tot(f'clc_{k}_pct'):.1f}" for k in CORINE))
    print(f"Ditch density: catchment {(out.ditch_m_per_ha * w).sum() / w.sum():.1f} m/ha; "
          f"units median {out.ditch_m_per_ha.median():.1f}, max {out.ditch_m_per_ha.max():.1f}")
    clc_peat = out[["clc_forest_peat_pct", "clc_transitional_peat_pct", "clc_peatbog_pct",
                    "clc_peat_production_pct"]].sum(axis=1)
    m = out.mire_poly_km2 > 0.05
    print(f"Cross-checks (Pearson r across units): GTK peat % vs CORINE peat classes % "
          f"{np.corrcoef(out.peat_pct, clc_peat)[0, 1]:.2f}; GTK drained share of mire vs "
          f"naturalness-polygon drainage % {np.corrcoef(out.drained_share_of_mire_pct[m].fillna(0), out.mire_poly_drained_pct[m])[0, 1]:.2f} "
          f"(n={m.sum()}); GTK drained peat % vs ditch density "
          f"{np.corrcoef(out.drained_peat_pct, out.ditch_m_per_ha)[0, 1]:.2f}")

    lakes = gpd.read_file(cdir / "lakes.gpkg")
    fig, axes = plt.subplots(2, 2, figsize=(14, 15))
    panels = [("peat_pct", "Peat (% of land)", "YlOrBr", (0, 100)),
              ("drained_share_of_mire_pct", "Drained share of mire (%)", "Reds", (0, 100)),
              ("ditch_m_per_ha", "Ditch density (m/ha)", "Purples", (0, None)),
              ("naturalness_mean", "Mire naturalness class (0-5, area-weighted)", "Greens",
               (0, 5))]
    for ax, (col, title, cmap, (lo, hi)) in zip(axes.ravel(), panels):
        out.plot(ax=ax, column=col, cmap=cmap, vmin=lo, vmax=hi, legend=True,
                 edgecolor="white", linewidth=0.2,
                 missing_kwds={"color": "lightgrey", "label": "no mire polygons"},
                 legend_kwds={"shrink": 0.6})
        lakes.plot(ax=ax, color="#2b5d9b")
        ax.set_title(title)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(figdir / "unit_landuse.png", dpi=130)
    print(f"Done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()

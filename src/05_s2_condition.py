# src/05_s2_condition.py
"""Sentinel-2 peat condition per catchment unit.

Step 1: cloud-masked summer median composite in Google Earth Engine, downloaded in tiles.
- Sentinel-2 L2A (harmonised), 15 Jun - 31 Aug of 2021-2025; Cloud Score+ cs_cdf mask.
- NDVI = (B8 - B4) / (B8 + B4) and NDMI = (B8A - B11) / (B8A + B11), computed per image,
  then the per-pixel median. n_clear = number of clear acquisitions per pixel.
- Only MGRS tile 35VLL: the AOI lies where three tiles overlap, and using all of them
  would count each acquisition 2-3 times.
Output: data/s2/s2_composite.tif (10 m, aligned to the GTK grid, indices x 10000).

Step 2: condition relative to undrained mire of the same type (GTK mire pixels).
- NDVI excess = NDVI - median NDVI of undrained pixels of the same mire group: positive =
  greener / more wooded than intact mire, the typical response to drainage. Reference:
  neva -> undrained neva, rame -> undrained rame, korpi and turvekangas -> pooled
  undrained treed mire (undrained korpi is rare here; turvekangas has no undrained form).
- NDMI is reported as a check only: medians by drainage status and mire group show it
  separates drained from undrained open mire but is dominated by canopy water under trees.
- Per unit: area-weighted means on the 2 m unit grid (exact upsampling, as Stage 4).
  Peat fields have no undrained reference and are left out.
Outputs: data/s2/ndvi_excess.tif, data/s2/class_medians.csv, data/stats/unit_s2.gpkg/.csv,
docs/figures/s2_condition.png.
"""
import io
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import ee
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.windows import Window, from_bounds

from utils import GROUPS, ROOT, load_config, on_grid, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

NODATA = -32768
BANDS = ["ndvi", "ndmi", "n_clear"]
MIRE = ["korpi", "rame", "neva", "turvekangas"]
TREED = ["korpi", "rame", "turvekangas"]
REFERENCE = {"neva": ["neva"], "rame": ["rame"], "korpi": TREED, "turvekangas": TREED}


def composite(cfg, region):
    s2 = cfg["s2"]
    y0, y1 = s2["years"]
    (m0, d0), (m1, d1) = [map(int, s.split("-")) for s in s2["season"]]
    date_filter = ee.Filter.Or(*[
        ee.Filter.date(f"{y}-{m0:02d}-{d0:02d}", ee.Date.fromYMD(y, m1, d1).advance(1, "day"))
        for y in range(y0, y1 + 1)
    ])
    col = (ee.ImageCollection(s2["collection"])
           .filterBounds(region)
           .filter(date_filter)
           .filter(ee.Filter.eq("MGRS_TILE", s2["mgrs_tile"]))
           .linkCollection(ee.ImageCollection(s2["cloud_score"]), ["cs_cdf"]))

    def indices(img):
        clear = img.select("cs_cdf").gte(s2["clear_threshold"])
        ndvi = img.normalizedDifference(["B8", "B4"]).rename("ndvi")
        ndmi = img.normalizedDifference(["B8A", "B11"]).rename("ndmi")
        return ndvi.addBands(ndmi).updateMask(clear)

    idx = col.map(indices)
    med = idx.median().multiply(10000).round()
    n = idx.select("ndvi").count().rename("n_clear")
    return med.addBands(n).toInt16().unmask(NODATA), col.size()


def fetch_tile(img, transform, x0, y0, w, h, out, retries=3):
    ct = [transform.a, 0, transform.c + x0 * transform.a,
          0, transform.e, transform.f + y0 * transform.e]
    for attempt in range(1, retries + 1):
        try:
            url = img.getDownloadURL({"crs": "EPSG:3067", "crs_transform": ct,
                                      "dimensions": f"{w}x{h}", "format": "GEO_TIFF"})
            resp = requests.get(url, timeout=900)
            resp.raise_for_status()
            with rasterio.open(io.BytesIO(resp.content)) as src:
                assert (src.count, src.height, src.width) == (len(BANDS), h, w)
            out.write_bytes(resp.content)
            return
        except Exception as e:
            if attempt == retries:
                raise
            print(f"  retry {out.name}: {str(e)[:100]}", flush=True)
            time.sleep(30)


def download(img, transform, width, height, out, tile_dir, tile=400, workers=6):
    """Tiled interactive download: the 5-year median exceeds per-request memory on
    large tiles. Tiles are cached in tile_dir so a rerun resumes."""
    tile_dir.mkdir(exist_ok=True)
    jobs = [(x0, y0, min(tile, width - x0), min(tile, height - y0),
             tile_dir / f"t_{y0:05d}_{x0:05d}.tif")
            for y0 in range(0, height, tile) for x0 in range(0, width, tile)]
    todo = [j for j in jobs if not j[4].exists()]
    print(f"tiles: {len(jobs)}, to fetch: {len(todo)}", flush=True)
    t = time.time()
    with ThreadPoolExecutor(workers) as pool:
        futures = [pool.submit(fetch_tile, img, transform, *j) for j in todo]
        for k, f in enumerate(as_completed(futures), 1):
            f.result()
            if k % 10 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)} tiles, {(time.time() - t) / 60:.1f} min", flush=True)
    profile = dict(driver="GTiff", dtype="int16", count=len(BANDS), width=width,
                   height=height, crs="EPSG:3067", transform=transform, nodata=NODATA,
                   compress="deflate", tiled=True, blockxsize=512, blockysize=512)
    with rasterio.open(out, "w", **profile) as dst:
        dst.descriptions = tuple(BANDS)
        for x0, y0, w, h, f in jobs:
            with rasterio.open(f) as src:
                dst.write(src.read(), window=Window(x0, y0, w, h))


def gtk_classes(cfg, transform, shape):
    lu = cfg["landuse"]
    dr = on_grid(ROOT / lu["gtk_drained"], transform, shape, "uint16")
    und = on_grid(ROOT / lu["gtk_undrained"], transform, shape, "uint16")
    return np.where(dr > 0, dr, und)


def group_masks(cls):
    """{(status, group): mask} for mire groups; status from the 2xxx / 3xxx code."""
    out = {}
    for status, base in (("undrained", 2000), ("drained", 3000)):
        for g in MIRE:
            out[(status, g)] = np.isin(cls, [base + c for c in GROUPS[g]])
    return out


def ndvi_excess(comp_path, cfg, out_path):
    with rasterio.open(comp_path) as src:
        ndvi = src.read(1).astype(np.float32) / 1e4
        ndmi = src.read(2).astype(np.float32) / 1e4
        valid = src.read(1) != NODATA
        T, shape, profile = src.transform, src.shape, src.profile
    masks = group_masks(gtk_classes(cfg, T, shape))
    excess = np.full(shape, np.nan, np.float32)
    for g in MIRE:
        ref = np.zeros(shape, bool)
        for r in REFERENCE[g]:
            ref |= masks[("undrained", r)]
        ref_median = float(np.median(ndvi[ref & valid]))
        for status in ("undrained", "drained"):
            m = masks[(status, g)] & valid
            excess[m] = ndvi[m] - ref_median
    rows = []
    for (status, g), m in masks.items():
        m = m & valid
        if m.sum() >= 100:
            rows.append(dict(status=status, group=g, km2=m.sum() / 1e4,
                             ndvi=np.median(ndvi[m]), ndmi=np.median(ndmi[m]),
                             ndvi_excess=np.median(excess[m])))
    by_class = pd.DataFrame(rows)
    print("Medians by drainage status and mire group:")
    print(by_class.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    profile.update(count=1, nodata=NODATA)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(np.where(np.isnan(excess), NODATA, np.round(excess * 1e4)).astype("int16"), 1)
        dst.descriptions = ("ndvi_excess",)
    return by_class, ndvi


def unit_stats(cfg, excess_path, comp_path):
    cdir = path(cfg, "catchment_dir")
    with rasterio.open(cdir / "units.tif") as s:
        units = s.read(1)
        T, shape, bounds = s.transform, s.shape, s.bounds
    with rasterio.open(path(cfg, "flow_dir") / "lake_mask.tif") as s:
        water = s.read(1, window=from_bounds(*bounds, transform=s.transform)) == 1
    land = (units > 0) & ~water
    n = int(units.max())
    masks = group_masks(gtk_classes(cfg, T, shape))
    u = units[land].astype(np.int64)
    px_km2 = T.a * T.a / 1e6
    stats = pd.DataFrame({"unit_id": np.arange(1, n + 1)})

    def mean_by_unit(vals, sel):
        ok = sel & ~np.isnan(vals)
        cnt = np.bincount(u[ok], minlength=n + 1)[1:]
        tot = np.bincount(u[ok], weights=vals[ok], minlength=n + 1)[1:]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(cnt > 0, tot / cnt, np.nan), cnt

    sel = {"": np.zeros(u.shape, bool), "_drained": np.zeros(u.shape, bool),
           "_undrained": np.zeros(u.shape, bool)}
    for (status, g), m in masks.items():
        ml = m[land]
        sel[""] |= ml
        sel["_" + status] |= ml
    del masks

    def band(p, i):
        a = on_grid(p, T, shape, "int16", band=i, fill=NODATA)[land]
        return np.where(a == NODATA, np.nan, a / 1e4).astype(np.float32)

    a = band(excess_path, 1)
    for suffix, sm in sel.items():
        stats["ndvi_excess" + suffix], cnt = mean_by_unit(a, sm)
        stats[f"s2_mire{suffix}_km2"] = cnt * px_km2
    stats["ndvi_mire"], _ = mean_by_unit(band(comp_path, 1), sel[""])
    stats["ndmi_mire"], _ = mean_by_unit(band(comp_path, 2), sel[""])
    lead = ["unit_id", "s2_mire_km2", "s2_mire_drained_km2", "s2_mire_undrained_km2"]
    return stats[lead + [c for c in stats.columns if c not in lead]]


def figure(cfg, ndvi, excess_path, gdf, by_class, out):
    lakes = gpd.read_file(path(cfg, "catchment_dir") / "lakes.gpkg")
    catch = gpd.read_file(path(cfg, "catchment_dir") / "catchment.gpkg")
    xmin, ymin, xmax, ymax = catch.total_bounds
    with rasterio.open(excess_path) as src:
        ex = src.read(1).astype(float)
        ext = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
    ex = np.where(ex == NODATA, np.nan, ex / 1e4)
    fig, axs = plt.subplots(2, 2, figsize=(13, 14))
    maps = [("Sentinel-2 NDVI, summer median 2021-2025", ndvi, "Greens", (0.3, 0.9)),
            ("NDVI excess over undrained mire of the same type (mire pixels)", ex,
             "PuOr_r", (-0.15, 0.15))]
    for ax, (title, data, cmap, (vmin, vmax)) in zip(axs.flat[:2], maps):
        im = ax.imshow(data, extent=ext, cmap=cmap, vmin=vmin, vmax=vmax,
                       interpolation="nearest")
        fig.colorbar(im, ax=ax, shrink=0.7)
        ax.set_title(title, fontsize=11)
    ax = axs.flat[2]
    gdf.plot(column="ndvi_excess", ax=ax, cmap="PuOr_r", vmin=-0.12, vmax=0.12, legend=True,
             edgecolor="#555555", linewidth=0.3, legend_kwds={"shrink": 0.7},
             missing_kwds={"color": "#dddddd"})
    ax.set_title("Unit mean NDVI excess over undrained mire", fontsize=11)
    for ax in axs.flat[:3]:
        lakes.plot(ax=ax, color="#2b5d9b", linewidth=0)
        catch.boundary.plot(ax=ax, color="black", linewidth=0.8)
        ax.set_xlim(xmin - 500, xmax + 500)
        ax.set_ylim(ymin - 500, ymax + 500)
        ax.set_axis_off()
    ax = axs.flat[3]
    groups = ["neva", "rame", "turvekangas"]
    x = np.arange(len(groups))
    for k, (status, colour) in enumerate((("undrained", "#4daf4a"), ("drained", "#ff7f00"))):
        v = [by_class.set_index(["status", "group"]).ndmi.get((status, g), np.nan)
             for g in groups]
        ax.bar(x + (k - 0.5) * 0.38, v, 0.38, color=colour, label=status)
    ax.set_xticks(x)
    ax.set_xticklabels(["neva (open)", "rame (pine bog)", "turvekangas\n(drained forest)"])
    ax.set_ylim(0.25, 0.40)
    ax.set_ylabel("Median NDMI")
    ax.legend()
    ax.set_title("NDMI: lower when drained on open mire, higher under canopy", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def main():
    cfg = load_config()
    xmin, ymin, xmax, ymax = cfg["aoi"]["bbox"]
    res = cfg["s2"]["scale_m"]
    width, height = int((xmax - xmin) / res), int((ymax - ymin) / res)
    transform = rasterio.transform.from_origin(xmin, ymax, res, res)

    out = path(cfg, "s2_dir") / "s2_composite.tif"
    if out.exists():
        print(f"exists, skipping download: {out}")
    else:
        ee.Initialize(project=cfg["s2"]["gee_project"])
        region = ee.Geometry.Rectangle([xmin, ymin, xmax, ymax], "EPSG:3067", False)
        img, n_scenes = composite(cfg, region)
        print(f"scenes in window: {n_scenes.getInfo()}")
        tmp = out.with_suffix(".part.tif")
        download(img, transform, width, height, tmp, out.parent / "tiles")
        tmp.replace(out)

    with rasterio.open(out) as src:
        for i, band in enumerate(BANDS, 1):
            a = src.read(i).astype(float)
            valid = a != NODATA
            a = a[valid] / (1 if band == "n_clear" else 10000)
            print(f"{band}: valid {valid.mean():.1%}, p5 {np.percentile(a, 5):.3f}, "
                  f"median {np.median(a):.3f}, p95 {np.percentile(a, 95):.3f}")

    excess_path = out.parent / "ndvi_excess.tif"
    by_class, ndvi = ndvi_excess(out, cfg, excess_path)
    by_class.to_csv(out.parent / "class_medians.csv", index=False)

    sdir = path(cfg, "stats_dir")
    stats = unit_stats(cfg, excess_path, out)
    gdf = gpd.read_file(path(cfg, "catchment_dir") / "units.gpkg")[["unit_id", "geometry"]]
    gdf = gdf.merge(stats, on="unit_id").sort_values("unit_id")
    gdf.to_file(sdir / "unit_s2.gpkg", driver="GPKG")
    stats.to_csv(sdir / "unit_s2.csv", index=False)
    print(f"Units: {len(stats)}, mire km2 {stats.s2_mire_km2.sum():.1f}")

    lu = pd.read_csv(sdir / "unit_stats.csv").merge(stats, on="unit_id")
    big = lu[lu.s2_mire_km2 >= 0.05]
    print(f"Cross-checks, units with >= 0.05 km2 mire (n={len(big)}), Pearson r:")
    for b in ("drained_share_of_mire_pct", "ditch_m_per_ha", "naturalness_mean"):
        ok = big[["ndvi_excess", b]].dropna()
        print(f"  ndvi_excess vs {b}: {ok.ndvi_excess.corr(ok[b]):.2f} (n={len(ok)})")

    fig_path = path(cfg, "figures") / "s2_condition.png"
    figure(cfg, ndvi, excess_path, gdf, by_class, fig_path)
    print(f"figure: {fig_path}")


if __name__ == "__main__":
    main()

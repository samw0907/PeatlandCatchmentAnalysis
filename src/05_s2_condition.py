# src/05_s2_condition.py
"""Sentinel-2 peat condition per catchment unit (decisions D6a, D6b).

Step 1: build a cloud-masked summer median composite in Google Earth Engine and download
it in tiles.
- Sentinel-2 L2A (harmonised), 15 Jun - 31 Aug of 2021-2025.
- Cloud Score+ cs_cdf >= threshold keeps a pixel (clouds, haze and shadows removed).
- Indices are computed per image, then the per-pixel median is taken:
  NDVI = (B8 - B4) / (B8 + B4), greenness, 10 m bands.
  NDMI = (B8A - B11) / (B8A + B11), moisture, 20 m bands.
- Only MGRS tile 35VLL is used: it covers the whole AOI on every pass, and the AOI lies
  where three tiles overlap, so using all tiles would count each acquisition 2-3 times.
- n_clear = number of clear acquisitions per pixel (quality check).
Output: data/s2/s2_composite.tif, 10 m grid aligned to the AOI bbox (and to the GTK
10 m grid), int16, indices scaled by 10000, nodata -32768.

Step 2: condition relative to intact mire (D6c, D6d), on GTK mire pixels (korpi, rame,
neva, turvekangas; peat fields have no undrained reference and are left out).
- Under trees NDMI mostly measures canopy water, so for each mire group a reference
  curve NDMI = f(NDVI) is built from undrained pixels of the bbox: median NDMI in narrow
  NDVI bins (width in config), linearly interpolated. Polynomials missed the binned
  medians by up to 0.04, as large as the signal. Moisture anomaly = NDMI - f(NDVI): negative = drier than intact mire of the
  same type and greenness. Outside the reference NDVI range the end values are used.
- NDVI excess = NDVI - median NDVI of the same undrained reference: positive = greener /
  more wooded than intact mire.
- Reference sets: neva -> undrained neva; rame -> undrained rame; korpi and turvekangas
  -> pooled undrained treed mire (undrained korpi is too rare here, and turvekangas has
  no intact form of its own).
- Per unit: area-weighted means on the 2 m unit grid (exact upsampling, as Stage 4).
  NDVI excess over all mire pixels (main indicator). Moisture anomaly only over open and
  sparse-canopy mire (NDVI < open_ndvi_max, D6e): under denser canopy drained and
  undrained mire do not differ (low-confidence indicator).
Outputs: data/s2/condition.tif (moist_anom, ndvi_excess, x10000), data/stats/unit_s2.gpkg
and .csv, outputs/figures/s2_condition.png.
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


def condition(cfg, comp_path, out_path):
    width = cfg["s2"]["ref_bin_width"]
    with rasterio.open(comp_path) as src:
        ndvi = src.read(1).astype(np.float32) / 1e4
        ndmi = src.read(2).astype(np.float32) / 1e4
        valid = src.read(1) != NODATA
        T, shape, profile = src.transform, src.shape, src.profile
    masks = group_masks(gtk_classes(cfg, T, shape))
    anom = np.full(shape, np.nan, np.float32)
    excess = np.full(shape, np.nan, np.float32)
    fits = []
    for g in MIRE:
        ref = np.zeros(shape, bool)
        for r in REFERENCE[g]:
            ref |= masks[("undrained", r)]
        ref &= valid
        x, y = ndvi[ref], ndmi[ref]
        lo, hi = np.percentile(x, [1, 99])
        keep = (x >= lo) & (x <= hi)
        edges = np.arange(lo, hi + width, width)
        b = np.digitize(x[keep], edges) - 1
        xs, ys = [], []
        for i in range(len(edges) - 1):
            sel = b == i
            if sel.sum() >= 200:
                xs.append(np.median(x[keep][sel]))
                ys.append(np.median(y[keep][sel]))
        curve = (np.array(xs), np.array(ys))
        r2 = 1 - np.var(y[keep] - np.interp(x[keep], *curve)) / np.var(y[keep])
        ref_ndvi = float(np.median(x))
        fits.append(dict(group=g, reference="+".join(REFERENCE[g]), n_px=int(ref.sum()),
                         ndvi_lo=lo, ndvi_hi=hi, n_bins=len(xs), r2=r2,
                         ref_ndvi_median=ref_ndvi))
        for status in ("undrained", "drained"):
            m = masks[(status, g)] & valid
            anom[m] = ndmi[m] - np.interp(ndvi[m], *curve)
            excess[m] = ndvi[m] - ref_ndvi
    fits = pd.DataFrame(fits)
    print("Reference fits NDMI = f(NDVI) on undrained pixels:")
    print(fits.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    rows = []
    for (status, g), m in masks.items():
        m = m & valid
        if m.sum() >= 100:
            rows.append(dict(status=status, group=g, km2=m.sum() / 1e4,
                             ndvi=np.median(ndvi[m]), ndmi=np.median(ndmi[m]),
                             moist_anom=np.median(anom[m]), ndvi_excess=np.median(excess[m])))
    by_class = pd.DataFrame(rows)
    print("Medians by class:")
    print(by_class.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    profile.update(count=2, nodata=NODATA)
    with rasterio.open(out_path, "w", **profile) as dst:
        for i, a in enumerate((anom, excess), 1):
            dst.write(np.where(np.isnan(a), NODATA, np.round(a * 1e4)).astype("int16"), i)
        dst.descriptions = ("moist_anom", "ndvi_excess")
    return fits, by_class, ndvi


def unit_stats(cfg, cond_path, comp_path):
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
    ndvi = on_grid(comp_path, T, shape, "int16", band=1, fill=NODATA)[land]
    ndvi = np.where(ndvi == NODATA, np.nan, ndvi / 1e4).astype(np.float32)
    is_open = ndvi < cfg["s2"]["open_ndvi_max"]
    a = on_grid(cond_path, T, shape, "int16", band=2, fill=NODATA)[land]
    a = np.where(a == NODATA, np.nan, a / 1e4).astype(np.float32)
    for suffix, sm in sel.items():
        stats["ndvi_excess" + suffix], cnt = mean_by_unit(a, sm)
        stats[f"s2_mire{suffix}_km2"] = cnt * px_km2
    a = on_grid(cond_path, T, shape, "int16", band=1, fill=NODATA)[land]
    a = np.where(a == NODATA, np.nan, a / 1e4).astype(np.float32)
    for suffix, sm in sel.items():
        stats["moist_anom_open" + suffix], cnt = mean_by_unit(a, sm & is_open)
        stats[f"s2_open_mire{suffix}_km2"] = cnt * px_km2
    stats["ndvi_mire"], _ = mean_by_unit(ndvi, sel[""])
    a = on_grid(comp_path, T, shape, "int16", band=2, fill=NODATA)[land]
    a = np.where(a == NODATA, np.nan, a / 1e4).astype(np.float32)
    stats["ndmi_mire"], _ = mean_by_unit(a, sel[""])
    lead = ["unit_id", "s2_mire_km2", "s2_mire_drained_km2", "s2_mire_undrained_km2"]
    return stats[lead + [c for c in stats.columns if c not in lead]]


def figure(cfg, ndvi, cond_path, gdf, out):
    lakes = gpd.read_file(path(cfg, "catchment_dir") / "lakes.gpkg")
    catch = gpd.read_file(path(cfg, "catchment_dir") / "catchment.gpkg")
    xmin, ymin, xmax, ymax = catch.total_bounds
    with rasterio.open(cond_path) as src:
        anom = src.read(1).astype(float)
        ext = [src.bounds.left, src.bounds.right, src.bounds.bottom, src.bounds.top]
    anom = np.where(anom == NODATA, np.nan, anom / 1e4)
    fig, axs = plt.subplots(2, 2, figsize=(13, 14))
    panels = [
        ("Sentinel-2 NDVI, summer median 2021-2025", "raster", ndvi, "Greens", (0.3, 0.9)),
        ("Moisture anomaly, mire pixels (NDMI vs intact reference)", "raster", anom,
         "RdBu", (-0.06, 0.06)),
        ("Unit moisture anomaly, open/sparse mire (negative = drier)", "units",
         "moist_anom_open", "RdBu",
         (-0.04, 0.04)),
        ("Unit mean NDVI excess over intact mire", "units", "ndvi_excess", "PuOr_r",
         (-0.12, 0.12)),
    ]
    for ax, (title, kind, data, cmap, (vmin, vmax)) in zip(axs.flat, panels):
        if kind == "raster":
            im = ax.imshow(data, extent=ext, cmap=cmap, vmin=vmin, vmax=vmax,
                           interpolation="nearest")
            fig.colorbar(im, ax=ax, shrink=0.7)
        else:
            gdf.plot(column=data, ax=ax, cmap=cmap, vmin=vmin, vmax=vmax, legend=True,
                     edgecolor="#555555", linewidth=0.3, legend_kwds={"shrink": 0.7},
                     missing_kwds={"color": "#dddddd"})
        lakes.plot(ax=ax, color="#2b5d9b", linewidth=0)
        catch.boundary.plot(ax=ax, color="black", linewidth=0.8)
        ax.set_xlim(xmin - 500, xmax + 500)
        ax.set_ylim(ymin - 500, ymax + 500)
        ax.set_title(title, fontsize=11)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def main():
    cfg = load_config()
    ee.Initialize(project=cfg["s2"]["gee_project"])
    xmin, ymin, xmax, ymax = cfg["aoi"]["bbox"]
    res = cfg["s2"]["scale_m"]
    width, height = int((xmax - xmin) / res), int((ymax - ymin) / res)
    transform = rasterio.transform.from_origin(xmin, ymax, res, res)
    region = ee.Geometry.Rectangle([xmin, ymin, xmax, ymax], "EPSG:3067", False)

    out = path(cfg, "s2_dir") / "s2_composite.tif"
    if out.exists():
        print(f"exists, skipping download: {out}")
    else:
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

    cond = out.parent / "condition.tif"
    fits, by_class, ndvi = condition(cfg, out, cond)
    sdir = path(cfg, "stats_dir")
    fits.to_csv(out.parent / "reference_fits.csv", index=False)
    by_class.to_csv(out.parent / "class_medians.csv", index=False)
    r = by_class.set_index(["status", "group"])["moist_anom"]
    print(f"Test (D6d): drained rame {r[('drained', 'rame')]:.4f} vs undrained rame "
          f"{r[('undrained', 'rame')]:.4f} -> "
          f"{'PASS' if r[('drained', 'rame')] < r[('undrained', 'rame')] else 'FAIL'}")

    stats = unit_stats(cfg, cond, out)
    gdf = gpd.read_file(path(cfg, "catchment_dir") / "units.gpkg")[["unit_id", "geometry"]]
    gdf = gdf.merge(stats, on="unit_id").sort_values("unit_id")
    gdf.to_file(sdir / "unit_s2.gpkg", driver="GPKG")
    stats.to_csv(sdir / "unit_s2.csv", index=False)
    print(f"Units: {len(stats)}, with mire pixels: {(stats.s2_mire_km2 > 0).sum()}, "
          f"mire km2 {stats.s2_mire_km2.sum():.1f}")

    lu = pd.read_csv(sdir / "unit_stats.csv").merge(stats, on="unit_id")
    print("Cross-checks, units with >= 0.05 km2 of the relevant mire, Pearson r:")
    for a, area in (("moist_anom_open", "s2_open_mire_km2"), ("ndvi_excess", "s2_mire_km2")):
        big = lu[lu[area] >= 0.05]
        for b in ("drained_share_of_mire_pct", "ditch_m_per_ha", "naturalness_mean"):
            ok = big[[a, b]].dropna()
            print(f"  {a} vs {b}: {ok[a].corr(ok[b]):.2f} (n={len(ok)})")

    figdir = path(cfg, "outputs") / "figures"
    figure(cfg, ndvi, cond, gdf, figdir / "s2_condition.png")
    print(f"figure: {figdir / 's2_condition.png'}")


if __name__ == "__main__":
    main()

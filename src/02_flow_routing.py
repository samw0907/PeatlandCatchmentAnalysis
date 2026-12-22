# src/02_flow_routing.py
"""Hydrological conditioning and D8 flow routing of the 2 m DEM.

Workflow (see planning/DECISIONS.md D2d-D2g for sources):
1. Fetch NLS Topographic Database lakes, narrow watercourses (streams, ditches) and roads.
2. Mask lakes to nodata (lakes are hydro-flattened; flat water slows breaching and
   carries no flow information).
3. Burn mapped streams across road embankments (culverts).
4. Least-cost breach, capped by max cost; expensive depressions are left for filling.
5. Put lakes back at their lowest shoreline level, fill remaining depressions with flat
   fixing, so flow passes through lakes to their outlets.
6. D8 pointer, D8 flow accumulation (upstream area, m2), streams at a fixed threshold.
7. Validation: upstream area at the SYKE lake outlet, agreement with mapped streams.

Steps whose output exists are skipped.
"""
import argparse
import os
import time

import geopandas as gpd
import matplotlib
import numpy as np
import rasterio
import requests
import whitebox
from dotenv import load_dotenv
from rasterio.features import rasterize
from scipy import ndimage

from utils import ROOT, load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

NODATA = -9999.0
EPSG = "http://www.opengis.net/def/crs/EPSG/0/3067"


class WbtLog:
    # WhiteboxTools can panic and still return 0, so collect its messages and check them.
    def __init__(self):
        self.lines = []

    def __call__(self, line):
        self.lines.append(line)

    def check(self):
        bad = [ln for ln in self.lines if "panicked" in ln or "Error" in ln]
        self.lines = []
        if bad:
            raise RuntimeError("WhiteboxTools failed: " + " | ".join(bad))


WBT_LOG = WbtLog()


def run_step(name, out, func):
    if out.exists():
        print(f"{name}: {out.name} exists, skipped", flush=True)
        return
    t = time.time()
    print(f"{name}: running", flush=True)
    func()
    WBT_LOG.check()
    if not out.exists():
        raise RuntimeError(f"{name} produced no output")
    print(f"{name}: done in {(time.time() - t) / 60:.1f} min", flush=True)


def read(p):
    with rasterio.open(p) as src:
        return src.read(1), src.profile.copy()


def write(p, arr, prof, **kw):
    prof = {**prof, "driver": "GTiff", "compress": "deflate", "tiled": True,
            "blockxsize": 512, "blockysize": 512, "BIGTIFF": "IF_SAFER", **kw}
    prof.pop("predictor", None)
    with rasterio.open(p, "w", **prof) as dst:
        dst.write(arr, 1)


def fetch_nls(cfg, collection, keep, gpkg_path, shp_path):
    load_dotenv(ROOT / ".env")
    key = os.getenv("NLS_API_KEY")
    if not key:
        raise RuntimeError("NLS_API_KEY not found in .env")
    url = f"{cfg['nls']['features_api']}/collections/{collection}/items"
    params = {"api-key": key, "bbox": ",".join(map(str, cfg["aoi"]["bbox"])),
              "bbox-crs": EPSG, "crs": EPSG, "limit": 1000, "f": "json"}
    feats = []
    while url:
        r = requests.get(url, params=params, timeout=180)
        if r.status_code != 200:
            raise RuntimeError(f"{collection} request failed: HTTP {r.status_code}")
        j = r.json()
        feats += j["features"]
        url = next((ln["href"] for ln in j.get("links", []) if ln.get("rel") == "next"), None)
        params = None if url and "api-key" in url else {"api-key": key}
    g = gpd.GeoDataFrame.from_features(feats, crs=3067)[keep + ["geometry"]]
    g.to_file(gpkg_path)
    if shp_path:
        g[["geometry"]].to_file(shp_path)  # WhiteboxTools reads shapefiles
    size = f"{g.area.sum() / 1e6:.1f} km2" if g.geom_type.iloc[0].endswith("Polygon") \
        else f"{g.length.sum() / 1e3:.0f} km"
    print(f"{collection}: {len(g)} features, {size}")


def mask_lakes(raw_path, lakes_path, mask_path, land_path):
    lakes = gpd.read_file(lakes_path)
    dem, prof = read(raw_path)
    mask = rasterize(((g, 1) for g in lakes.geometry), out_shape=dem.shape,
                     transform=prof["transform"], dtype="uint8")
    write(mask_path, mask, prof, dtype="uint8", nodata=None)
    dem[mask == 1] = NODATA
    write(land_path, dem, prof)
    print(f"Lake mask: {mask.mean() * 100:.1f}% of cells set to nodata")


def check_land_nodata(dem_path, mask_path):
    # Nodata inside the DEM acts as a drain hole for flow routing.
    dem, _ = read(dem_path)
    bad = dem == NODATA
    if mask_path is not None:
        mask, _ = read(mask_path)
        bad &= mask == 0
    if bad.any():
        raise RuntimeError(f"{dem_path.name}: {bad.sum()} unexpected nodata cells")


def flag_deep_cuts(raw_path, breached_path, threshold, out_path):
    raw, prof = read(raw_path)
    br, _ = read(breached_path)
    cut = np.where((raw == NODATA) | (br == NODATA), 0, raw - br).astype("float32")
    del raw, br
    labels, n = ndimage.label(cut > threshold, structure=np.ones((3, 3)))
    rows = []
    for i, sl in enumerate(ndimage.find_objects(labels), 1):
        sub = np.where(labels[sl] == i, cut[sl], 0)
        r0, c0 = np.unravel_index(np.argmax(sub), sub.shape)
        x, y = prof["transform"] * (sl[1].start + c0 + 0.5, sl[0].start + r0 + 0.5)
        rows.append(dict(max_cut_m=float(sub.max()), n_px=int((labels[sl] == i).sum()),
                         extent_m=2 * max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start),
                         x=x, y=y))
    gdf = gpd.GeoDataFrame(rows, geometry=gpd.points_from_xy([r["x"] for r in rows],
                                                             [r["y"] for r in rows]), crs=3067)
    gdf.sort_values("max_cut_m", ascending=False).to_file(out_path)
    lowered = cut > 0.001
    print(f"Burn + breach lowered {lowered.sum():,} px ({100 * lowered.mean():.2f}%); "
          f"{n} cut patches deeper than {threshold} m, deepest {cut.max():.2f} m")


def reinsert_lakes(breached_path, mask_path, out_path):
    dem, prof = read(breached_path)
    mask, _ = read(mask_path)
    lab, n = ndimage.label(mask == 1, structure=np.ones((3, 3)))
    # Shore ring: valid land cells next to a lake, labelled with that lake's id.
    ring = ndimage.grey_dilation(lab, size=(3, 3))
    ring[(lab > 0) | (dem == NODATA)] = 0
    level = ndimage.minimum(dem, ring, np.arange(1, n + 1))
    level = np.asarray(level, dtype="float32")
    level[~np.isfinite(level)] = NODATA
    lut = np.concatenate([[NODATA], level]).astype("float32")
    dem = np.where(lab > 0, lut[lab], dem)
    write(out_path, dem, prof)
    print(f"Lakes reinserted: {n} water bodies at their lowest shoreline level")


def extract_streams(acc_path, mask_path, threshold_m2, out_path):
    acc, prof = read(acc_path)
    mask, _ = read(mask_path)
    st = ((acc >= threshold_m2) & (mask == 0)).astype("uint8")
    write(out_path, st, prof, dtype="uint8", nodata=0)
    print(f"Streams: {st.sum() * 2 / 1000:,.0f} km of stream cells (approx.)")


def validate(cfg, f, streams_gpkg, out_fig):
    syke = path(cfg, "syke_dir")
    units = gpd.read_file(syke / "syke_taso5_lestijarvi.gpkg")
    lake_unit = gpd.read_file(path(cfg, "aoi_dir") / "lake_catchment.gpkg").lake_unit.iloc[0]
    unit = units[units.taso5_osatunnus == lake_unit].iloc[0]
    outlets = gpd.read_file(syke / "syke_outlets_search_area.gpkg")
    pt = outlets[outlets.taso5_id == unit.taso5_id].geometry.iloc[0]
    if pt.geom_type == "MultiPoint":
        pt = pt.geoms[0]

    acc, prof = read(f["flow_acc_m2"])
    T = prof["transform"]
    c, r = ~T * (pt.x, pt.y)
    r, c = int(r), int(c)
    rad = 100  # cells (200 m) search window around the SYKE outlet point
    win = acc[r - rad:r + rad + 1, c - rad:c + rad + 1]
    rr, cc = np.unravel_index(np.argmax(win), win.shape)
    ox, oy = T * (c - rad + cc + 0.5, r - rad + rr + 0.5)
    dist = np.hypot(ox - pt.x, oy - pt.y)
    a_km2 = win.max() / 1e6
    ref = unit.ylavalu_pa_km2
    print(f"Lake outlet: derived upstream area {a_km2:.2f} km2 vs SYKE {ref:.2f} km2 "
          f"({100 * (a_km2 - ref) / ref:+.1f}%), max-accumulation cell {dist:.0f} m from SYKE outlet")

    st, _ = read(f["streams"])
    st = st == 1
    mtk = gpd.read_file(streams_gpkg)
    m = rasterize(((g, 1) for g in mtk.geometry), out_shape=st.shape, transform=T,
                  dtype="uint8").astype(bool)
    for tol_cells in (3, 5):
        prec = (st & ndimage.binary_dilation(m, iterations=tol_cells)).sum() / st.sum()
        rec = (m & ndimage.binary_dilation(st, iterations=tol_cells)).sum() / m.sum()
        print(f"Streams vs NLS mapped streams/ditches, tolerance {2 * tol_cells} m: "
              f"{100 * prec:.1f}% of derived stream cells near a mapped line; "
              f"{100 * rec:.1f}% of mapped line cells near a derived stream")

    step = 8  # block maximum keeps the 2 m channels visible at overview scale
    lake, _ = read(f["lake_mask"])
    acc = np.where(lake == 1, 0, acc)
    h, w = (s // step * step for s in acc.shape)
    a = acc[:h, :w].reshape(h // step, step, w // step, step).max(axis=(1, 3)) / 1e4
    thr = cfg["flow"]["stream_threshold_ha"]
    b = cfg["aoi"]["bbox"]
    # Size classes in km2; larger channels drawn thicker (dilated) and darker on top.
    classes = [(thr / 100, f"{thr} ha - 1 km2", "#c6dbef", 0),
               (1, "1 - 10 km2", "#6baed6", 1),
               (10, "10 - 100 km2", "#2171b5", 2),
               (100, "> 100 km2", "#08306b", 3)]
    canvas = np.zeros(a.shape, np.uint8)
    for k, (lo_km2, _, _, grow) in enumerate(classes, 1):
        m = a >= lo_km2 * 100
        canvas[ndimage.binary_dilation(m, iterations=grow) if grow else m] = k
    cmap = matplotlib.colors.ListedColormap(["white"] + [c[2] for c in classes])
    fig, ax = plt.subplots(figsize=(9, 10))
    ax.imshow(canvas, cmap=cmap, vmin=0, vmax=len(classes),
              extent=(b[0], b[0] + w * 2, b[3] - h * 2, b[3]), interpolation="nearest")
    gpd.read_file(path(cfg, "nls_dir") / "lakes.gpkg").plot(ax=ax, color="#b7c9e2")
    handles = [matplotlib.patches.Patch(color=c[2], label=c[1]) for c in classes]
    gpd.read_file(path(cfg, "aoi_dir") / "lake_catchment.gpkg").boundary.plot(
        ax=ax, color="darkorange", lw=1.5)
    handles.append(matplotlib.lines.Line2D([], [], color="darkorange", lw=1.5,
                                           label="SYKE catchment"))
    ours = path(cfg, "catchment_dir") / "catchment.gpkg"
    if ours.exists():
        gpd.read_file(ours).boundary.plot(ax=ax, color="black", lw=0.9, ls="--")
        handles.append(matplotlib.lines.Line2D([], [], color="black", lw=0.9, ls="--",
                                               label="This study (D8)"))
    ax.plot(pt.x, pt.y, "r^", ms=8)
    handles.append(matplotlib.lines.Line2D([], [], color="red", marker="^", ls="",
                                           label="SYKE lake outlet"))
    ax.set_xlim(b[0], b[2])
    ax.set_ylim(b[1], b[3])
    ax.legend(handles=handles, loc="lower right", title="Upstream area", fontsize=8)
    ax.set_title("Derived stream network by upstream area, and catchment vs SYKE")
    fig.tight_layout()
    fig.savefig(out_fig, dpi=150)
    print(f"Figure: {out_fig}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stop-after-breach", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    fl, nls = cfg["flow"], cfg["nls"]
    raw = path(cfg, "dem_dir") / "dem2m_aoi.tif"
    nd = path(cfg, "nls_dir")
    out = path(cfg, "flow_dir")
    names = ["lake_mask", "dem_land", "dem_burned", "dem_breached", "dem_lakes",
             "dem_conditioned", "d8_pointer", "flow_acc_m2", "streams"]
    f = {k: out / f"{k}.tif" for k in names}
    cuts = out / "deep_cuts.gpkg"
    fig = path(cfg, "outputs") / "figures" / "flow_accumulation.png"
    fig.parent.mkdir(exist_ok=True)

    wbt = whitebox.WhiteboxTools()
    wbt.set_verbose_mode(True)
    wbt.set_compress_rasters(True)
    wbt.set_default_callback(WBT_LOG)

    run_step("Lakes", nd / "lakes.gpkg", lambda: fetch_nls(
        cfg, nls["lake_collection"], ["mtk_id", "keskikorkeus"], nd / "lakes.gpkg", None))
    run_step("Streams", nd / "streams.gpkg", lambda: fetch_nls(
        cfg, nls["stream_collection"], ["mtk_id", "kohdeluokka"], nd / "streams.gpkg",
        nd / "streams.shp"))
    run_step("Roads", nd / "roads.gpkg", lambda: fetch_nls(
        cfg, nls["road_collection"], ["mtk_id", "kohdeluokka"], nd / "roads.gpkg",
        nd / "roads.shp"))
    # Burn before masking lakes: next to a nodata lake the burn tool writes nodata into land.
    run_step("Burn streams at roads", f["dem_burned"], lambda: wbt.burn_streams_at_roads(
        str(raw), str(nd / "streams.shp"), str(nd / "roads.shp"),
        str(f["dem_burned"]), width=fl["road_burn_width_m"]))
    run_step("Lake mask", f["dem_land"], lambda: mask_lakes(
        f["dem_burned"], nd / "lakes.gpkg", f["lake_mask"], f["dem_land"]))
    check_land_nodata(f["dem_land"], f["lake_mask"])
    run_step("Breach", f["dem_breached"], lambda: wbt.breach_depressions_least_cost(
        str(f["dem_land"]), str(f["dem_breached"]), dist=fl["breach_dist_cells"],
        max_cost=fl["breach_max_cost"], fill=False))
    check_land_nodata(f["dem_breached"], f["lake_mask"])
    run_step("Deep-cut flags", cuts, lambda: flag_deep_cuts(
        raw, f["dem_breached"], fl["deep_cut_flag_m"], cuts))
    if args.stop_after_breach:
        return
    run_step("Reinsert lakes", f["dem_lakes"], lambda: reinsert_lakes(
        f["dem_breached"], f["lake_mask"], f["dem_lakes"]))
    run_step("Fill remainder", f["dem_conditioned"], lambda: wbt.fill_depressions(
        str(f["dem_lakes"]), str(f["dem_conditioned"]), fix_flats=True))
    check_land_nodata(f["dem_conditioned"], None)
    run_step("D8 pointer", f["d8_pointer"], lambda: wbt.d8_pointer(
        str(f["dem_conditioned"]), str(f["d8_pointer"])))
    run_step("Flow accumulation", f["flow_acc_m2"], lambda: wbt.d8_flow_accumulation(
        str(f["d8_pointer"]), str(f["flow_acc_m2"]), out_type="catchment area", pntr=True))
    run_step("Streams", f["streams"], lambda: extract_streams(
        f["flow_acc_m2"], f["lake_mask"], fl["stream_threshold_ha"] * 1e4, f["streams"]))

    land, _ = read(f["dem_land"])
    cond, _ = read(f["dem_conditioned"])
    ok = land != NODATA
    diff = (cond - land)[ok]
    del land, cond
    print(f"Conditioned vs raw (land cells): raised {100 * (diff > 0.001).mean():.2f}%, "
          f"lowered {100 * (diff < -0.001).mean():.2f}%, mean |change| of changed cells "
          f"{np.abs(diff[np.abs(diff) > 0.001]).mean():.3f} m, max raise {diff.max():.2f} m")
    del diff
    validate(cfg, f, nd / "streams.gpkg", fig)


if __name__ == "__main__":
    main()

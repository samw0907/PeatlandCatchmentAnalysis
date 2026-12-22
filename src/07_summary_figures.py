# src/07_summary_figures.py
"""Headline figures for the README executive summary.

1. Overview map: hillshade, peat (undrained / drained / peat field), streams >= 1 km2,
   lakes, catchment units.
2. Source - pathway - receptor map for the top-ranked unit: drained peat and ditches in
   the unit (source), the D8 flow path from the unit outlet to Lestijarvi (pathway), the
   lake (receptor).
3. NLS orthophotos (1 m, open WMTS, NLS API key) of the three top-ranked units, as a
   visual check of the ranking.
Outputs: docs/figures/overview_map.png, source_pathway_receptor.png, top_units_orthophoto.png.
"""
import io
import os

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
import requests
from dotenv import load_dotenv
from matplotlib.patches import Patch
from PIL import Image
from matplotlib.lines import Line2D
from rasterio.features import rasterize
from shapely.geometry import LineString

from utils import GROUPS, ROOT, load_config, on_grid, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

D8 = {1: (-1, 1), 2: (0, 1), 4: (1, 1), 8: (1, 0), 16: (1, -1), 32: (0, -1), 64: (-1, -1),
      128: (-1, 0)}
MIRE = ["korpi", "rame", "neva", "turvekangas"]
PEAT_COLOURS = {1: "#4daf4a", 2: "#ff7f00", 3: "#984ea3"}
PEAT_LABELS = {1: "Undrained mire", 2: "Drained peat", 3: "Peat field"}


def block(a, k, how):
    h, w = (s // k * k for s in a.shape)
    b = a[:h, :w].reshape(h // k, k, w // k, k)
    return b.mean(axis=(1, 3)) if how == "mean" else b.max(axis=(1, 3))


def hillshade(dem, res, az=315, alt=45):
    dy, dx = np.gradient(dem, res)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    a, z = np.radians(az), np.radians(90 - alt)
    return np.cos(z) * np.cos(slope) + np.sin(z) * np.sin(slope) * np.cos(a - aspect)


def peat_classes(cfg, transform, shape):
    """GTK classes on a grid of 10 m or finer (exact), or coarser multiples of 10 m
    (nearest, by subsampling the 10 m grid)."""
    lu = cfg["landuse"]
    f = max(1, int(round(transform.a / 10)))
    t10 = transform * rasterio.Affine.scale(1 / f, 1 / f)
    s10 = (shape[0] * f, shape[1] * f)
    dr = on_grid(ROOT / lu["gtk_drained"], t10, s10, "uint16")[f // 2::f, f // 2::f]
    und = on_grid(ROOT / lu["gtk_undrained"], t10, s10, "uint16")[f // 2::f, f // 2::f]
    cls = np.where(dr > 0, dr, und)
    site = cls % 1000
    mire = np.isin(site, [c for g in MIRE for c in GROUPS[g]])
    out = np.zeros(shape, np.uint8)
    out[mire & (cls // 1000 == 2)] = 1
    out[mire & (cls // 1000 == 3)] = 2
    out[np.isin(site, GROUPS["peatfield"]) & (cls > 0)] = 3
    return out


def peat_rgba(cls):
    rgba = np.zeros(cls.shape + (4,))
    for k, c in PEAT_COLOURS.items():
        rgba[cls == k] = matplotlib.colors.to_rgba(c, 0.75)
    return rgba


def overview(cfg, out):
    cdir, fdir = path(cfg, "catchment_dir"), path(cfg, "flow_dir")
    k = 10
    with rasterio.open(path(cfg, "dem_dir") / "dem2m_aoi.tif") as s:
        dem = block(s.read(1), k, "mean")
        T = s.transform * s.transform.scale(k, k)
    with rasterio.open(fdir / "flow_acc_m2.tif") as s:
        acc = block(s.read(1), k, "max") / 1e6
    with rasterio.open(fdir / "lake_mask.tif") as s:
        lake = block(s.read(1), k, "max") == 1
    catch = gpd.read_file(cdir / "catchment.gpkg")
    units = gpd.read_file(cdir / "units.gpkg")
    lakes = gpd.read_file(cdir / "lakes.gpkg")
    inside = rasterize(((g, 1) for g in catch.geometry), out_shape=dem.shape, transform=T,
                       dtype="uint8").astype(bool)
    peat = peat_classes(cfg, T, dem.shape)
    peat[~inside] = 0
    ext = (T.c, T.c + dem.shape[1] * T.a, T.f + dem.shape[0] * T.e, T.f)

    fig, ax = plt.subplots(figsize=(10, 11))
    ax.imshow(hillshade(dem, T.a), cmap="gray", extent=ext, vmin=0.3, vmax=1.0)
    ax.imshow(np.where(inside, np.nan, 1.0), cmap="gray_r", alpha=0.35, extent=ext,
              vmin=0, vmax=1)
    ax.imshow(peat_rgba(peat), extent=ext, interpolation="nearest")
    streams = np.zeros(acc.shape + (4,))
    streams[(acc >= 1) & ~lake] = matplotlib.colors.to_rgba("#08519c", 0.9)
    ax.imshow(streams, extent=ext, interpolation="nearest")
    lakes.plot(ax=ax, color="#6baed6", linewidth=0)
    units.boundary.plot(ax=ax, color="#333333", linewidth=0.35)
    catch.boundary.plot(ax=ax, color="black", linewidth=1.3)
    xmin, ymin, xmax, ymax = catch.total_bounds
    ax.set_xlim(xmin - 1500, xmax + 1500)
    ax.set_ylim(ymin - 1500, ymax + 1500)
    x0, y0 = xmin - 1000, ymin - 900
    ax.plot([x0, x0 + 5000], [y0, y0], color="black", lw=3)
    ax.text(x0 + 2500, y0 + 300, "5 km", ha="center", fontsize=9)
    ax.annotate("N", (xmax + 800, ymax - 300), xytext=(xmax + 800, ymax - 2300),
                ha="center", fontsize=11, arrowprops=dict(arrowstyle="-|>", color="black"))
    handles = [Patch(color=PEAT_COLOURS[i], alpha=0.75, label=PEAT_LABELS[i]) for i in (1, 2, 3)]
    handles += [Line2D([], [], color="#08519c", lw=1.5, label="Streams (>= 1 km2 upstream)"),
                Patch(color="#6baed6", label="Lakes"),
                Line2D([], [], color="#333333", lw=0.6, label="Catchment units (169)"),
                Line2D([], [], color="black", lw=1.3, label="Lestijarvi catchment, 363 km2")]
    ax.legend(handles=handles, loc="lower right", fontsize=8.5, framealpha=0.9)
    ax.set_title("Lestijarvi lake catchment, Central Ostrobothnia, Finland (63.5 N, 24.7 E)",
                 fontsize=11)
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def trace_to_lake(ptr, T, x, y, main_lake):
    r, c = rasterio.transform.rowcol(T, x, y)
    pts = []
    for _ in range(500000):
        pts.append(T * (c + 0.5, r + 0.5))
        if main_lake[r, c]:
            break
        code = int(ptr[r, c])
        if code not in D8:
            break
        dr, dc = D8[code]
        r, c = r + dr, c + dc
    return LineString(pts)


def spr(cfg, out):
    cdir, fdir, sdir = (path(cfg, k) for k in ("catchment_dir", "flow_dir", "stats_dir"))
    pr = pd.read_csv(sdir / "unit_priority.csv")
    top = pr.sort_values("rank_main").iloc[0]
    uid = int(top.unit_id)
    lu = pd.read_csv(sdir / "unit_stats.csv").set_index("unit_id").loc[uid]
    units = gpd.read_file(cdir / "units.gpkg")
    unit = units[units.unit_id == uid]
    lakes = gpd.read_file(cdir / "lakes.gpkg")
    main = lakes[lakes.is_main]
    catch = gpd.read_file(cdir / "catchment.gpkg")

    with rasterio.open(fdir / "d8_pointer.tif") as s:
        ptr, T = s.read(1), s.transform
    main_mask = rasterize(((g, 1) for g in main.geometry), out_shape=ptr.shape, transform=T,
                          dtype="uint8").astype(bool)
    o = unit.iloc[0]
    flow = trace_to_lake(ptr, T, o.outlet_x, o.outlet_y, main_mask)
    del ptr, main_mask

    ub = unit.total_bounds
    fb = flow.bounds
    xmin, ymin = min(ub[0], fb[0]) - 1200, min(ub[1], fb[1]) - 1200
    xmax, ymax = max(ub[2], fb[2]) + 1200, max(ub[3], fb[3]) + 2500
    k = 1
    win = rasterio.windows.from_bounds(xmin, ymin, xmax, ymax, transform=T).round_offsets().round_lengths()
    with rasterio.open(path(cfg, "dem_dir") / "dem2m_aoi.tif") as s:
        dem = block(s.read(1, window=win), k, "mean")
        Tw = s.window_transform(win) * rasterio.Affine.scale(k, k)
    ext = (Tw.c, Tw.c + dem.shape[1] * Tw.a, Tw.f + dem.shape[0] * Tw.e, Tw.f)
    in_unit = rasterize(((g, 1) for g in unit.geometry), out_shape=dem.shape, transform=Tw,
                        dtype="uint8").astype(bool)
    peat = peat_classes(cfg, Tw, dem.shape)
    peat[~in_unit] = 0
    ditches = gpd.read_file(path(cfg, "nls_dir") / "streams.gpkg",
                            bbox=(xmin, ymin, xmax, ymax))
    ditches = gpd.clip(ditches[ditches.kohdeluokka == cfg["landuse"]["ditch_class"]], unit)

    fig = plt.figure(figsize=(12, 10))
    ax = fig.add_axes([0.02, 0.03, 0.62, 0.9])
    ax.imshow(hillshade(dem, Tw.a), cmap="gray", extent=ext, vmin=0.3, vmax=1.0)
    ax.imshow(peat_rgba(peat), extent=ext, interpolation="nearest")
    ditches.plot(ax=ax, color="#3b2a1a", linewidth=0.6)
    lakes.plot(ax=ax, color="#6baed6", linewidth=0)
    units.boundary.plot(ax=ax, color="#555555", linewidth=0.4)
    unit.boundary.plot(ax=ax, color="#d7191c", linewidth=2.2)
    gpd.GeoSeries([flow], crs=units.crs).plot(ax=ax, color="#08306b", linewidth=2.6)
    ax.plot(*flow.coords[0], "o", color="#08306b", ms=7)
    ax.annotate("Lestijarvi\n(receptor)", flow.coords[-1], xytext=(0, 18),
                textcoords="offset points", ha="center", fontsize=11, fontweight="bold",
                color="#08306b")
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.plot([xmin + 400, xmin + 1400], [ymin + 400, ymin + 400], color="black", lw=3)
    ax.text(xmin + 900, ymin + 550, "1 km", ha="center", fontsize=9)
    handles = [Line2D([], [], color="#d7191c", lw=2.2, label=f"Unit {uid} (source)"),
               Patch(color=PEAT_COLOURS[2], alpha=0.75, label="Drained peat"),
               Patch(color=PEAT_COLOURS[1], alpha=0.75, label="Undrained mire"),
               Line2D([], [], color="#3b2a1a", lw=0.8, label="Ditches (NLS, < 2 m)"),
               Line2D([], [], color="#08306b", lw=2.6, label="D8 flow path (pathway)"),
               Patch(color="#6baed6", label="Lakes")]
    ax.legend(handles=handles, loc="upper left", fontsize=9, framealpha=0.9)
    ax.set_title(f"Source - pathway - receptor: unit {uid}, rank 1 of 169", fontsize=12)
    ax.set_axis_off()

    inset = fig.add_axes([0.66, 0.55, 0.32, 0.38])
    catch.plot(ax=inset, color="#f0f0f0", edgecolor="black", linewidth=0.8)
    lakes.plot(ax=inset, color="#6baed6", linewidth=0)
    unit.plot(ax=inset, color="#d7191c")
    gpd.GeoSeries([flow], crs=units.crs).plot(ax=inset, color="#08306b", linewidth=1.2)
    inset.set_title("Location in the catchment", fontsize=10)
    inset.set_axis_off()

    txt = (f"Unit {uid}\n"
           f"Land area: {top.area_km2:.2f} km2\n"
           f"Drained share of mire: {top.raw_drained_share:.0f}%\n"
           f"Drained mire: {top.raw_drained_mire_land_share * top.land_km2:.2f} km2 "
           f"({100 * top.raw_drained_mire_land_share:.0f}% of land)\n"
           f"Nutrient-poor share of drained mire: {100 * top.raw_poor_share:.0f}%\n"
           f"Still mire vegetation (not turvekangas): {100 * top.raw_not_turvekangas_share:.0f}%\n"
           f"Ditch density: {lu.ditch_m_per_ha:.0f} m/ha\n"
           f"Near-natural mire complex\n"
           f"  (GTK naturalness >= 3): {top.raw_near_natural_mire_km2:.2f} km2\n"
           f"Flow path to Lestijarvi: {flow.length / 1000:.1f} km\n\n"
           f"Rank 1 (equal weights); top 10% in\n"
           f"{100 * top.p_top10:.0f}% of 10,000 random weightings")
    fig.text(0.67, 0.52, txt, fontsize=10, va="top", family="monospace",
             bbox=dict(facecolor="white", edgecolor="#999999"))
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"unit {uid}: flow path {flow.length / 1000:.1f} km")


WMTS = ("https://avoin-karttakuva.maanmittauslaitos.fi/avoin/wmts/1.0.0/ortokuva/default/"
        "ETRS-TM35FIN/{z}/{row}/{col}.jpg")
WMTS_ORIGIN = (-548576.0, 8388608.0)


def orthophoto(bounds, z=13):
    """Mosaic NLS orthophoto tiles (ETRS-TM35FIN tile matrix; z=13 is 1 m/px)."""
    load_dotenv(ROOT / ".env")
    key = os.environ["NLS_API_KEY"]
    res = 8192 / 2 ** z
    span = 256 * res
    x0, y0, x1, y1 = bounds
    c0, c1 = int((x0 - WMTS_ORIGIN[0]) // span), int((x1 - WMTS_ORIGIN[0]) // span)
    r0, r1 = int((WMTS_ORIGIN[1] - y1) // span), int((WMTS_ORIGIN[1] - y0) // span)
    img = np.zeros(((r1 - r0 + 1) * 256, (c1 - c0 + 1) * 256, 3), np.uint8)
    with requests.Session() as sess:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                resp = sess.get(WMTS.format(z=z, row=r, col=c), params={"api-key": key},
                                timeout=60)
                resp.raise_for_status()
                tile = np.asarray(Image.open(io.BytesIO(resp.content)).convert("RGB"))
                img[(r - r0) * 256:(r - r0 + 1) * 256, (c - c0) * 256:(c - c0 + 1) * 256] = tile
    ext = (WMTS_ORIGIN[0] + c0 * span, WMTS_ORIGIN[0] + (c1 + 1) * span,
           WMTS_ORIGIN[1] - (r1 + 1) * span, WMTS_ORIGIN[1] - r0 * span)
    return img, ext


def top_units_photo(cfg, out, n=3):
    sdir, cdir = path(cfg, "stats_dir"), path(cfg, "catchment_dir")
    pr = pd.read_csv(sdir / "unit_priority.csv").sort_values("rank_main").head(n)
    units = gpd.read_file(cdir / "units.gpkg")
    fig, axs = plt.subplots(1, n, figsize=(6 * n, 6.6))
    for ax, row in zip(axs, pr.itertuples()):
        u = units[units.unit_id == row.unit_id]
        x0, y0, x1, y1 = u.total_bounds
        pad = 0.08 * max(x1 - x0, y1 - y0)
        img, ext = orthophoto((x0 - pad, y0 - pad, x1 + pad, y1 + pad))
        ax.imshow(img, extent=ext)
        u.boundary.plot(ax=ax, color="#ff2a2a", linewidth=2)
        ax.set_xlim(x0 - pad, x1 + pad)
        ax.set_ylim(y0 - pad, y1 + pad)
        ax.plot([x0, x0 + 500], [y0 - pad * 0.5] * 2, color="white", lw=3)
        ax.text(x0 + 250, y0 - pad * 0.35, "500 m", color="white", ha="center", fontsize=9)
        ax.set_title(f"Rank {row.rank_main}: unit {row.unit_id} ({row.land_km2:.2f} km2, "
                     f"{row.raw_drained_share:.0f}% of mire drained)", fontsize=11)
        ax.set_axis_off()
    fig.suptitle("NLS orthophotos of the top-ranked units (unit boundary in red)", fontsize=12)
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)


def main():
    cfg = load_config()
    figdir = path(cfg, "figures")
    overview(cfg, figdir / "overview_map.png")
    print(f"figure: {figdir / 'overview_map.png'}")
    spr(cfg, figdir / "source_pathway_receptor.png")
    print(f"figure: {figdir / 'source_pathway_receptor.png'}")
    top_units_photo(cfg, figdir / "top_units_orthophoto.png")
    print(f"figure: {figdir / 'top_units_orthophoto.png'}")


if __name__ == "__main__":
    main()

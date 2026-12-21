# src/03_catchments.py
"""Delineate the Lestijarvi catchment and split it into catchment units.

1. Snap the SYKE lake outlet to the highest-accumulation cell nearby; delineate the
   catchment upstream of it (full D8 pointer, flow passes through lakes).
2. Units: land draining to one stream link (links at unit_stream_threshold_km2), using
   a pointer where cells of lakes >= unit_lake_min_ha pass no flow, so each inflow ends
   at its lake. Smaller ponds stay inside units (their area is reported as water).
   Land draining straight into a lake without such a stream becomes a shoreline unit.
3. Merge units smaller than min_unit_km2 into a neighbour; record each unit's
   downstream unit and the first lake it drains into.
4. Validate against SYKE (catchment area, IoU, nesting in level-5 units).

Outputs in data/catchments/: catchment.gpkg, units.tif, units.gpkg, lakes.gpkg.
"""
import time

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
import whitebox
from rasterio.features import rasterize, shapes
from rasterio.windows import Window
from scipy import ndimage
from shapely.geometry import shape

from utils import load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# WhiteboxTools D8 pointer codes -> (row step, col step)
D8 = {1: (-1, 1), 2: (0, 1), 4: (1, 1), 8: (1, 0), 16: (1, -1), 32: (0, -1),
      64: (-1, -1), 128: (-1, 0)}


def read(p, window=None):
    with rasterio.open(p) as src:
        return src.read(1, window=window), src.profile.copy()


def write(p, arr, prof, **kw):
    prof = {**prof, "driver": "GTiff", "compress": "deflate", "tiled": True,
            "blockxsize": 512, "blockysize": 512, "BIGTIFF": "IF_SAFER", **kw}
    prof.pop("predictor", None)
    with rasterio.open(p, "w", **prof) as dst:
        dst.write(arr, 1)


class Wbt:
    def __init__(self):
        self.w = whitebox.WhiteboxTools()
        self.w.set_verbose_mode(True)
        self.w.set_compress_rasters(True)
        self.lines = []
        self.w.set_default_callback(self.lines.append)

    def run(self, name, out, *args, **kw):
        getattr(self.w, name)(*args, **kw)
        bad = [ln for ln in self.lines if "panicked" in ln or "Error" in ln]
        self.lines = []
        if bad or not out.exists():
            raise RuntimeError(f"WhiteboxTools {name} failed: {' | '.join(bad)}")


def snap_outlet(cfg, acc, transform):
    syke = path(cfg, "syke_dir")
    lake_unit = gpd.read_file(path(cfg, "aoi_dir") / "lake_catchment.gpkg").lake_unit.iloc[0]
    units = gpd.read_file(syke / "syke_taso5_lestijarvi.gpkg")
    unit = units[units.taso5_osatunnus == lake_unit].iloc[0]
    outlets = gpd.read_file(syke / "syke_outlets_search_area.gpkg")
    pt = outlets[outlets.taso5_id == unit.taso5_id].geometry.iloc[0]
    pt = pt.geoms[0] if pt.geom_type == "MultiPoint" else pt
    c, r = ~transform * (pt.x, pt.y)
    r, c = int(r), int(c)
    rad = int(cfg["catchments"]["outlet_snap_m"] / transform.a)
    win = acc[r - rad:r + rad + 1, c - rad:c + rad + 1]
    rr, cc = np.unravel_index(np.argmax(win), win.shape)
    row, col = r - rad + rr, c - rad + cc
    x, y = transform * (col + 0.5, row + 0.5)
    return x, y, row, col, unit.ylavalu_pa_km2


def polygonize(arr, transform, ids_name):
    geoms, vals = [], []
    for g, v in shapes(arr, mask=arr > 0, transform=transform, connectivity=4):
        geoms.append(shape(g))
        vals.append(int(v))
    gdf = gpd.GeoDataFrame({ids_name: vals}, geometry=geoms, crs=3067)
    return gdf.dissolve(by=ids_name).reset_index()


def adjacency(u):
    pairs = []
    for a, b in ((u[:, :-1], u[:, 1:]), (u[:-1, :], u[1:, :]),
                 (u[:-1, :-1], u[1:, 1:]), (u[:-1, 1:], u[1:, :-1])):
        m = (a != b) & (a > 0) & (b > 0)
        pairs.append(np.stack([a[m], b[m]], 1))
    p = np.concatenate(pairs)
    p = np.concatenate([p, p[:, ::-1]])
    keys, counts = np.unique(p, axis=0, return_counts=True)
    adj = {}
    for (i, j), n in zip(keys, counts):
        adj.setdefault(int(i), {})[int(j)] = int(n)
    return adj


def downstream(units, ptr, inside, outlets, lake_lab):
    # Walk the full D8 pointer from each unit outlet to the next unit (through lakes).
    H, W = units.shape
    res = {}
    for uid, (r, c) in outlets.items():
        first_lake, ds = 0, 0
        for _ in range(200000):
            code = int(ptr[r, c])
            if code not in D8:
                break
            dr, dc = D8[code]
            r, c = r + dr, c + dc
            if not (0 <= r < H and 0 <= c < W) or not inside[r, c]:
                break
            if first_lake == 0 and lake_lab[r, c] > 0:
                first_lake = int(lake_lab[r, c])
            if units[r, c] > 0 and units[r, c] != uid:
                ds = int(units[r, c])
                break
        res[uid] = (ds, first_lake)
    return res


def outlet_cells(units, acc, ids):
    pos = ndimage.maximum_position(acc, units, ids)
    return {int(i): (int(p[0]), int(p[1])) for i, p in zip(ids, pos)}


def merge_small(units, acc, ptr, inside, lake_lab, min_px):
    for _ in range(10):
        ids, counts = np.unique(units[units > 0], return_counts=True)
        small = ids[counts < min_px]
        if len(small) == 0:
            return units
        adj = adjacency(units)
        ds = downstream(units, ptr, inside, outlet_cells(units, acc, small), lake_lab)
        size = dict(zip(ids.tolist(), counts.tolist()))
        target = {}
        for s in small.tolist():
            nb = adj.get(s, {})
            if not nb:
                continue
            d = ds[s][0]
            big = {k: v for k, v in nb.items() if size.get(k, 0) >= min_px}
            if d in big:
                target[s] = d
            else:
                pool = big or nb
                target[s] = max(pool, key=lambda k: (pool[k], size.get(k, 0)))
        lut = np.arange(units.max() + 1)
        for s, t in target.items():
            seen = {s}
            while t in target and t not in seen and size.get(t, 0) < min_px:
                seen.add(t)
                t = target[t]
            lut[s] = t
        units = lut[units]
    return units


def main():
    t0 = time.time()
    cfg = load_config()
    cc = cfg["catchments"]
    fdir = path(cfg, "flow_dir")
    out = path(cfg, "catchment_dir")
    figdir = path(cfg, "outputs") / "figures"
    figdir.mkdir(exist_ok=True)
    wbt = Wbt()

    acc, prof = read(fdir / "flow_acc_m2.tif")
    T = prof["transform"]
    ox, oy, orow, ocol, syke_km2 = snap_outlet(cfg, acc, T)
    pp = out / "outlet.shp"
    gpd.GeoDataFrame(geometry=gpd.points_from_xy([ox], [oy]), crs=3067).to_file(pp)

    ws_path = out / "catchment_raw.tif"
    wbt.run("watershed", ws_path, str(fdir / "d8_pointer.tif"), str(pp), str(ws_path))
    ws, wprof = read(ws_path)
    inside_full = (ws > 0) & (ws != wprof["nodata"])
    rows = np.where(inside_full.any(1))[0]
    cols = np.where(inside_full.any(0))[0]
    win = Window(cols[0] - 2, rows[0] - 2, cols[-1] - cols[0] + 5, rows[-1] - rows[0] + 5)
    del ws

    # Only lakes >= unit_lake_min_ha bound units; smaller ponds sit inside a unit.
    lake_full, _ = read(fdir / "lake_mask.tif")
    lab, n = ndimage.label(lake_full == 1, structure=np.ones((3, 3)))
    px = ndimage.sum(np.ones_like(lab, dtype="uint8"), lab, np.arange(1, n + 1))
    big_ids = np.concatenate([[False], px * 4 >= cc["unit_lake_min_ha"] * 1e4])
    big_full = big_ids[lab]
    del lab
    write(out / "unit_lakes.tif", big_full.astype("uint8"), prof, dtype="uint8", nodata=None)
    ptr_full, pprof = read(fdir / "d8_pointer.tif")
    land_ptr = out / "d8_pointer_land.tif"
    write(land_ptr, np.where(big_full, 0, ptr_full).astype(ptr_full.dtype), pprof)
    unit_thr = cc["unit_stream_threshold_km2"] * 1e6
    links = out / "unit_streams.tif"
    write(links, ((acc >= unit_thr) & ~big_full).astype("uint8"), prof,
          dtype="uint8", nodata=0)
    del ptr_full, lake_full, big_full
    sub_path = out / "subbasins_raw.tif"
    wbt.run("subbasins", sub_path, str(land_ptr), str(links), str(sub_path))
    print(f"Watershed and subbasins: {(time.time() - t0) / 60:.1f} min", flush=True)

    # Work in the window around the catchment from here on.
    Tw = rasterio.windows.transform(win, T)
    acc = acc[win.row_off:win.row_off + win.height, win.col_off:win.col_off + win.width]
    wsw = read(ws_path, win)[0]
    inside = (wsw > 0) & (wsw != wprof["nodata"])
    water = read(fdir / "lake_mask.tif", win)[0] == 1
    lake = read(out / "unit_lakes.tif", win)[0] == 1
    ptr = read(fdir / "d8_pointer.tif", win)[0]
    sub = read(sub_path, win)[0].astype("int64")
    land = inside & ~lake
    cat_km2 = inside.sum() * 4 / 1e6
    print(f"Outlet snapped to ({ox:.0f}, {oy:.0f}); catchment {cat_km2:.2f} km2 "
          f"(SYKE {syke_km2:.2f}, {100 * (cat_km2 - syke_km2) / syke_km2:+.1f}%); "
          f"land {(inside & ~water).sum() * 4 / 1e6:.2f} km2, water {(inside & water).sum() * 4 / 1e6:.2f} km2 "
          f"({(inside & lake).sum() * 4 / 1e6:.2f} km2 in lakes >= {cc['unit_lake_min_ha']} ha)")

    units = np.where(land & (sub > 0), sub, 0)
    shore, n_shore = ndimage.label(land & (units == 0))  # 4-connected interbasins
    base = units.max()
    units = np.where(shore > 0, shore + base, units)
    kind_shore = set(range(base + 1, base + n_shore + 1))
    n0 = len(np.unique(units[units > 0]))
    lake_lab, n_lakes = ndimage.label(inside & lake, structure=np.ones((3, 3)))
    min_px = cc["min_unit_km2"] * 1e6 / 4
    units = merge_small(units, acc, ptr, inside, lake_lab, min_px)
    # Small islands have no land to merge with: drop land groups smaller than min_px.
    grp, ng = ndimage.label(units > 0, structure=np.ones((3, 3)))
    gsize = np.bincount(grp.ravel())
    small_grp = (gsize < min_px) & (np.arange(len(gsize)) > 0)
    drop_mask = small_grp[grp]
    drop = np.unique(units[drop_mask])
    island_km2 = drop_mask.sum() * 4 / 1e6
    units[drop_mask] = 0
    del grp

    ids = np.unique(units[units > 0])
    lut = np.zeros(units.max() + 1, dtype="int32")
    lut[ids] = np.arange(1, len(ids) + 1)
    kinds = {int(lut[i]): ("shore" if int(i) in kind_shore else "stream") for i in ids}
    units = lut[units]
    ids = np.arange(1, len(ids) + 1)
    print(f"Units: {n0} before merging ({n_shore} shoreline), {len(ids)} after merging "
          f"units < {cc['min_unit_km2']} km2; dropped {len(drop)} small islands "
          f"({island_km2:.3f} km2)", flush=True)

    outl = outlet_cells(units, acc, ids)
    ds = downstream(units, ptr, inside, outl, lake_lab)
    lake_area = ndimage.sum(np.ones_like(lake_lab), lake_lab, np.arange(1, n_lakes + 1)) * 4
    main_lake = int(np.argmax(lake_area)) + 1
    area = ndimage.sum((~water).astype("uint8"), units, ids) * 4 / 1e6
    wat = ndimage.sum(water.astype("uint8"), units, ids) * 4 / 1e6

    uprof = {**prof, "transform": Tw, "width": win.width, "height": win.height}
    write(out / "units.tif", units.astype("int32"), uprof, dtype="int32", nodata=0)
    gdf = polygonize(units.astype("int32"), Tw, "unit_id")
    attrs = []
    for i, a, wa in zip(ids, area, wat):
        r, c = outl[int(i)]
        x, y = Tw * (c + 0.5, r + 0.5)
        d, fl = ds[int(i)]
        attrs.append(dict(unit_id=int(i), kind=kinds[int(i)], area_km2=round(float(a), 4),
                          water_km2=round(float(wa), 4),
                          downstream_id=d, first_lake=fl,
                          drains_to_main_lake=bool(fl == main_lake),
                          outlet_x=round(x, 1), outlet_y=round(y, 1),
                          upstream_km2=round(float(acc[r, c]) / 1e6, 3)))
    gdf = gdf.merge(pd.DataFrame(attrs), on="unit_id")
    gdf.to_file(out / "units.gpkg")

    lakes = polygonize(lake_lab.astype("int32"), Tw, "lake_id")
    lakes["area_km2"] = lakes.area / 1e6
    lakes["is_main"] = lakes.lake_id == main_lake
    lakes.to_file(out / "lakes.gpkg")
    catch = polygonize(inside.astype("int32"), Tw, "id")
    catch["area_km2"] = catch.area / 1e6
    catch.to_file(out / "catchment.gpkg")

    # Validation against SYKE
    syke_c = gpd.read_file(path(cfg, "aoi_dir") / "lake_catchment.gpkg")
    sk = rasterize(((g, 1) for g in syke_c.geometry), out_shape=inside.shape, transform=Tw,
                   dtype="uint8").astype(bool)
    iou = (sk & inside).sum() / (sk | inside).sum()
    print(f"Catchment vs SYKE: IoU {iou:.3f}; SYKE-only {(sk & ~inside).sum() * 4 / 1e6:.2f} km2, "
          f"derived-only {(inside & ~sk).sum() * 4 / 1e6:.2f} km2")
    s5 = gpd.read_file(path(cfg, "syke_dir") / "syke_taso5_lestijarvi.gpkg")
    s5r = rasterize(((g, i + 1) for i, g in enumerate(s5.geometry)), out_shape=inside.shape,
                    transform=Tw, dtype="int32")
    purity = []
    for i in ids:
        v = s5r[units == i]
        v = v[v > 0]
        purity.append(np.bincount(v).max() / len(v) if len(v) else np.nan)
    purity = np.array(purity)
    print(f"Units: n={len(ids)}, land area min {area.min():.2f} median {np.median(area):.2f} "
          f"p90 {np.percentile(area, 90):.2f} max {area.max():.2f} km2; "
          f"{(gdf.kind == 'shore').sum()} shoreline units; "
          f"{(gdf.first_lake == main_lake).sum()} drain first into Lestijarvi")
    print(f"Nesting in SYKE level-5 units: median {100 * np.nanmedian(purity):.0f}% of a unit's "
          f"area in one SYKE unit; {100 * np.nanmean(purity >= 0.8):.0f}% of units >= 80%")

    b = gdf.total_bounds
    fig, ax = plt.subplots(figsize=(10, 11))
    rng = np.random.default_rng(1)
    gdf.assign(c=rng.permutation(len(gdf))).plot(ax=ax, column="c", cmap="Set3",
                                                  edgecolor="white", linewidth=0.3)
    s5.boundary.plot(ax=ax, color="k", lw=0.6)
    lakes.plot(ax=ax, color="#2b5d9b")
    syke_c.boundary.plot(ax=ax, color="darkorange", lw=1.5)
    ax.plot(ox, oy, "r^", ms=9)
    ax.set_xlim(b[0] - 500, b[2] + 500)
    ax.set_ylim(b[1] - 500, b[3] + 500)
    ax.set_title(f"{len(gdf)} catchment units (stream links >= {cc['unit_stream_threshold_km2']}"
                 f" km2); black = SYKE level 5, orange = SYKE catchment")
    fig.tight_layout()
    fig.savefig(figdir / "catchment_units.png", dpi=150)
    print(f"Done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()

# src/00_aoi_setup.py
"""Define the AOI as the Lestijärvi lake catchment (SYKE level 5 units) plus a buffer.

Outputs in data/aoi/: lake_catchment.gpkg, aoi_buffer.gpkg, aoi_check.png
"""
import math

import geopandas as gpd
import matplotlib
import requests
from pyproj import Transformer
from shapely.geometry import Point

from utils import load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUTLET_TOLERANCE_M = 25


def wfs_get(cfg, layer, bbox):
    params = dict(
        service="WFS", version="2.0.0", request="GetFeature", typeNames=layer,
        bbox=",".join(str(v) for v in bbox) + ",EPSG:3067",
        srsName="EPSG:3067", outputFormat="application/json",
    )
    r = requests.get(cfg["syke"]["wfs_url"], params=params, timeout=300)
    r.raise_for_status()
    return gpd.read_file(r.text).set_crs(3067, allow_override=True)


def trace_upstream(units, outlets, start_id):
    # A unit drains into the set if its outlet point lies on the set's boundary.
    outlet_geom = outlets.dropna(subset=["taso5_id"]).set_index("taso5_id").geometry
    outlet_geom = outlet_geom[outlet_geom.index.isin(units.taso5_id)]
    selected = {start_id}
    while True:
        union = units[units.taso5_id.isin(selected)].geometry.union_all()
        new = {i for i, g in outlet_geom.items()
               if i not in selected and g.distance(union) < OUTLET_TOLERANCE_M}
        if not new:
            return units[units.taso5_id.isin(selected)]
        selected |= new


def main():
    cfg = load_config()
    a = cfg["aoi"]
    syke_dir, aoi_dir = path(cfg, "syke_dir"), path(cfg, "aoi_dir")

    lx, ly = Transformer.from_crs(4326, 3067, always_xy=True).transform(*a["lake_point_lonlat"])
    h = a["search_halfwidth_m"]
    search = (lx - h, ly - h, lx + h, ly + h)

    units = wfs_get(cfg, cfg["syke"]["catchments_layer"], search)
    outlets = wfs_get(cfg, cfg["syke"]["outlets_layer"], search)
    units.to_file(syke_dir / "syke_taso5_search_area.gpkg")
    outlets.to_file(syke_dir / "syke_outlets_search_area.gpkg")

    lake = units[units.contains(Point(lx, ly))].iloc[0]
    sel = trace_upstream(units, outlets, lake.taso5_id)
    area_km2 = sel.area.sum() / 1e6
    print(f"Lake unit {lake.taso5_osatunnus}: SYKE upstream area {lake.ylavalu_pa_km2:.2f} km2")
    print(f"Traced {len(sel)} units, {area_km2:.2f} km2")
    if abs(area_km2 - lake.ylavalu_pa_km2) > 0.01 * lake.ylavalu_pa_km2:
        raise RuntimeError("Traced area differs from SYKE upstream area by more than 1%")

    catchment = gpd.GeoDataFrame(
        {"name": [a["name"]], "lake_unit": [lake.taso5_osatunnus], "area_km2": [area_km2]},
        geometry=[sel.geometry.union_all()], crs=3067,
    )
    x0, y0, x1, y1 = catchment.total_bounds
    if x0 <= search[0] or y0 <= search[1] or x1 >= search[2] or y1 >= search[3]:
        raise RuntimeError("Catchment reaches the WFS search window edge; increase search_halfwidth_m")

    buffered = catchment.copy()
    buffered["geometry"] = catchment.buffer(a["buffer_m"])
    catchment.to_file(aoi_dir / "lake_catchment.gpkg")
    buffered.to_file(aoi_dir / "aoi_buffer.gpkg")

    bx0, by0, bx1, by1 = buffered.total_bounds
    bbox = [math.floor(bx0 / 100) * 100, math.floor(by0 / 100) * 100,
            math.ceil(bx1 / 100) * 100, math.ceil(by1 / 100) * 100]
    w, hgt = (bbox[2] - bbox[0]) / 1000, (bbox[3] - bbox[1]) / 1000
    print(f"Buffered bbox (EPSG:3067): {bbox}  ->  {w:.1f} x {hgt:.1f} km")
    if a["bbox"] != bbox:
        print("config.yaml aoi.bbox does not match; update it to the bbox above")

    ax = plt.figure(figsize=(7, 8)).gca()
    units[units.taso5_id.isin(sel.taso5_id)].boundary.plot(ax=ax, color="0.6", lw=0.5)
    units[units.taso5_id == lake.taso5_id].plot(ax=ax, color="#9ecae1")
    catchment.boundary.plot(ax=ax, color="k", lw=1.5)
    buffered.boundary.plot(ax=ax, color="k", lw=0.8, ls="--")
    ax.plot([bbox[0], bbox[2], bbox[2], bbox[0], bbox[0]],
            [bbox[1], bbox[1], bbox[3], bbox[3], bbox[1]], color="tab:red", lw=1)
    ax.set_title(f"{a['name']}: {area_km2:.0f} km2, {a['buffer_m']} m buffer\n"
                 "blue: lake unit | black: catchment | dashed: buffer | red: bbox", fontsize=9)
    ax.ticklabel_format(style="plain")
    ax.tick_params(labelsize=7)
    plt.tight_layout()
    plt.savefig(aoi_dir / "aoi_check.png", dpi=130)


if __name__ == "__main__":
    main()

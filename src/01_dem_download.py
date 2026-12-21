# src/01_dem_download.py
"""Download the NLS 2 m DEM for the AOI bbox as tiles via the OGC API Processes service,
then mosaic the tiles into one compressed GeoTIFF covering the AOI bbox.

Usage:
    python src/01_dem_download.py            download missing tiles, then mosaic
    python src/01_dem_download.py --limit 1  download only the first missing tile
"""
import argparse
import os
import time

import geopandas as gpd
import matplotlib
import numpy as np
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

from utils import ROOT, load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = 2.0


def tile_bboxes(bbox, nx, ny):
    # Tile edges rounded to 100 m so tiles share edges exactly on the 2 m grid.
    x0, y0, x1, y1 = bbox
    xs = [x0 + round((x1 - x0) * i / nx / 100) * 100 for i in range(nx)] + [x1]
    ys = [y0 + round((y1 - y0) * j / ny / 100) * 100 for j in range(ny)] + [y1]
    return {f"r{j}_c{i}": [xs[i], ys[j], xs[i + 1], ys[j + 1]]
            for j in range(ny) for i in range(nx)}


class NLSClient:
    def __init__(self, base, key, poll_seconds):
        self.base, self.key, self.poll = base, key, poll_seconds

    def _safe(self, text):
        return text.replace(self.key, "***")

    def _get(self, url, **kw):
        r = requests.get(url, params={"api-key": self.key}, timeout=120, **kw)
        if not r.ok:
            raise RuntimeError(f"HTTP {r.status_code}: {self._safe(r.text)[:300]}")
        return r

    def run_bbox_job(self, process, bbox):
        body = {"id": process, "inputs": {"boundingBoxInput": bbox, "fileFormatInput": "TIFF"}}
        r = requests.post(f"{self.base}/processes/{process}/execution",
                          params={"api-key": self.key}, json=body, timeout=120)
        if r.status_code != 201:
            raise RuntimeError(f"Submit failed, HTTP {r.status_code}: {self._safe(r.text)[:300]}")
        job_id = r.json()["jobID"]
        while True:
            status = self._get(f"{self.base}/jobs/{job_id}").json()["status"]
            if status == "successful":
                break
            if status in ("failed", "dismissed"):
                raise RuntimeError(f"Job {job_id} {status}")
            time.sleep(self.poll)
        results = self._get(f"{self.base}/jobs/{job_id}/results").json()["results"]
        files = [f for f in results if f.get("format") == "TIFF"]
        if len(files) != 1:
            raise RuntimeError(f"Expected one TIFF in job {job_id}, got {len(files)}")
        return files[0]["path"], int(files[0]["length"])

    def download(self, url, expected_bytes, dest):
        tmp = dest.with_suffix(".part")
        with self._get(url, stream=True) as r, open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
        if tmp.stat().st_size != expected_bytes:
            raise RuntimeError(f"{dest.name}: got {tmp.stat().st_size} bytes, expected {expected_bytes}")
        tmp.replace(dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="max tiles to download this run")
    args = parser.parse_args()

    cfg = load_config()
    load_dotenv(ROOT / ".env")
    key = os.getenv("NLS_API_KEY")
    if not key:
        raise SystemExit("NLS_API_KEY not found in .env")

    n = cfg["nls"]
    client = NLSClient(n["api_base"], key, n["poll_seconds"])
    out_dir = path(cfg, "dem_raw_dir")
    tiles = tile_bboxes(cfg["aoi"]["bbox"], n["tiles_x"], n["tiles_y"])

    done = 0
    for name, bbox in tiles.items():
        dest = out_dir / f"dem2m_{name}.tif"
        if dest.exists():
            print(f"{name}: on disk, skipped")
            continue
        if args.limit is not None and done >= args.limit:
            break
        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / 1e6
        print(f"{name}: {bbox} ({area:.1f} km2) submitting...", flush=True)
        url, size = client.run_bbox_job(n["dem_process"], bbox)
        client.download(url, size, dest)
        print(f"{name}: saved {dest.name} ({size / 1e6:.1f} MB)")
        done += 1
        time.sleep(n["pause_between_jobs_seconds"])

    tile_paths = [out_dir / f"dem2m_{t}.tif" for t in tiles]
    have = sum(p.exists() for p in tile_paths)
    print(f"{have}/{len(tiles)} tiles on disk in {out_dir}")
    if have < len(tiles):
        return

    dem_path = path(cfg, "dem_dir") / "dem2m_aoi.tif"
    if dem_path.exists():
        print(f"{dem_path.name} exists, mosaic skipped (delete it to rebuild)")
    else:
        mosaic(tile_paths, cfg["aoi"]["bbox"], dem_path)
    check_dem(dem_path, cfg)


def mosaic(tile_paths, bbox, dest):
    # Tiles share the 2 m grid, so each is written straight into its window: no resampling.
    # No floating-point predictor: the WhiteboxTools GeoTIFF reader does not support it.
    x0, y0, x1, y1 = bbox
    width, height = round((x1 - x0) / RES), round((y1 - y0) / RES)
    profile = dict(
        driver="GTiff", dtype="float32", count=1, crs="EPSG:3067", nodata=-9999.0,
        width=width, height=height, transform=from_origin(x0, y1, RES, RES),
        tiled=True, blockxsize=512, blockysize=512, compress="deflate",
        BIGTIFF="IF_SAFER",
    )
    tmp = dest.with_suffix(".part.tif")
    with rasterio.open(tmp, "w", **profile) as dst:
        dst.write(np.full((height, width), -9999.0, dtype="float32"), 1)
        for p in tile_paths:
            with rasterio.open(p) as src:
                if src.res != (RES, RES) or src.crs.to_epsg() != 3067:
                    raise RuntimeError(f"{p.name}: unexpected grid {src.res} {src.crs}")
                win = from_bounds(*src.bounds, transform=dst.transform)
                win = win.round_offsets().round_lengths()
                dst.write(src.read(1), 1, window=win)
    tmp.replace(dest)
    print(f"Mosaic written: {dest} ({dest.stat().st_size / 1e6:.0f} MB)")


def check_dem(dem_path, cfg):
    with rasterio.open(dem_path) as src:
        b = list(src.bounds)
        print(f"Size {src.width} x {src.height}, res {src.res}, bounds {[int(v) for v in b]}")
        if b != [float(v) for v in cfg["aoi"]["bbox"]]:
            raise RuntimeError("DEM bounds do not match config aoi.bbox")
        nodata = 0
        zmin, zmax = np.inf, -np.inf
        for _, win in src.block_windows(1):
            a = src.read(1, window=win, masked=True)
            nodata += int(a.mask.sum())
            if a.count():
                zmin, zmax = min(zmin, a.min()), max(zmax, a.max())
        print(f"Nodata pixels: {nodata}; heights {zmin:.2f} to {zmax:.2f} m (N2000)")

        f = 8
        z = src.read(1, out_shape=(src.height // f, src.width // f),
                     resampling=Resampling.average, masked=True).filled(np.nan)
        ext = [b[0], b[2], b[1], b[3]]

    dy, dx = np.gradient(z, RES * f)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az, alt = np.radians(315), np.radians(45)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)

    catchment = gpd.read_file(path(cfg, "aoi_dir") / "lake_catchment.gpkg")
    fig, ax = plt.subplots(figsize=(8, 9))
    ax.imshow(hs, cmap="gray", extent=ext)
    im = ax.imshow(z, cmap="terrain", alpha=0.45, extent=ext)
    catchment.boundary.plot(ax=ax, color="k", lw=1.2)
    plt.colorbar(im, ax=ax, shrink=0.6, label="Elevation (m, N2000)")
    ax.set_title("NLS 2 m DEM over AOI (16 m display), SYKE lake catchment outlined", fontsize=9)
    ax.ticklabel_format(style="plain")
    ax.tick_params(labelsize=7)
    plt.tight_layout()
    out = path(cfg, "outputs") / "figures" / "dem_aoi_overview.png"
    out.parent.mkdir(exist_ok=True)
    plt.savefig(out, dpi=130)
    print(f"Figure: {out}")


if __name__ == "__main__":
    main()

# src/01_dem_download.py
"""Download the NLS 2 m DEM for the AOI bbox as tiles via the OGC API Processes service.

Usage:
    python src/01_dem_download.py            download all tiles not yet on disk
    python src/01_dem_download.py --limit 1  download only the first missing tile
"""
import argparse
import os
import time

import requests
from dotenv import load_dotenv

from utils import ROOT, load_config, path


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

    have = sum((out_dir / f"dem2m_{t}.tif").exists() for t in tiles)
    print(f"{have}/{len(tiles)} tiles on disk in {out_dir}")


if __name__ == "__main__":
    main()

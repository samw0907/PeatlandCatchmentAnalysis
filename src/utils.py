# src/utils.py
from pathlib import Path

import numpy as np
import rasterio
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(cfg, key):
    p = ROOT / cfg["paths"][key]
    p.mkdir(parents=True, exist_ok=True)
    return p


# GTK/Luke peatland site type codes (last 3 digits; 2xxx undrained, 3xxx drained)
GROUPS = {
    "korpi": [11, 12, 13, 21, 31, 32, 47, 51, 55],
    "rame": [45, 46, 52, 53, 54, 62, 63, 71, 82, 83, 91, 102],
    "neva": [22, 41, 42, 43, 44, 61, 64, 81, 101, 103],
    "turvekangas": [14, 33, 56, 72, 92],
    "peatfield": [120, 130],
    "mineral": [140],
}
FERTILITY = {"rich": range(11, 48), "medium": range(51, 65), "poor": range(71, 104)}


def on_grid(src_path, transform, shape, dtype, band=1, fill=0):
    # Exact nearest-neighbour upsampling: source pixels are whole multiples of the 2 m grid.
    with rasterio.open(src_path) as src:
        res = src.res[0]
        k = int(round(res / transform.a))
        x0, y0 = transform.c, transform.f
        col0 = int(np.floor((x0 - src.bounds.left) / res))
        row0 = int(np.floor((src.bounds.top - y0) / res))
        nr = -(-shape[0] // k) + 2
        nc = -(-shape[1] // k) + 2
        a = src.read(band, window=rasterio.windows.Window(col0, row0, nc, nr), boundless=True,
                     fill_value=fill)
        nod = src.nodata
    if nod is not None:
        a = np.where(a == nod, fill, a)
    dx = int(round((x0 - (src.bounds.left + col0 * res)) / transform.a))
    dy = int(round(((src.bounds.top - row0 * res) - y0) / transform.a))
    a = np.repeat(np.repeat(a, k, axis=0), k, axis=1)
    return a[dy:dy + shape[0], dx:dx + shape[1]].astype(dtype)

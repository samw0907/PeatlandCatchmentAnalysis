# src/02a_conditioning_demo.py
"""Teaching demo on a small patch: raw vs filled vs breached DEM, and the D8 flow
accumulation each one produces. Not part of the main pipeline.

Output: data/work/conditioning_demo/*.tif, outputs/figures/conditioning_demo.png
"""
import matplotlib
import numpy as np
import rasterio
import whitebox
from matplotlib.colors import LogNorm
from rasterio.windows import from_bounds

from utils import load_config, path

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PATCH = (376000, 7027300, 378000, 7029300)
BREACH_DIST_CELLS = 100


def hillshade(z, res=2.0):
    dy, dx = np.gradient(z, res)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az, alt = np.radians(315), np.radians(45)
    return np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)


def read(p):
    with rasterio.open(p) as src:
        return src.read(1, masked=True).filled(np.nan)


def main():
    cfg = load_config()
    work = path(cfg, "data") / "work" / "conditioning_demo"
    work.mkdir(parents=True, exist_ok=True)
    f = {k: str(work / f"{k}.tif") for k in
         ["raw", "filled", "breached", "sink_depth", "noflow",
          "d8_filled", "d8_breached", "acc_filled", "acc_breached"]}

    with rasterio.open(path(cfg, "dem_dir") / "dem2m_aoi.tif") as src:
        win = from_bounds(*PATCH, transform=src.transform).round_offsets().round_lengths()
        profile = src.profile | dict(width=int(win.width), height=int(win.height),
                                     transform=src.window_transform(win))
        with rasterio.open(f["raw"], "w", **profile) as dst:
            dst.write(src.read(1, window=win), 1)

    wbt = whitebox.WhiteboxTools()
    wbt.set_verbose_mode(False)
    wbt.find_no_flow_cells(f["raw"], f["noflow"])
    wbt.depth_in_sink(f["raw"], f["sink_depth"], zero_background=True)
    wbt.fill_depressions(f["raw"], f["filled"], fix_flats=True)
    wbt.breach_depressions_least_cost(f["raw"], f["breached"], dist=BREACH_DIST_CELLS, fill=True)
    for k in ("filled", "breached"):
        wbt.d8_pointer(f[k], f[f"d8_{k}"])
        wbt.d8_flow_accumulation(f[f"d8_{k}"], f[f"acc_{k}"], out_type="cells", pntr=True)

    raw, filled, breached = read(f["raw"]), read(f["filled"]), read(f["breached"])
    sink = read(f["sink_depth"])
    noflow = np.nan_to_num(read(f["noflow"])) > 0
    d_fill, d_breach = filled - raw, breached - raw
    acc_f, acc_b = read(f["acc_filled"]), read(f["acc_breached"])

    n = raw.size
    print(f"Patch {PATCH}, {raw.shape[1]} x {raw.shape[0]} px")
    print(f"No-flow cells in raw DEM (pits/flats): {noflow.sum()} ({100 * noflow.mean():.2f}%)")
    print(f"Pixels in depressions: {(sink > 0).sum()} ({100 * (sink > 0).mean():.1f}%), "
          f"deepest {np.nanmax(sink):.2f} m")
    for name, d in [("Fill", d_fill), ("Breach", d_breach)]:
        ch = np.abs(d) > 0.001
        print(f"{name}: changed {ch.sum()} px ({100 * ch.sum() / n:.1f}%), "
              f"raised max {np.nanmax(d):.2f} m, lowered max {-np.nanmin(d):.2f} m, "
              f"mean |change| where changed {np.nanmean(np.abs(d[ch])):.3f} m")

    ext = [PATCH[0], PATCH[2], PATCH[1], PATCH[3]]
    hs = hillshade(raw)
    fig, axes = plt.subplots(2, 3, figsize=(15, 10.5))
    panels = [
        ("Raw DEM hillshade", hs, dict(cmap="gray")),
        ("Depressions in raw DEM: depth (m)", np.where(sink > 0, sink, np.nan),
         dict(cmap="Blues", vmin=0, vmax=np.nanpercentile(sink[sink > 0], 99))),
        ("Filling: height raised (m)", np.where(d_fill > 0.001, d_fill, np.nan),
         dict(cmap="Reds", vmin=0, vmax=np.nanpercentile(d_fill[d_fill > 0.001], 99))),
        ("Breaching: height changed (m), red = cut down, blue = raised",
         np.where(np.abs(d_breach) > 0.001, d_breach, np.nan),
         dict(cmap="RdBu", vmin=-0.3, vmax=0.3)),
        ("Flow accumulation after FILLING (cells, log)", acc_f, dict(cmap="viridis", norm=LogNorm(1, np.nanmax(acc_f)))),
        ("Flow accumulation after BREACHING (cells, log)", acc_b, dict(cmap="viridis", norm=LogNorm(1, np.nanmax(acc_b)))),
    ]
    for ax, (title, arr, kw) in zip(axes.flat, panels):
        if title.startswith("Raw"):
            ax.imshow(arr, extent=ext, **kw)
        else:
            ax.imshow(hs, cmap="gray", extent=ext, alpha=0.5)
            im = ax.imshow(arr, extent=ext, **kw)
            plt.colorbar(im, ax=ax, shrink=0.7)
        ax.set_title(title, fontsize=10)
        ax.set_xticks([])
        ax.set_yticks([])
    plt.suptitle("Conditioning demo, 2 x 2 km patch (2 m DEM)", fontsize=12)
    plt.tight_layout()
    out = path(cfg, "outputs") / "figures" / "conditioning_demo.png"
    plt.savefig(out, dpi=110)
    print(f"Figure: {out}")


if __name__ == "__main__":
    main()

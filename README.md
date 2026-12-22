# Peatland Catchment Restoration Prioritisation | Ostrobothnia, Finland

Where in a lake catchment would peatland restoration do the most good? This project builds
a reproducible answer for the Lestijärvi lake catchment (363 km², Central Ostrobothnia).
It goes from a 2 m LiDAR elevation model to a ranked shortlist of sub-catchments, using
open Finnish data and Sentinel-2.

**Pipeline:** NLS 2 m DEM → hydrological conditioning and D8 flow routing → 169
catchment units → peatland, drainage and land use per unit → Sentinel-2 condition
relative to intact mire → weighted priority index with weight sensitivity analysis.

![Restoration priority](docs/figures/priority.png)

## Key results

- **Peat and drainage.** Peat covers 45% of the catchment's land (129 km²). 69% of the
  mire area is drained, and ditch density is 110 m/ha.
- **Catchment check.** The delineated lake catchment is within 0.8% of the official SYKE
  catchment area (IoU 0.97).
- **What Sentinel-2 can see.** Drained mire is clearly greener and more wooded than
  intact mire of the same type. This "NDVI excess" agrees with the independent map data:
  r = 0.55 with drained share and r = −0.59 with GTK mire naturalness.
- **What it can't see.** An optical moisture index cannot detect ground wetness under
  dense canopy. Drained and undrained mire separate by 0.02–0.04 NDMI on open and sparse
  mire, but by less than 0.006 once NDVI is above 0.75. That covers 78% of the drained peat.
- **Robust priorities.** Six units rank in the top 10% in more than half of 10,000
  random weightings (79, 53, 68, 47, 51, 123). Nine are in the top 10% under all three
  weight scenarios. They are mostly in the south-west and south of the catchment: heavily
  drained, nutrient-poor peat that still carries mire vegetation, often next to
  remaining near-natural mire.

## Study area

Lestijärvi is a 65 km² lake in the Ostrobothnian peatland belt. Its catchment is a mix
of forestry-drained peatland, mineral-soil forest and a few remaining open mires. The area
of interest is the SYKE lake catchment plus a 2 km buffer, in EPSG:3067 (ETRS-TM35FIN).

![DEM overview](docs/figures/dem_aoi_overview.png)

## Method

### 1. Elevation data (`src/00_aoi_setup.py`, `src/01_dem_download.py`)
- **DEM:** NLS 2 m DEM, downloaded through the NLS OGC API Processes service as 12 bbox
  tiles and mosaicked to 14,200 × 16,150 cells.
- **Catchment:** the SYKE lake catchment is traced from level-5 catchment units over WFS
  (366.2 km²).

### 2. Conditioning and flow routing (`src/02_flow_routing.py`, WhiteboxTools 2.4.0)
At 2 m, road embankments act as dams and lakes are flat, hydro-flattened surfaces. Both
break standard flow routing. The approach follows Lindsay (2016), Lidberg et al. (2017,
2019) and Niemi (2021). Steps:

1. **Burn culverts.** Mapped NLS streams are burned through roads (40 m width).
2. **Mask lakes.** NLS lakes are set to nodata, so the breaching step doesn't search
   across flat water.
3. **Least-cost breaching** (distance 100 cells, max cost 50). The cost cap is calibrated
   so that culvert crossings breach, while esker kettle holes are filled rather than cut
   through.
4. **Reinsert lakes** at their lowest shoreline level.
5. **Fill** the remaining depressions, with flat fixing.
6. **Route flow:** D8 flow directions, flow accumulation, and streams at a 2 ha
   threshold (Lidberg et al. 2019).

**Validation:** the outlet's upstream area is 363.13 km², against 366.24 km² from SYKE
(−0.8%). The main difference is 3.8 km² of flat, ditched peat near the outlet, where
ditches control the divide.

![Flow accumulation](docs/figures/flow_accumulation.png)

### 3. Catchment units (`src/03_catchments.py`)
- **Units:** stream-link sub-catchments for links of at least 1 km². Lakes of 10 ha or
  more form unit boundaries, with shoreline inter-basins between them. Units under
  0.1 km² are merged into a neighbour.
- **Result:** 169 units, median 1.46 km². Each records its downstream unit.
- **Check:** units nest 98% (median) inside SYKE level-5 units.

![Catchment units](docs/figures/catchment_units.png)

### 4. Peatland, drainage and land use (`src/04_landuse_stats.py`)
- **Peatland site types:** GTK/Luke Peatland site types of Finland 2023 (10 m), grouped by
  - drainage status
  - mire group: korpi (spruce mires), räme (pine bogs), neva (open mires), turvekangas
    (drained peatland forest) and peat fields
  - fertility
- **Other sources:**
  - CORINE 2018
  - NLS ditch density (narrow watercourses under 2 m wide)
  - GTK mire naturalness polygons
- **Resampling:** rasters are upsampled exactly to the 2 m unit grid by repeating pixels.
  Nearest-neighbour warping created false overlap between the drained and undrained
  layers.
- **Cross-checks between sources:** r = 0.93 for GTK vs CORINE peat, 0.84 for GTK
  drainage vs naturalness-polygon drainage, and 0.90 for drained peat vs ditch density.

![Land use per unit](docs/figures/unit_landuse.png)

### 5. Sentinel-2 condition (`src/05_s2_condition.py`, Google Earth Engine)
- **Composite:** Sentinel-2 L2A, 15 June – 31 August, 2021–2025, median. Clouds are
  masked with Cloud Score+ (cs_cdf ≥ 0.6), leaving a median of 97 clear acquisitions per
  pixel. Only MGRS tile 35VLL is used: the area lies where three tiles overlap, and using
  all of them counts every pass two or three times.
- **Indices:** NDVI (greenness) and NDMI (moisture, B8A/B11).
- **Reference curves:** under trees, NDMI mostly measures canopy water. So for each mire
  group, a reference curve NDMI = f(NDVI) is built from *undrained* pixels, as binned
  medians.
- **Moisture anomaly:** observed NDMI minus the reference value at the same greenness.
  Negative means drier than intact mire that looks the same.
- **NDVI excess:** observed NDVI minus the intact median for that mire group.
- **Per-unit values:** the moisture anomaly is kept only on open and sparse mire
  (NDVI < 0.75) and flagged as low confidence. NDVI excess is the main condition
  indicator.

![Sentinel-2 condition](docs/figures/s2_condition.png)

### 6. Prioritisation (`src/06_prioritise.py`)
A weighted additive index. Each indicator is scaled 0–1 (min-max, after clipping at the
5th and 95th percentiles).

| Group | Indicators |
|---|---|
| Need | drained share of mire; NDVI excess on drained mire |
| Feasibility | nutrient-poor share of drained mire (low timber value); share of drained mire still mire vegetation (not turvekangas) |
| Benefit | drained mire area; lake position (1 = drains first into Lestijärvi, 0.5 = through another lake, which buffers); near-natural mire area in the unit |

**Scenarios.** The main ranking uses equal group weights. Two alternatives are reported
alongside:

| Scenario | Need / Feasibility / Benefit |
|---|---|
| Equal (main) | 1/3 / 1/3 / 1/3 |
| Need first | 0.5 / 0.2 / 0.3 |
| Water protection | 0.35 / 0.25 / 0.4 |

**Sensitivity test.** 10,000 indicator weightings are drawn uniformly from all possible
combinations (Dirichlet), including the low-confidence moisture indicator. For each unit
we report its median rank and the share of runs in which it lands in the top 10%.

**Top 10% (main scenario).** Full table: [docs/results/unit_priority.csv](docs/results/unit_priority.csv).

| Rank | Unit | Score | In top 10% of random weightings | Drained share of mire | Drained mire km² | Near-natural mire km² |
|---|---|---|---|---|---|---|
| 1 | 79 | 0.76 | 82% | 97% | 0.70 | 0.39 |
| 2 | 47 | 0.71 | 56% | 83% | 0.51 | 0.62 |
| 3 | 59 | 0.71 | 32% | 91% | 0.67 | 0.00 |
| 4 | 42 | 0.70 | 46% | 95% | 0.81 | 0.00 |
| 5 | 51 | 0.70 | 53% | 96% | 1.10 | 0.00 |
| 6 | 103 | 0.69 | 25% | 85% | 0.59 | 0.09 |
| 7 | 52 | 0.68 | 50% | 47% | 0.73 | 1.47 |
| 8 | 123 | 0.68 | 50% | 97% | 1.38 | 0.00 |
| 9 | 54 | 0.68 | 28% | 73% | 1.07 | 0.00 |
| 10 | 108 | 0.68 | 36% | 51% | 0.84 | 1.53 |
| 11 | 68 | 0.66 | 62% | 88% | 0.79 | 0.22 |
| 12 | 36 | 0.66 | 44% | 83% | 2.28 | 0.73 |
| 13 | 169 | 0.65 | 25% | 70% | 3.02 | 0.18 |
| 14 | 145 | 0.65 | 47% | 89% | 1.34 | 0.00 |
| 15 | 53 | 0.65 | 68% | 50% | 0.82 | 1.26 |
| 16 | 50 | 0.65 | 38% | 97% | 1.38 | 0.00 |
| 17 | 89 | 0.65 | 12% | 65% | 0.50 | 0.00 |

Scores are tightly packed (0.76 to 0.65 across the top 17). The robustness columns
matter more than the exact order.

## Limitations

- **Moisture under canopy.** Optical moisture (NDMI) cannot see ground wetness under
  dense canopy, even after the greenness adjustment. On open mire, very dry values can
  also come from natural bog surfaces (hummocks, lichen), not only from drainage. A
  radar- or OPTRAM-based wetness layer would be the next step.
- **Ditch-controlled divides.** On flat, ditched peat the catchment divide follows the
  ditches, and a 2 m DEM resolves it only partly. This is the 3.8 km² difference from
  SYKE near the outlet.
- **Map vintages.** The site-type map (2023), CORINE (2018) and the Sentinel-2 window
  (2021–2025) are not from the same year. Recent ditch blocking or new ditching is only
  partly captured.
- **Weights are judgement calls.** The sensitivity analysis quantifies how much rank
  depends on them, but it does not remove the judgement.
- **Unit-level screening only.** The ranking screens units. It is not a site plan: field
  checks, landowner situation and detailed ditch-blocking design come next.
- **Large units.** Some shoreline units are big (up to 8.6 km²); splitting them would
  sharpen the ranking.

## Possible extensions
- Spatial prioritisation with Zonation, to handle connectivity between restored and
  intact mire.
- A wetness layer that works under canopy: Sentinel-1 radar, or OPTRAM for change over
  time (drying rate between early and late summer).
- Mapping individual ditches from the 2 m DEM, to estimate the length of ditch to block
  per unit.

## Running it

Requirements: Python (developed on 3.14, Windows), several GB of free disk space for
the DEM and intermediate rasters, and a Google Earth Engine account with a registered
Cloud project.

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

1. **NLS API key** (free, from the National Land Survey): put it in `.env` as
   `NLS_API_KEY=...`. It is used for the DEM and the topographic vectors.
2. **GTK/Luke peatland site type rasters:** order them free from GTK Hakku (product
   "Suotyypit ja turvekankaat", location 229). Place
   `suotyypit_ja_turvekankaat_{ojitettu,ojittamaton}.tif` (with their `.vat.dbf`) in
   `data/raw/gtk/`.
3. **Earth Engine:** run `earthengine authenticate` once, and set your project ID in
   `config.yaml` (`s2.gee_project`).
4. **Run the scripts in order**, from `src/`. All paths and parameters are in
   `config.yaml`.

| Script | Does | Runtime |
|---|---|---|
| `00_aoi_setup.py` | SYKE lake catchment and buffered area of interest | < 1 min |
| `01_dem_download.py` | NLS DEM tiles and mosaic (about 0.9 GB) | depends on the NLS job queue |
| `02_flow_routing.py` | NLS vectors, conditioning, D8, streams, validation | about 20 min |
| `03_catchments.py` | Catchment units | about 4 min |
| `04_landuse_stats.py` | CORINE fetch (first run, 273 MB), GTK, ditches, naturalness | about 1 min |
| `05_s2_condition.py` | Sentinel-2 composite (Earth Engine) and condition | about 25 min |
| `06_prioritise.py` | Ranking, scenarios, sensitivity | seconds |

`02a_conditioning_demo.py` is a small teaching demo comparing fill and breach on a
2 × 2 km patch.

Outputs go to `data/` and `outputs/` (both gitignored). The figures and the priority
table above are copies in `docs/`.

## Data and licences

| Data | Source | Licence |
|---|---|---|
| Elevation model 2 m, Topographic Database (lakes, streams, roads) | National Land Survey of Finland | CC BY 4.0 |
| Catchment division, CORINE Land Cover 2018 | Finnish Environment Institute (SYKE) | CC BY 4.0 |
| Peatland site types of Finland 2023 | Geological Survey of Finland (GTK) and Natural Resources Institute Finland (Luke) | CC BY 4.0 |
| Mire naturalness classification | GTK | GTK open data licence (CC BY 4.0) |
| Sentinel-2 L2A, Cloud Score+ | Copernicus / ESA, via Google Earth Engine | Copernicus open data terms |

Contains modified Copernicus Sentinel data 2021–2025. Contains data from the National Land
Survey of Finland, the Finnish Environment Institute and the Geological Survey of Finland.

## References
- Lidberg, W., Nilsson, M., Lundmark, T., Ågren, A. M. (2017). Evaluating preprocessing
  methods of digital elevation models for hydrological modelling. *Hydrological
  Processes* 31, 4660–4668.
- Lidberg, W. et al. (2019). *Hydrology and Earth System Sciences Discussions*,
  hess-2019-34 (stream initiation thresholds on high-resolution DEMs; 2 ha optimum).
- Lindsay, J. B. (2016). Efficient hybrid breaching-filling sink removal methods for flow
  path enforcement in digital elevation models. *Hydrological Processes* 30, 846–857.
- Niemi, M. T. (2021). *Silva Fennica* 55(5), article 10557.
- Burdun, I. et al. (2020). Satellite determination of peatland water table temporal
  dynamics by localizing representative pixels of a SWIR-based moisture index.
  *Remote Sensing of Environment* 242, 111736.
- Pasquarella, V. J. et al. (2023). Comprehensive quality assessment of optical satellite
  imagery using weakly supervised video learning (Cloud Score+). CVPR Workshops.

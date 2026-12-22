# Peatland Catchment Restoration Prioritisation | Ostrobothnia, Finland

Where in a lake catchment would peatland restoration do the most good? This project
answers that for the Lestijärvi lake catchment (363 km², Central Ostrobothnia) with a
reproducible screening pipeline built only on open data:

- the National Land Survey of Finland's 2 m LiDAR elevation model
- the Finnish peatland site-type and land-cover maps
- five summers of Sentinel-2 imagery

It delineates 169 sub-catchments, measures how much drained peat each one holds, how
degraded that peat looks from space, how feasible it is to restore and how directly it
drains into the lake. It then ranks the sub-catchments, with a test of how much the
ranking depends on the weights chosen. The practical use is screening: narrowing a
catchment down to a robust shortlist of places worth field checks and restoration
planning.

## Key numbers

| | |
|---|---|
| Lake catchment | 363 km² (286 km² land, 76 km² lakes; Lestijärvi itself 65 km²) |
| Elevation data | NLS 2 m LiDAR DEM, 14,200 × 16,150 cells |
| Agreement with the official SYKE catchment | area −0.8%, overlap (IoU) 0.97 |
| Catchment units | 169 stream-link sub-catchments, median 1.46 km² |
| Peat | 129 km² (45% of land), of which 69% of mire area drained |
| Ditch density | 110 m/ha |
| Sentinel-2 | 254 scenes, summers 2021–2025, median 97 clear views per pixel |
| Priority units | 17 in the top 10%; 6 robust under most weightings |

## Key findings

- **Drainage dominates.** Most of the catchment's mire has been ditched for forestry.
  The intact mire that remains is concentrated in the south-west.
- **The delineation holds up.** It matches the official SYKE catchment to within 0.8%.
  The only notable difference is a 3.8 km² strip of flat, ditched peat where ditches
  decide the divide.
- **What Sentinel-2 can see.** Drained mire is clearly greener and more wooded than
  intact mire of the same type. This "NDVI excess" agrees with independent map data:
  r = 0.55 with drained share and r = −0.59 with GTK mire naturalness.
- **What it can't see.** Optical moisture (NDMI) only detects drainage on open and
  sparse mire. Under dense canopy, which covers 78% of the drained peat, drained and
  intact mire look the same.
- **Robust priorities.** Six units stay in the top 10% in more than half of 10,000
  random weightings: 79, 53, 68, 47, 51 and 123. The best, unit 79, is in the top 10% in
  82% of runs. Typical priority units are heavily drained, nutrient-poor peat that still
  carries mire vegetation, often next to remaining near-natural mire and draining
  directly to the lake.

## Headline figures

**1. The catchment.** Drained peat (orange) covers most of the catchment's mire. The
undrained mire that remains (green) is concentrated in the south-west.

![Overview map](docs/figures/overview_map.png)

**2. Restoration priority.** On the left, the score map with the top 17 units outlined
and numbered by rank. In the middle, how often each unit lands in the top 10% across
10,000 random weightings. On the right, what drives each top unit's score.

![Restoration priority](docs/figures/priority.png)

**3. Source, pathway, receptor for the top unit.** Unit 79's drained, densely ditched
peat (source) drains along a 15 km flow path (pathway) into Lestijärvi (receptor).

![Source pathway receptor](docs/figures/source_pathway_receptor.png)

## Background and motivation

More than half of Finland's original mire area has been drained, most of it for
forestry between the 1960s and 1980s. Drainage lowers the water table: the peat
oxidises and releases carbon, trees move onto former open mire, and mire habitats are
lost. Drained peatland also exports nutrients, suspended solids and dissolved organic
carbon to streams and lakes, which contributes to the browning and eutrophication of
Finnish lakes.

Restoration, mostly by blocking or filling ditches to raise the water table, is now
driven by three things:
- the EU Nature Restoration Regulation
- Finland's Helmi habitats programme
- water protection and climate goals

Resources are limited, so planners need to know *where* restoration pays off most.

This project uses a **source–pathway–receptor** framing from water protection:
- **Source:** drained peat that releases water, nutrients and carbon.
- **Pathway:** the ditch and stream network that carries them.
- **Receptor:** the lake that receives them.

A catchment unit is a strong restoration candidate when:
1. the source is large and degraded (need),
2. restoration is likely to succeed at low cost (feasibility), and
3. the gain reaches the lake directly or supports remaining intact mire (benefit).

## Study area and data

Lestijärvi is a 65 km² lake in the Ostrobothnian peatland belt (63.5°N, 24.7°E). Its
catchment is a mix of forestry-drained peatland, mineral-soil forest, a few remaining
open mires and small areas of farmland and peat fields. The area of interest is the
SYKE lake catchment plus a 2 km buffer. Everything is in EPSG:3067 (ETRS-TM35FIN).

| Data | Resolution | Date | Source and access | Licence |
|---|---|---|---|---|
| Elevation model 2 m | 2 m grid, LiDAR | scanning year varies by map sheet | National Land Survey of Finland (NLS), OGC API Processes: `avoin-paikkatieto.maanmittauslaitos.fi/tiedostopalvelu/ogcproc/v1/` (free API key) | CC BY 4.0 |
| Topographic Database: lakes, streams and ditches, roads | vector, 1:5,000–1:10,000 | accessed Dec 2026 | NLS, OGC API Features: `avoin-paikkatieto.maanmittauslaitos.fi/maastotiedot/features/v1` | CC BY 4.0 |
| Catchment division (5 levels) | vector, from a 10 m DEM | current | Finnish Environment Institute (SYKE), WFS: `paikkatiedot.ymparisto.fi/geoserver/inspire_hy/wfs` | CC BY 4.0 |
| CORINE Land Cover 2018, Finland | 20 m | 2018 | SYKE: `wwwd3.ymparisto.fi/d3/Static_rs/spesific/clc2018_fi20m.zip` | CC BY 4.0 |
| Peatland site types of Finland 1.0 | 10 m | 2023 | Geological Survey of Finland (GTK) and Natural Resources Institute Finland (Luke), via GTK Hakku: `hakku.gtk.fi` | CC BY 4.0 |
| Mire naturalness classification | vector polygons | current | GTK, ArcGIS REST: `gtkdata.gtk.fi/arcgis/rest/services/Turvevarat/Soiden_luonnontilaisuusluokitus/MapServer/0` | CC BY 4.0 |
| Sentinel-2 L2A (harmonised) | 10 m / 20 m | 15 Jun – 31 Aug, 2021–2025 | Copernicus/ESA via Google Earth Engine: `COPERNICUS/S2_SR_HARMONIZED` | Copernicus open data terms |
| Cloud Score+ | 10 m | as Sentinel-2 | Google, via Earth Engine: `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` | see the Earth Engine data catalogue |

Contains modified Copernicus Sentinel data 2021–2025. Contains data from the National Land
Survey of Finland, the Finnish Environment Institute and the Geological Survey of Finland.

## Method

### 1. Elevation data (`src/00_aoi_setup.py`, `src/01_dem_download.py`)
- **DEM:** the NLS 2 m DEM, downloaded as 12 bbox tiles through the NLS OGC API Processes
  service and mosaicked.
- **Catchment:** the SYKE lake catchment is traced from level-5 catchment units over WFS
  (366.2 km²).

![DEM overview](docs/figures/dem_aoi_overview.png)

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
(−0.8%). The derived streams lie within 10 m of a mapped NLS stream or ditch for 59% of
their cells.

![Stream network and catchment validation](docs/figures/flow_accumulation.png)

### 3. Catchment units (`src/03_catchments.py`)
- **Units:** stream-link sub-catchments for links of at least 1 km². Lakes of 10 ha or
  more form unit boundaries, with shoreline inter-basins between them. Units under
  0.1 km² are merged into a neighbour.
- **Why this size:** units of about 1–3 km² are comparable to individual ditch
  networks, and fine enough to separate drained from intact areas.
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
- **Composite:** median of 15 June – 31 August, 2021–2025. Clouds are masked with
  Cloud Score+ (cs_cdf ≥ 0.6). Only MGRS tile 35VLL is used: the area lies where three
  tiles overlap, and using all of them counts every pass two or three times.
- **Indices:** NDVI (greenness) and NDMI (moisture, B8A/B11).
- **Reference curves:** under trees, NDMI mostly measures canopy water. So for each mire
  group, a reference curve NDMI = f(NDVI) is built from *undrained* pixels, as binned
  medians.
- **Moisture anomaly:** observed NDMI minus the reference value at the same greenness.
  Negative means drier than intact mire that looks the same.
- **NDVI excess:** observed NDVI minus the intact median for that mire group.
- **Per-unit values:** NDVI excess is the main condition indicator. The moisture anomaly
  is kept only on open and sparse mire (NDVI < 0.75) and flagged as low confidence.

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

**Why these indicators.** Ditch density and the naturalness score were left out because
they largely repeat drained share (r = 0.65 and −0.76). Including them would count
drainage two or three times.

### 7. Summary figures (`src/07_summary_figures.py`)
The overview map and the source–pathway–receptor map above. The flow path is traced
along the D8 directions from the unit outlet to the lake.

## Results and validation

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

**How robust is the ranking?**
- Scores are tightly packed (0.76 to 0.65 across the top 17), so robustness matters more
  than the exact order.
- Nine units are in the top 10% under all three scenarios: 36, 42, 47, 50, 51, 59, 79,
  123 and 145.
- Rank correlation between the equal and water-protection scenarios is 0.93. Need-first
  differs most (0.74): it puts more weight on drainage extent and less on feasibility.

**How far can each step be trusted?**
- **Flow routing and units:** validated against SYKE (area −0.8%, IoU 0.97, 98% nesting).
- **Peat and drainage statistics:** three independent sources agree (r = 0.84–0.93).
- **Sentinel-2 condition:** checked against intact mire of the same type. Drained räme
  comes out 0.07 greener than undrained räme, and drained neva 0.04 drier than undrained
  neva. Under dense canopy the moisture signal disappears (difference under 0.006), which
  is why it was given weight 0 in the main ranking.
- **A caution from the checks:** some of the driest open-mire values come from bogs that
  GTK maps as undrained but that sit in partly ditched mire complexes. Natural dry bog
  surfaces and nearby ditching can look alike.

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
| `07_summary_figures.py` | Overview and source–pathway–receptor figures | about 1 min |

`02a_conditioning_demo.py` is a small teaching demo comparing fill and breach on a
2 × 2 km patch.

Outputs go to `data/` and `outputs/` (both gitignored). The figures and the priority
table in this README are copies in `docs/`.

## References

Methods and tools
- Gorelick, N. et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for
  everyone. *Remote Sensing of Environment* 202, 18–27.
- Lidberg, W., Nilsson, M., Lundmark, T., Ågren, A. M. (2017). Evaluating preprocessing
  methods of digital elevation models for hydrological modelling. *Hydrological
  Processes* 31, 4660–4668.
- Lidberg, W. et al. (2019). *Hydrology and Earth System Sciences Discussions*,
  hess-2019-34 (stream initiation thresholds on high-resolution DEMs; 2 ha optimum).
- Lindsay, J. B. (2016). Whitebox GAT: A case study in geomorphometric analysis.
  *Computers & Geosciences* 95, 75–84. (WhiteboxTools)
- Lindsay, J. B. (2016). Efficient hybrid breaching-filling sink removal methods for flow
  path enforcement in digital elevation models. *Hydrological Processes* 30, 846–857.
- Niemi, M. T. (2021). *Silva Fennica* 55(5), article 10557.
- Burdun, I. et al. (2020). Satellite determination of peatland water table temporal
  dynamics by localizing representative pixels of a SWIR-based moisture index.
  *Remote Sensing of Environment* 242, 111736.
- Pasquarella, V. J. et al. (2023). Comprehensive quality assessment of optical satellite
  imagery using weakly supervised video learning (Cloud Score+). CVPR Workshops.

Datasets: see the table in [Study area and data](#study-area-and-data).

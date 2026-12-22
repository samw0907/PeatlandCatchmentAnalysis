# Peatland Catchment Restoration Prioritisation | Ostrobothnia, Finland

This project develops a reproducible, open-data workflow for prioritising peatland
restoration at sub-catchment scale. It is applied to the catchment of Lake Lestijärvi
(363 km², Central Ostrobothnia), one of the most extensively drained peatland regions in
Finland. The workflow combines:

- hydrological analysis of the National Land Survey of Finland (NLS) 2 m LiDAR digital
  elevation model (DEM)
- national peatland site-type and land-cover data
- a multi-year Sentinel-2 composite

The catchment is partitioned into 169 hydrologically defined units. Each unit is
characterised by the extent and type of its drained peat, its spectral condition
relative to undrained reference mire, indicators of restoration feasibility, and its
hydrological connection to the lake. The units are ranked with a multi-criteria index,
and the robustness of the ranking to the choice of weights is tested by Monte Carlo
simulation. The output is intended as a screening tool: a defensible shortlist of
sub-catchments to prioritise for field survey and restoration planning.

## Key numbers

| | |
|---|---|
| Lake catchment | 363 km² (286 km² land, 76 km² lakes; Lestijärvi 65 km²) |
| Elevation data | NLS 2 m LiDAR DEM, 14,200 × 16,150 cells |
| Agreement with the SYKE catchment division | area −0.8%, IoU 0.97 |
| Catchment units | 169 stream-link sub-catchments, median 1.46 km² |
| Peat | 129 km² (45% of land area); 69% of the mire area is drained |
| Ditch density | 110 m/ha |
| Sentinel-2 | 254 scenes (June–August 2021–2025); median 97 cloud-free observations per pixel |
| Priority units | 17 in the top 10%; 6 robust across most weightings |

## Key findings

- **Drainage is pervasive.** Most of the catchment's mire area has been drained for
  forestry. Undrained mire is largely confined to the south-western part of the
  catchment.
- **The hydrological delineation is consistent with the national reference.** The
  derived catchment area is within 0.8% of the SYKE catchment division. The main
  discrepancy is a 3.8 km² area of flat, ditched peat where the drainage divide is
  controlled by the ditch network.
- **NDVI captures drainage-induced afforestation.** Drained mire shows consistently
  higher NDVI than undrained mire of the same site type. This NDVI excess correlates
  with independent map-based measures of drainage (r = 0.55 with drained share; r = −0.59
  with GTK mire naturalness).
- **NDMI is of limited value under canopy.** Once adjusted for vegetation greenness, NDMI
  discriminates drained from undrained mire on open and sparsely treed sites. Under
  dense canopy (NDVI > 0.75, 78% of the drained peat area) the difference is
  negligible.
- **A robust set of priority units emerges.** Six units remain in the top 10% in more
  than half of 10,000 random weightings (79, 53, 68, 47, 51 and 123). The highest-ranked
  unit, 79, does so in 82% of runs. Priority units typically contain extensively drained,
  nutrient-poor peat that retains mire vegetation, often adjacent to near-natural mire
  and draining directly to the lake.

## Headline figures

**1. Study catchment.** Drained peat (orange) accounts for most of the mire area;
undrained mire (green) is concentrated in the south-west.

![Overview map](docs/figures/overview_map.png)

**2. Restoration priority.** Left: priority score, with the top 17 units outlined and
labelled by rank. Centre: proportion of 10,000 random weightings in which each unit
ranks in the top 10%. Right: contribution of the need, feasibility and benefit criteria
to the scores of the top 25 units.

![Restoration priority](docs/figures/priority.png)

**3. Source–pathway–receptor for the highest-ranked unit.** The drained and densely
ditched peat of unit 79 (source) is connected by a 15.2 km flow path (pathway) to Lake
Lestijärvi (receptor).

![Source pathway receptor](docs/figures/source_pathway_receptor.png)

## Background and motivation

More than half of Finland's original mire area has been drained, predominantly for
forestry between the 1960s and 1980s. Lowering the water table causes oxidation of the
peat and associated carbon emissions. It also promotes tree establishment on formerly
open mire and leads to the loss of mire habitats. Drained peatlands are, in addition, a
source of nutrients, suspended solids and dissolved organic carbon to receiving waters,
contributing to the eutrophication and browning of Finnish lakes.

Restoration, principally by blocking or infilling ditches to raise the water table, is
supported by several policy drivers:
- the EU Nature Restoration Regulation
- the national Helmi habitats programme
- water-protection and climate objectives

Because resources are limited, spatial prioritisation is needed to direct restoration
to where its benefits are greatest.

This project adopts the **source–pathway–receptor** framework commonly used in water
protection:
- **Source:** drained peat that releases water, nutrients and carbon.
- **Pathway:** the ditch and stream network that conveys them.
- **Receptor:** the lake that receives them.

On this basis, a catchment unit is considered a strong candidate for restoration when:
1. the source is extensive and degraded (need),
2. restoration is likely to succeed at relatively low cost (feasibility), and
3. the expected gains reach the lake directly or reinforce remaining near-natural mire
   (benefit).

## Study area and data

Lake Lestijärvi (65 km²) lies in the Ostrobothnian peatland belt (63.5°N, 24.7°E). Its
catchment comprises forestry-drained peatland, forest on mineral soils, a few remaining
open mires and small areas of agricultural land and peat fields. The area of interest is
the SYKE lake catchment with a 2 km buffer. All data are processed in EPSG:3067
(ETRS-TM35FIN).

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
- **DEM:** the NLS 2 m DEM was acquired as 12 tiles through the NLS OGC API Processes
  service and mosaicked.
- **Reference catchment:** the SYKE lake catchment was derived by tracing upstream
  through the level-5 units of the SYKE catchment division (366.2 km²).

![DEM overview](docs/figures/dem_aoi_overview.png)

### 2. Hydrological conditioning and flow routing (`src/02_flow_routing.py`, WhiteboxTools 2.4.0)
At 2 m resolution, road embankments act as artificial dams, and lakes are represented as
hydro-flattened surfaces. Both impede flow routing. The conditioning sequence follows
Lindsay (2016), Lidberg et al. (2017, 2019) and Niemi (2021):

1. **Stream burning at road crossings.** Mapped NLS watercourses are burned through road
   embankments (40 m width) to represent culverts.
2. **Lake masking.** NLS lake polygons are set to nodata, so breaching does not operate
   on flat water surfaces.
3. **Least-cost breaching** (maximum distance 100 cells, maximum cost 50). The cost cap
   is calibrated so that culvert crossings are breached, while closed depressions such
   as esker kettle holes are filled rather than incised.
4. **Lake reinsertion** at the lowest elevation of each lake's shoreline.
5. **Depression filling** of the remaining sinks, with flat resolution.
6. **Flow routing:** D8 flow directions and flow accumulation, with channels initiated
   at a 2 ha contributing area (Lidberg et al. 2019).

**Validation.** The contributing area at the lake outlet is 363.13 km², compared with
366.24 km² in the SYKE division (−0.8%). 59% of derived channel cells lie within 10 m of
a mapped NLS watercourse or ditch.

![Stream network and catchment validation](docs/figures/flow_accumulation.png)

### 3. Catchment units (`src/03_catchments.py`)
- **Definition:** stream-link sub-catchments for links with at least 1 km² contributing
  area. Lakes of 10 ha or more form unit boundaries, with shoreline inter-basins between
  them. Units smaller than 0.1 km² are merged into an adjacent unit.
- **Rationale for unit size:** units of 1–3 km² are comparable to individual ditch
  networks, and fine enough to separate drained from undrained areas.
- **Result:** 169 units, median 1.46 km². The downstream unit of each is recorded.
- **Consistency:** units are nested within SYKE level-5 units (median 98% of each unit's
  area falls within a single SYKE unit).

![Catchment units](docs/figures/catchment_units.png)

### 4. Peatland, drainage and land use (`src/04_landuse_stats.py`)
- **Peatland site types:** GTK/Luke Peatland site types of Finland 2023 (10 m), grouped by
  - drainage status
  - mire group: korpi (spruce mires), räme (pine bogs), neva (open mires), turvekangas
    (drained peatland forest) and peat fields
  - fertility class
- **Other sources:**
  - CORINE Land Cover 2018
  - ditch density from NLS narrow watercourses (under 2 m wide)
  - GTK mire naturalness polygons
- **Resampling:** categorical rasters are resampled to the 2 m unit grid by exact pixel
  replication. Nearest-neighbour warping introduced spurious overlap between the
  drained and undrained layers.
- **Cross-validation between sources:** r = 0.93 between GTK and CORINE peat extent;
  r = 0.84 between GTK drainage and naturalness-polygon drainage; r = 0.90 between
  drained peat share and ditch density.

![Land use per unit](docs/figures/unit_landuse.png)

### 5. Sentinel-2 condition (`src/05_s2_condition.py`, Google Earth Engine)
- **Composite:** per-pixel median of NDVI and NDMI (B8A/B11), 15 June – 31 August,
  2021–2025. Cloud masking uses Cloud Score+ (cs_cdf ≥ 0.6). Only MGRS tile 35VLL is
  used, because the study area lies in the overlap of three tiles and including all of
  them would duplicate acquisitions.
- **Reference curves:** under tree cover, NDMI is dominated by canopy water content. For
  each mire group, a reference relationship NDMI = f(NDVI) is therefore derived from
  undrained pixels (binned medians).
- **Moisture anomaly:** the deviation of observed NDMI from this reference at the same
  NDVI. Negative values indicate drier conditions than undrained mire of similar
  greenness.
- **NDVI excess:** observed NDVI minus the undrained median for the same mire group.
- **Unit-level indicators:** NDVI excess is the primary condition indicator. The moisture
  anomaly is aggregated only over open and sparsely treed mire (NDVI < 0.75) and treated
  as low confidence.

![Sentinel-2 condition](docs/figures/s2_condition.png)

### 6. Prioritisation (`src/06_prioritise.py`)
A weighted linear combination of indicators, each normalised to 0–1 (min-max scaling
after clipping at the 5th and 95th percentiles).

| Criterion | Indicators |
|---|---|
| Need | drained share of mire; NDVI excess on drained mire |
| Feasibility | nutrient-poor share of drained mire (low timber value); share of drained mire retaining mire vegetation (not turvekangas) |
| Benefit | drained mire area; lake position (1 = drains first into Lestijärvi, 0.5 = via an intermediate lake, which provides partial retention); near-natural mire area in the unit |

**Weighting scenarios.** The main ranking uses equal criterion weights. Two alternative
scenarios are reported for comparison:

| Scenario | Need / Feasibility / Benefit |
|---|---|
| Equal (main) | 1/3 / 1/3 / 1/3 |
| Need-weighted | 0.5 / 0.2 / 0.3 |
| Water protection | 0.35 / 0.25 / 0.4 |

**Sensitivity analysis.** 10,000 indicator weight vectors are sampled uniformly from the
simplex (Dirichlet), including the low-confidence moisture indicator. For each unit, the
median rank and the proportion of runs in the top 10% are reported.

**Indicator selection.** Ditch density and the naturalness score were excluded because
they are strongly correlated with drained share (r = 0.65 and −0.76); including them
would weight drainage two or three times.

### 7. Summary figures (`src/07_summary_figures.py`)
Produces the overview map and the source–pathway–receptor map. The flow path is traced
along the D8 flow directions from the unit outlet to the lake.

## Results and validation

**Top 10% (main scenario).** Full table: [docs/results/unit_priority.csv](docs/results/unit_priority.csv).

| Rank | Unit | Score | Top 10% in random weightings | Drained share of mire | Drained mire (km²) | Near-natural mire (km²) |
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

**Robustness of the ranking**
- Scores are closely spaced (0.76 to 0.65 across the top 17), so rank stability is more
  informative than the exact rank order.
- Nine units are in the top 10% under all three scenarios: 36, 42, 47, 50, 51, 59, 79,
  123 and 145.
- The Spearman rank correlation between the equal and water-protection scenarios is
  0.93. The need-weighted scenario diverges most (0.74), as it places more weight on the
  extent of drainage and less on feasibility.

**Reliability of each component**
- **Flow routing and units:** validated against the SYKE division (area −0.8%, IoU 0.97,
  98% median nesting).
- **Peat and drainage statistics:** three independent sources agree closely
  (r = 0.84–0.93).
- **Sentinel-2 condition:** assessed against undrained mire of the same site type.
  Drained räme has 0.07 higher NDVI than undrained räme, and drained neva has a moisture
  anomaly 0.04 lower than undrained neva. Under dense canopy the moisture signal is
  negligible (difference below 0.006), which is why it carries no weight in the main
  ranking.
- **A caveat:** some of the lowest open-mire moisture values occur on bogs mapped by GTK
  as undrained but located within partly ditched mire complexes. Naturally dry bog
  surfaces and the influence of nearby ditching produce similar spectral responses.

## Limitations

- **Moisture under canopy.** Optical moisture indices (NDMI) do not capture ground
  wetness under dense canopy, even after adjustment for greenness. On open mire, low
  values may also reflect naturally dry bog surfaces (hummocks, lichen) rather than
  drainage. A radar- or OPTRAM-based wetness layer would address this.
- **Ditch-controlled divides.** On flat, ditched peat the drainage divide follows the
  ditch network, which a 2 m DEM resolves only partially. This accounts for the 3.8 km²
  difference from the SYKE division near the outlet.
- **Temporal mismatch.** The site-type map (2023), CORINE (2018) and the Sentinel-2
  composite (2021–2025) are not contemporaneous. Recent ditch blocking or new drainage is
  only partially captured.
- **Subjective weights.** The sensitivity analysis quantifies the dependence of the
  ranking on the weights but does not remove the underlying value judgement.
- **Screening, not site planning.** The ranking identifies candidate units. Field
  verification, land ownership and detailed ditch-blocking design are subsequent steps.
- **Unit size.** Some shoreline units are large (up to 8.6 km²); subdividing them would
  improve the spatial resolution of the ranking.

## Possible extensions
- Spatial prioritisation with Zonation, to handle connectivity between restored and
  intact mire.
- A wetness layer that works under canopy: Sentinel-1 radar, or OPTRAM for change over
  time (drying rate between early and late summer).
- Mapping individual ditches from the 2 m DEM, to estimate the length of ditch to block
  per unit.

## Running the workflow

Requirements: Python (developed on 3.14, Windows), several GB of free disk space for
the DEM and intermediate rasters, and a Google Earth Engine account with a registered
Cloud project.

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

1. **NLS API key** (free, from the National Land Survey of Finland): store it in `.env` as
   `NLS_API_KEY=...`. It is required for the DEM and the topographic vector data.
2. **GTK/Luke peatland site type rasters:** order free of charge from GTK Hakku (product
   "Suotyypit ja turvekankaat", location 229). Place
   `suotyypit_ja_turvekankaat_{ojitettu,ojittamaton}.tif` and their `.vat.dbf` files in
   `data/raw/gtk/`.
3. **Earth Engine:** run `earthengine authenticate` once and set the project ID in
   `config.yaml` (`s2.gee_project`).
4. **Run the scripts in order** from `src/`. All paths and parameters are defined in
   `config.yaml`.

| Script | Function | Runtime |
|---|---|---|
| `00_aoi_setup.py` | SYKE lake catchment and buffered area of interest | < 1 min |
| `01_dem_download.py` | NLS DEM tiles and mosaic (about 0.9 GB) | depends on the NLS job queue |
| `02_flow_routing.py` | NLS vector data, conditioning, D8 routing, channels, validation | about 20 min |
| `03_catchments.py` | Catchment units | about 4 min |
| `04_landuse_stats.py` | CORINE download (first run, 273 MB), GTK site types, ditches, naturalness | about 1 min |
| `05_s2_condition.py` | Sentinel-2 composite (Earth Engine) and condition indicators | about 25 min |
| `06_prioritise.py` | Ranking, scenarios, sensitivity analysis | seconds |
| `07_summary_figures.py` | Overview and source–pathway–receptor figures | about 1 min |

`02a_conditioning_demo.py` compares depression filling and breaching on a 2 × 2 km test
area.

Outputs are written to `data/` and `outputs/` (both excluded from version control). The
figures and priority table shown in this README are copies stored in `docs/`.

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

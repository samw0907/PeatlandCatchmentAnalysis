# Peatland Catchment Restoration Prioritisation | Ostrobothnia, Finland

This project develops a reproducible, open-data workflow for prioritising peatland
restoration at sub-catchment scale. It is applied to the catchment of Lake Lestijärvi
(363 km², Central Ostrobothnia), in one of the most extensively drained peatland regions
of Finland. The workflow combines hydrological analysis of the National Land Survey of
Finland (NLS) 2 m LiDAR DEM, national peatland site-type data and a five-year Sentinel-2
composite.

The catchment is divided into 169 hydrologically defined units. Each unit is
characterised by the extent and type of its drained peat, its vegetation condition
relative to undrained reference mire, the feasibility of restoration and its
hydrological connection to the lake. The units are then ranked with a multi-criteria
index, and a Monte Carlo test shows how far the ranking depends on the chosen weights.
The result is a screening tool: a defensible shortlist of sub-catchments for field
survey and restoration planning.

## Key numbers

| | |
|---|---|
| Lake catchment | 363 km² (286 km² land, 76 km² lakes) |
| Agreement with the SYKE catchment division | area −0.8%, IoU 0.97 |
| Catchment units | 169, median 1.46 km² |
| Peat | 129 km² (45% of land); 69% of the mire area drained |
| Sentinel-2 | 254 scenes, June–August 2021–2025, median 97 clear observations per pixel |
| Priority units | 17 in the top 10%; 7 remain there in more than half of 10,000 random weightings |

## Key findings

- **Drainage is pervasive.** Most of the mire area has been drained for forestry.
  Undrained mire is largely confined to the south-west of the catchment.
- **The DEM-derived catchment matches the national reference** to within 0.8% in area.
  The main discrepancy (3.8 km²) is flat, ditched peat where the ditch network controls
  the divide.
- **NDVI captures drainage-induced afforestation.** Drained mire has higher NDVI than
  undrained mire of the same site type. This "NDVI excess" correlates with independent
  map-based measures of drainage (r = 0.55 with drained share, r = −0.59 with GTK mire
  naturalness).
- **NDMI does not work as a drainage indicator under canopy.** It separates drained from
  undrained open mire, but under trees it tracks canopy water, so drained forest appears
  wetter than intact mire. It was therefore left out of the ranking.
- **The priority units are robust.** Unit 79 ranks first and stays in the top 10% in 94%
  of random weightings. The priority units share a profile: extensively ditched,
  nutrient-poor peat that still carries mire vegetation and drains directly to the lake.
  Orthophotos of the top three units show ditched, sparsely treed peat in each.

## Headline figures

**1. Study catchment.** Drained peat (orange) accounts for most of the mire area.

![Overview map](docs/figures/overview_map.png)

**2. Restoration priority.** Left: priority score, top 17 units outlined and labelled by
rank. Centre: share of 10,000 random weightings in which each unit is in the top 10%.
Right: contribution of need, feasibility and benefit to the top 25 scores.

![Restoration priority](docs/figures/priority.png)

**3. Source, pathway and receptor for the highest-ranked unit.** Drained, ditched peat in
unit 79 (source) drains along a 15.2 km flow path (pathway) to Lestijärvi (receptor).

![Source pathway receptor](docs/figures/source_pathway_receptor.png)

**4. Visual check.** NLS orthophotos of the three highest-ranked units show parallel
forestry ditches through sparse, low-productivity pine bog: the type of site that Finnish
restoration practice targets first.

![Top units orthophoto](docs/figures/top_units_orthophoto.png)

## Method and intermediate results

The workflow has six steps. Each is summarised below with its main output. Full details,
parameters and validation are in [docs/methods.md](docs/methods.md).

### 1. Elevation data
The NLS 2 m LiDAR DEM was acquired for the catchment and a 2 km buffer
(28 × 32 km, 14,200 × 16,150 cells). At this resolution individual forestry ditches,
road embankments and esker ridges are resolved, which matters for flow routing on
flat, ditched peat.

![DEM overview](docs/figures/dem_aoi_overview.png)
*The 2 m DEM with the official SYKE lake catchment outlined. Lestijärvi lies in a
shallow basin; the uplands are to the south-west.*

### 2. Hydrological conditioning and flow routing
Before flow can be routed, the DEM must be hydrologically conditioned:
1. Mapped streams are burned through road embankments, because culverts are not
   represented in the DEM.
2. Lakes are masked out, because their flat surfaces stall breaching.
3. The remaining depressions are removed by least-cost breaching followed by filling.

D8 flow routing then gives flow accumulation and a channel network starting at 2 ha of
contributing area. The derived catchment differs from the SYKE reference by −0.8% in
area (IoU 0.97).

![Stream network and catchment validation](docs/figures/flow_accumulation.png)
*Derived channel network classed by contributing area, with the derived catchment
(dashed) against the SYKE catchment (orange). The boundaries largely coincide; the main
difference is on flat, ditched peat near the outlet, where ditches control the divide.*

### 3. Catchment units
The catchment is divided into 169 stream-link sub-catchments: the land draining to each
stretch of channel with at least 1 km² contributing area. Lakes of 10 ha or more act as
boundaries, and land draining straight into a lake forms shoreline units. The median
unit is 1.46 km², comparable to a single ditch network. Units nest within the SYKE
level-5 division (median 98% of each unit's area in one SYKE unit).

![Catchment units](docs/figures/catchment_units.png)
*The 169 catchment units (random colours) with SYKE level-5 units in black. Each unit
records the unit it drains into, so flow paths to the lake can be traced.*

### 4. Peat, drainage and land use
For every peat pixel, the GTK/Luke peatland site-type map (10 m) gives the drainage
status, mire type and fertility class. Per unit, these give peat share, drained share and
the mix of mire types. Three independent sources agree with these figures: CORINE land
cover, ditch density from NLS mapping and GTK mire naturalness polygons (r = 0.84–0.93).

![Land use per unit](docs/figures/unit_landuse.png)
*Peat share, drained share of mire, ditch density and mire naturalness per unit. The
centre and east are heavily drained; the south-west retains more natural mire.*

### 5. Sentinel-2 condition
A cloud-masked median of five summers (2021–2025) gives NDVI and NDMI. Drainage lets
trees establish on formerly open mire, so drained mire is greener than intact mire of the
same type. "NDVI excess" measures this against undrained pixels of the same mire group.
NDMI was tested as a wetness indicator but is dominated by canopy water under trees, so
it is reported but not used.

![Sentinel-2 condition](docs/figures/s2_condition.png)
*Top: summer median NDVI and pixel-level NDVI excess on mire. Bottom left: unit mean NDVI
excess. Bottom right: NDMI is lower for drained than undrained open mire (neva) but higher
under canopy (räme), so it cannot indicate drainage across the catchment.*

### 6. Ranking
Seven indicators are grouped into three criteria:

| Criterion | Indicators |
|---|---|
| Need | drained share of mire; NDVI excess on drained mire |
| Feasibility | nutrient-poor share of drained mire; share of drained mire still carrying mire vegetation |
| Benefit | drained mire share of land; lake position; near-natural mire in the unit |

Each indicator is scaled 0–1 and the criteria are given equal weights. The ranking is
tested against two alternative weighting scenarios and 10,000 random weightings (see
headline figure 2). The feasibility criteria follow Finnish restoration practice, which
prioritises nutrient-poor drained sites with poor tree growth (Similä et al. 2014).

## Results

Top 10% of units (main scenario). Full table:
[docs/results/unit_priority.csv](docs/results/unit_priority.csv).

| Rank | Unit | Land km² | Score | Top 10% in random weightings | Drained share of mire | Drained mire share of land | Near-natural mire km² |
|---|---|---|---|---|---|---|---|
| 1 | 79 | 1.46 | 0.80 | 94% | 97% | 48% | 0.39 |
| 2 | 47 | 1.02 | 0.77 | 93% | 83% | 50% | 0.62 |
| 3 | 59 | 1.25 | 0.76 | 77% | 91% | 54% | 0.00 |
| 4 | 103 | 1.04 | 0.75 | 75% | 85% | 57% | 0.09 |
| 5 | 90 | 0.46 | 0.72 | 60% | 100% | 60% | 0.00 |
| 6 | 51 | 2.05 | 0.72 | 60% | 96% | 54% | 0.00 |
| 7 | 25 | 0.21 | 0.71 | 61% | 92% | 50% | 0.00 |
| 8 | 42 | 2.06 | 0.71 | 45% | 95% | 39% | 0.00 |
| 9 | 63 | 1.15 | 0.69 | 46% | 93% | 47% | 0.00 |
| 10 | 54 | 2.20 | 0.69 | 43% | 73% | 48% | 0.00 |
| 11 | 68 | 1.83 | 0.68 | 29% | 88% | 43% | 0.22 |
| 12 | 52 | 2.33 | 0.68 | 49% | 47% | 31% | 1.47 |
| 13 | 26 | 1.14 | 0.68 | 23% | 78% | 36% | 0.00 |
| 14 | 88 | 0.37 | 0.68 | 32% | 90% | 51% | 0.00 |
| 15 | 89 | 1.36 | 0.68 | 30% | 65% | 36% | 0.00 |
| 16 | 41 | 1.30 | 0.67 | 18% | 88% | 45% | 0.00 |
| 17 | 10 | 1.02 | 0.67 | 10% | 85% | 40% | 0.00 |

Scores are closely spaced (0.80 to 0.67), so rank stability matters more than exact
order. Eight units are in the top 10% under all three weighting scenarios (25, 42, 47,
51, 59, 63, 79, 103). The equal-weight ranking agrees closely with the median rank
across random weightings (Spearman 0.99) and with the water-protection scenario (0.93);
the need-weighted scenario differs most (0.77).

## Limitations

- **Moisture under canopy is not measured.** Optical indices cannot see ground wetness
  under trees. Sentinel-1 radar or OPTRAM would be needed.
- **Ditch-controlled divides.** On flat ditched peat the 2 m DEM resolves the divide only
  partially (the 3.8 km² difference from SYKE).
- **Data vintages differ.** Site types are from 2023, CORINE from 2018 and Sentinel-2
  from 2021–2025, so recent ditch blocking or new drainage is only partly captured.
- **Weights are a value judgement.** The sensitivity analysis measures how much the
  ranking depends on them, but does not remove the judgement.
- **Screening, not site planning.** Field verification, land ownership and ditch-blocking
  design are later steps.

## Possible extensions
- Spatial prioritisation with Zonation, to handle connectivity between restored and
  intact mire.
- A wetness layer that works under canopy: Sentinel-1 radar, or OPTRAM for change over
  time (drying rate between early and late summer).
- Mapping individual ditches from the 2 m DEM, to estimate the length of ditch to block
  per unit.

## Design notes

The hardest part was conditioning the 2 m DEM. My first attempt at breaching
depressions ran for over an hour without finishing. The cause turned out to be the
lakes, which are flat in the DEM. Once I masked them out, the breaching step ran in under
ten minutes. A second problem came from the order of steps: burning streams through
roads after masking lakes leaked nodata into the land, and the catchment came out 8%
too small. Burning first fixed it, and the result then matched SYKE to within 1%.

The Sentinel-2 part taught me the most. I expected NDMI to show where drained peat had
dried out, but under trees it mostly measures the canopy, and drained forest looked
wetter than intact bog. I kept NDVI excess, which does track drainage, and left NDMI as
a documented negative result rather than forcing it into the index. I also caught a
size bias late on: an area-based indicator was pushing large units up the ranking, so I
replaced it with a share.

## Running the workflow

Developed with Python 3.14 on Windows; versions are pinned in `requirements.txt`.
Requires several GB of disk space and a Google Earth Engine account with a registered
Cloud project.

```
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

1. **NLS API key** (free): store it in `.env` as `NLS_API_KEY=...`.
2. **GTK/Luke peatland site types:** order free from GTK Hakku (product "Suotyypit ja
   turvekankaat"). Place `suotyypit_ja_turvekankaat_{ojitettu,ojittamaton}.tif` and their
   `.vat.dbf` files in `data/raw/gtk/`.
3. **Earth Engine:** run `earthengine authenticate` once; set the project ID in
   `config.yaml` (`s2.gee_project`).
4. **Run** `src/00_aoi_setup.py` to `src/07_summary_figures.py` in order from `src/`. All
   paths and parameters are in `config.yaml`. Apart from the DEM download (which depends on
   the NLS job queue), the full run takes about an hour, mostly flow routing and the
   Sentinel-2 download. Figures are written to `docs/figures/`.

## Data and licences

| Data | Resolution / date | Source | Licence |
|---|---|---|---|
| Elevation model 2 m | 2 m LiDAR | National Land Survey of Finland (NLS) | CC BY 4.0 |
| Topographic Database (lakes, watercourses, roads) and orthophotos | vector; 1 m imagery | NLS | CC BY 4.0 |
| Catchment division; CORINE Land Cover 2018 | vector; 20 m, 2018 | Finnish Environment Institute (SYKE) | CC BY 4.0 |
| Peatland site types of Finland 1.0 | 10 m, 2023 | Geological Survey of Finland (GTK) and Natural Resources Institute Finland (Luke) | CC BY 4.0 |
| Mire naturalness classification | vector | GTK | CC BY 4.0 |
| Sentinel-2 L2A, Cloud Score+ | 10–20 m, 2021–2025 | Copernicus/ESA, Google Earth Engine | Copernicus open data terms |

Contains modified Copernicus Sentinel data 2021–2025. Contains data from the National Land
Survey of Finland, the Finnish Environment Institute and the Geological Survey of Finland.
Access routes and full references are in [docs/methods.md](docs/methods.md).

# CLAUDE.md

Peatland catchment analysis and restoration prioritisation, Ostrobothnia, Finland.
NLS 2 m LiDAR DEM -> flow routing -> catchments -> land use / peatland share ->
Sentinel-2 condition -> restoration ranking. Portfolio piece aimed at Arbonaut
(ArboAqua, hydrology and nature restoration). Full plan: PEATLAND_CATCHMENT_PROJECT_PLAN.md.

## Working agreement

- Sam wants to understand every step. Work one stage at a time, together. Do not jump ahead.
- Do not start the next stage until Sam says so.
- Core methodology (flow routing, conditioning, catchments, indices, ranking) is new to
  Sam: small steps, one decision or concept at a time, so Sam can learn and give input.
  Infrastructure (setup, downloads plumbing, packaging) can go in larger steps.
- After every completed step, give Sam copy-paste commands: `git add .`,
  `git commit -m "..."`, `git push`. NEVER commit or push automatically; Sam does it.
  Remote: https://github.com/samw0907/PeatlandCatchmentAnalysis.git
- Planning docs are never committed: keep them in planning/ (gitignored) or name them
  *_PLAN.md / *_PLANNING.md.
- Record every key decision in planning/DECISIONS.md (question, options with pros/cons,
  choice, reason, consequences) as soon as Sam decides.
- Before any key decision (AOI, dataset, algorithm, threshold, weighting), stop and give
  Sam 2-3 options with pros and cons and a recommendation. Sam makes the choice.
- Explain what each stage does and why before writing the code for it.
- Before anything risky (deleting data, overwriting outputs, large downloads), stop and
  explain the risk in detail. Wait for a go-ahead.
- No emojis. Comments sparingly, only where really needed. File path comment at the top
  of each file.
- Keep the progress section below updated at the end of each stage.
- Warn Sam when context is getting close to full, and update CLAUDE.md before that point.
- Windows machine: use `python -m pip install`.
- Build standard: quick. Scripts + config.yaml + README + figures. No CI, Docker or S3.
- Sam has not done DEM hydrological modelling in Python before: explain flow routing
  concepts plainly.

## Conventions

- CRS: EPSG:3067 (ETRS-TM35FIN) for all data.
- All paths and parameters live in config.yaml; scripts read from it.
- Scripts run in order: src/00_aoi_setup.py ... src/06_prioritise.py.
- data/ and outputs/ are gitignored. README figures go in docs/figures/ (committed).

## Decisions

| # | Decision | Choice | Date |
|---|---|---|---|
| - | Region | Ostrobothnia peatland belt | 2026-12-11 |
| - | Scope | Core + Sentinel-2 condition per catchment | 2026-12-11 |
| - | Ditch detection | Out of scope (v2) | 2026-12-11 |
| - | Sentinel-2 platform | Google Earth Engine | 2026-12-11 |
| 1 | AOI | A: Lestijärvi lake headwaters, Central Ostrobothnia | 2026-12-18 |
| 1b | AOI shape | SYKE lake catchment of Lestijärvi (366 km2) + buffer | 2026-12-18 |
| 1c | AOI buffer | 2 km; bbox [374100, 7023200, 402500, 7055500] | 2026-12-18 |
| 2 | Flow routing library | WhiteboxTools 2.4.0 | 2026-12-18 |
| 2b-g | Stage 2 method (delegated to Claude) | Mask lakes; burn NLS streams at roads (40 m); least-cost breach dist 100, max_cost 50; lakes back at shore level; fill + fix flats; D8; streams 2 ha | 2026-12-21 |
| 3 | Catchment units | Stream-link subbasins, links >= 1 km2; lakes >= 10 ha bound units; merge < 0.1 km2 | 2026-12-21 |
| 4 | Peatland / drainage data source | GTK/Luke Peatland site types 2023 + CORINE 2018 + NLS ditch density + GTK naturalness polygons | 2026-12-21 |
| 4b | Peat class grouping | Drainage status + mire group (korpi/rame/neva/turvekangas/peat field) + fertility (rich/medium/poor) | 2026-12-21 |
| 5 | Validation source | SYKE catchment division (WFS, used in Stages 0, 2, 3) | 2026-12-21 |
| 6a | Sentinel-2 indices | NDVI + NDMI, open vs treed peat | 2026-12-21 |
| 6b | Sentinel-2 season | 15 Jun - 31 Aug, median 2021-2025, Cloud Score+ | 2026-12-21 |
| 6c | Open / treed split | GTK groups; undrained same group = reference | 2026-12-21 |
| 6d-e | Moisture | NDMI tested, canopy-dominated; removed in review round, NDVI excess only | 2026-12-22 |
| 7a | Ranking scheme | Weighted additive index, 0-1 scaled, + Monte Carlo weight sensitivity | 2026-12-21 |
| 7b | Ranking indicators | Need (drained share, NDVI excess), feasibility (poor share, not turvekangas), benefit (drained mire share of land, lake position, near-natural mire km2) | 2026-12-22 |
| 7c | Scaling and weights | p5-p95 clipped min-max; equal groups main, need-first + water-protection scenarios | 2026-12-21 |
| 7d | Lake position | 1 Lestijarvi first / 0.5 via other lake / 0 outlet unit | 2026-12-21 |

## Data sources (access checked 2026-12-17)

| Layer | Route | Format / size | Licence |
|---|---|---|---|
| NLS DEM 2 m | OGC API Processes `avoin-paikkatieto.maanmittauslaitos.fi/tiedostopalvelu/ogcproc/v1/` (processes korkeusmalli_2m_karttalehti: max 100 sheets/request, 1:10 000 sheets e.g. L2332H; korkeusmalli_2m_bbox: max 100 km2/request; _polygon). Async jobs. Key in .env as NLS_API_KEY (36-char UUID-style key; works as `api-key` query param) | GeoTIFF, EPSG:3067, N2000 heights, 6 x 6 km sheets; NLS estimate 0.63 MB/km2 | CC BY 4.0, free API key (NLS) |
| SYKE catchment division (5 levels, from 10 m DEM) | wwwd3.ymparisto.fi/d3/gis_data/spesific/valumaalueet.zip; WFS paikkatiedot.ymparisto.fi/geoserver/inspire_hy/wfs | Shapefile zip, 263 MB | CC BY 4.0 |
| CORINE Land Cover 2018 FI | wwwd3.ymparisto.fi/d3/Static_rs/spesific/clc2018_fi20m.zip | 20 m GeoTIFF zip, 273 MB | CC BY 4.0 |
| Natura 2000 boundaries | wwwd3.ymparisto.fi/d3/gis_data/spesific/natura.zip | Shapefile zip, 32 MB | CC BY 4.0 |
| SYKE river network (uomaverkosto) | wwwd3.ymparisto.fi/d3/gis_data/spesific/uomaverkosto.zip | Shapefile zip, 75 MB | CC BY 4.0 |
| GTK/Luke Peatland site types of Finland 1.0/2023 (MaaTi) | Hakku location 229 (browser order, free); Sam downloaded national files to data/raw/gtk/ 2026-12-21: suotyypit_ja_turvekankaat_{ojitettu,ojittamaton,laatuluokitus}.tif + .vat.dbf | 10 m uint16 GeoTIFF, EPSG:3067, grid aligned to 10 m; codes 2xxx undrained / 3xxx drained, x120 peat field, x130 abandoned peat field, x140 mineral; laatuluokitus = link to error matrix by vegetation zone | GTK open licence = CC BY 4.0 |
| GTK mire naturalness classification (Soiden luonnontilaisuusluokitus) | ArcGIS MapServer query gtkdata.gtk.fi/arcgis/rest/services/Turvevarat/Soiden_luonnontilaisuusluokitus/MapServer/0 | polygons (528 in bbox): area, drained area, drainage %, naturalness class 0-5 | GTK open licence |
| Luke drained peatland forest stands (Zenodo 15260366) | zenodo.org/records/15260366 | File GDB zip, 659 MB, includes ditch spacing / drainage intensity | CC BY 4.0 |
| NLS Topographic Database (lakes jarvi, streams/ditches virtavesikapea, roads tieviiva, mires) | OGC API Features `avoin-paikkatieto.maanmittauslaitos.fi/maastotiedot/features/v1` (NLS API key, bbox + crs params, paged) - working 2026-12-21 | vector GeoJSON | CC BY 4.0 (not re-checked) |
| Sentinel-2 L2A harmonised + Cloud Score+ | Google Earth Engine, project peatland-catchment (COPERNICUS/S2_SR_HARMONIZED, GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED) | composite fetched via getDownloadURL tiles | Copernicus open licence |

## Progress

### Stage 0 - Setup and AOI (complete)
- [x] .gitignore, CLAUDE.md, repo skeleton
- [x] Data access routes checked (DEM, SYKE catchments, peatland/drainage layers)
- [x] AOI location chosen (Lestijärvi) and shape chosen (SYKE lake catchment + buffer)
- [x] venv created (.venv, Python 3.14 via `py -3.14`), base packages installed
- [x] Lake catchment traced from SYKE level 5 units via WFS: 36 units, 366.2 km2
      (matches SYKE upstream area 366.24 km2 for lake unit FI1-51.01.074.01).
      Unbuffered bbox 376140 7025260 400470 7053440 (24.3 x 28.2 km)
- [x] Buffer 2 km chosen; bbox [374100, 7023200, 402500, 7055500] (28.4 x 32.3 km) in
      config.yaml; src/00_aoi_setup.py writes data/aoi/lake_catchment.gpkg, aoi_buffer.gpkg
- Stage 0 complete (2026-12-18). Stage 1 next: needs Sam's NLS API key.

### Stage 1 - DEM acquisition (complete 2026-12-18)
- [x] NLS API key working (2026-12-18); process limits read from the API
- [x] Download route chosen: bbox tiles, 4 x 3 grid (decision S1a in planning/DECISIONS.md)
- [x] src/01_dem_download.py written; test tile r0_c0 downloaded and checked: one clipped
      GeoTIFF per job, float32, uncompressed (~1 MB/km2, not NLS's 0.63 estimate), nodata
      -9999, 0% nodata, aligned to 2 m grid, heights 168-203 m. Ditches and road
      embankments clearly visible at 2 m.
- [x] All 12 tiles downloaded (876 MB in data/raw/dem/, byte counts verified)
- [x] Mosaic data/dem/dem2m_aoi.tif: 14200 x 16150 px, 2 m, bounds = config bbox,
      DEFLATE + float predictor, 512 tiles, 417 MB. 0 nodata pixels; heights
      112.97-203.05 m. Lake surface is flat in the DEM (~140 m); uplands to the SW.
      Figure: outputs/figures/dem_aoi_overview.png
- Next: Stage 2 (conditioning + flow routing), starts with decision 2 (library).
### Stage 2 - Hydrological conditioning and flow routing (complete 2026-12-21)
- [x] Concepts explained (D8, accumulation, pits/flats/DEM dams, fill vs breach)
- [x] Decision 2: WhiteboxTools v2.4.0 (binary in .venv/Lib/site-packages/whitebox)
- [x] src/02a_conditioning_demo.py on 2 x 2 km patch (376000 7027300 378000 7029300):
      raw 8.8% no-flow cells, 19.6% px in depressions (mostly <0.25 m, max 0.97 m, along
      ditches + 2 ponds). Fill changed 19.4% px; breach(dist 100)+fill changed 9.3%, mean
      3 cm. Filled flats give parallel-stripe flow artefacts; breaching mostly avoids them.
      Figure outputs/figures/conditioning_demo.png
- [x] Conditioning: breach then fill (D2b); breach dist 100 cells (D2c)
- [x] Full-AOI breach stalled (>84 min): hydro-flattened lakes. Sam delegated the rest of
      the Stage 2 method to Claude (literature-based; details + sources in
      planning/DECISIONS.md D2d-D2g): NLS Topographic Database lakes (jarvi), streams
      (virtavesikapea) and roads (tieviiva) via OGC API Features; burn streams at roads
      (40 m) -> mask lakes -> least-cost breach (dist 100, max_cost 50, calibrated so
      culverts breach and esker kettle holes fill) -> lakes back at lowest shore level ->
      fill + fix flats -> D8 -> accumulation -> streams >= 2 ha (Lidberg 2019)
- [x] Gotchas: WBT cannot read PREDICTOR=3 TIFFs; WBT can panic with exit 0 (WbtLog
      check); BurnStreamsAtRoads writes nodata next to nodata lakes (burn before masking;
      land-nodata check after each step)
- [x] src/02_flow_routing.py: about 20 min total. Outputs in data/flow/ (dem_conditioned,
      d8_pointer, flow_acc_m2, streams, lake_mask, deep_cuts.gpkg)
- [x] Validation: Lestijarvi outlet upstream area 363.13 km2 vs SYKE 366.24 (-0.8%);
      catchment IoU vs SYKE 0.972 (main difference 3.8 km2 of flat ditched peat by the
      outlet, ditch-controlled divide); 2 ha streams 55-59% within 6-10 m of NLS lines.
      Figure outputs/figures/flow_accumulation.png
- Next: Stage 3 (catchment delineation), starts with decision 3 (pour points / units)
### Stage 3 - Catchment delineation (complete 2026-12-21)
- [x] Decision 3: stream-link subbasins at 1 km2 (D3 in planning/DECISIONS.md)
- [x] src/03_catchments.py (~4 min): outlet snapped to max accumulation near SYKE outlet;
      watershed on full pointer; units via WBT Subbasins on a pointer where lakes >= 10 ha
      pass no flow; shoreline interbasins; merge < 0.1 km2; islands < 0.1 km2 dropped
- [x] Outputs data/catchments/: catchment.gpkg, units.gpkg/.tif (unit_id, kind
      stream/shore, area_km2 land, water_km2, downstream_id, first_lake,
      drains_to_main_lake, outlet_x/y, upstream_km2), lakes.gpkg (>= 10 ha)
- [x] Results: catchment 363.13 km2 (-0.8% vs SYKE, IoU 0.973); 169 units, median 1.46 km2,
      p90 3.0, max 8.6 (NE shoreline strip); 98% median nesting in SYKE level-5 units.
      Figure outputs/figures/catchment_units.png
- Next: Stage 4 (land use and peatland share per unit), starts with decision 4 (data)
### Stage 4 - Land use and peatland share (complete 2026-12-21)
- [x] Decisions 4 (data) and 4b (grouping); code lists in planning/DECISIONS.md
- [x] GTK rasters downloaded by Sam (Hakku); CORINE national zip downloaded, clipped to
      data/raw/corine/clc2018_fi20m_aoi.tif (national file deleted); naturalness polygons
      fetched to data/raw/gtk/mire_naturalness.gpkg
- [x] src/04_landuse_stats.py (<1 min): exact upsampling to the 2 m unit grid (GDAL warp
      gave false overlap, see decisions log); shares are % of unit land area
- [x] Output data/stats/unit_stats.gpkg/.csv: per unit land_km2, peat/undrained/drained/
      field %, drained share of mire, {drained,undrained}_{korpi,rame,neva,turvekangas,
      peatfield,rich,medium,poor}_pct, clc_* %, ditch_m_per_ha, naturalness_mean,
      mire_poly_drained_pct, near_natural_mire_km2
- [x] Results: peat 45% of land (129 km2), 69% of mire drained, ditch density 110 m/ha;
      cross-checks r = 0.93 / 0.84 / 0.90. Figure outputs/figures/unit_landuse.png
### Stage 5 - Sentinel-2 condition (complete 2026-12-21)
- [x] GEE project `peatland-catchment` (Sam's, separate from the methane project); login
      already on the machine. New project has no asset root, so no batch export to asset
- [x] Decisions 6a-6e (planning/DECISIONS.md)
- [x] src/05_s2_condition.py: composite of MGRS tile 35VLL only (AOI is in 3 overlapping
      tiles; using all double-counts passes), fetched as 400 px tiles, 6 in parallel
      (bigger tiles hit "User memory limit exceeded"), about 20 min; condition step < 2 min
- [x] GTK group lists and exact regridding (on_grid) moved to src/utils.py (shared by 04, 05)
- [x] Outputs: data/s2/s2_composite.tif (ndvi, ndmi, n_clear), condition.tif;
      data/stats/unit_s2.gpkg/.csv (ndvi_excess*, moist_anom_open*, mire areas)
- [x] Results: NDVI excess vs drained share r = 0.55, vs naturalness -0.59. NDMI fails
      under dense canopy (NDVI > 0.75, 78% of drained peat); open-mire moisture anomaly
      weak (r -0.16) and confounded by natural dry bog surfaces. Figure
      outputs/figures/s2_condition.png
### Stage 6 - Restoration prioritisation (complete 2026-12-21)
- [x] Decisions 7a-7d (planning/DECISIONS.md)
- [x] src/06_prioritise.py (seconds): indicators from unit_stats + unit_s2 + units.gpkg
      (lake position traced down the unit chain: units.first_lake is per hop, 0 = flows
      into the next unit); scenarios + 10,000 Dirichlet weightings
- [x] Output data/stats/unit_priority.gpkg/.csv (ranks per scenario, score, mc_median_rank,
      p_top10, raw_* and x_* indicators); figure outputs/figures/priority.png
- [x] Results: top 17 = top 10%; robust core 79, 53, 68, 47, 51, 123; scores packed
      (0.76 to 0.65 across the top 17), so report robustness rather than exact rank
### Stage 7 - README (complete 2026-12-21, pending Sam's review)
- [x] README.md: summary, key results, method per stage, top-17 table, limitations,
      extensions, run instructions, data licences and attribution, references
- [x] Figures copied to docs/figures/ (6); priority table to docs/results/unit_priority.csv
- [x] CORINE download + clip scripted in 04 (fetch_corine, runs only if clipped files are
      missing; not yet tested on a fresh download)
- [x] Revised to the plan outline (2026-12-22): key numbers, headline figures, background
      (source-pathway-receptor), full data table, results and validation. New
      src/07_summary_figures.py: overview_map.png, source_pathway_receptor.png (unit 79,
      15.2 km flow path). Flow figure redrawn with size classes + our catchment vs SYKE.
      GTK stays a manual Hakku download (Sam). Possible extensions section left as is.
- [x] Review round (2026-12-22): moisture anomaly removed (Stage 5 = NDVI excess + NDMI
      check); drained mire km2 -> share of land (size bias); diagnostics and decision IDs
      removed from code; figures written straight to docs/figures; orthophoto check of
      top 3 units (07); requirements pinned; README shortened, details in
      docs/methods.md; references verified; planning/INTERVIEW_PREP.md
- New results: robust core 79, 47, 59, 103, 25, 90, 51; unit 79 top 10% in 94% of runs
- [x] README "Method in brief" expanded to "Method and intermediate results": one
      subsection per step with its stage figure and caption (2026-12-22)
- Open: Sam to rewrite README "Design notes" in own words; check image links after push

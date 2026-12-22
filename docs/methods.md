# Methods

Detailed methods for the [Lestijärvi peatland restoration prioritisation](../README.md).
All parameters are in `config.yaml`; scripts in `src/` run in numerical order.

## 1. Study area and elevation data
`src/00_aoi_setup.py`, `src/01_dem_download.py`

The reference catchment is the SYKE lake catchment of Lestijärvi (366.2 km²), traced
upstream through the level-5 units of the SYKE catchment division (WFS). The area of
interest is this catchment with a 2 km buffer. The NLS 2 m DEM was acquired as 12 tiles
through the NLS OGC API Processes service and mosaicked (14,200 × 16,150 cells).

![DEM overview](figures/dem_aoi_overview.png)

## 2. Hydrological conditioning and flow routing
`src/02_flow_routing.py`, WhiteboxTools 2.4.0

At 2 m resolution, road embankments act as artificial dams, because culverts are not
represented in the DEM. Lakes are hydro-flattened, which makes least-cost breaching
search across large flat areas and stall. The conditioning sequence follows Lindsay
(2016), Lidberg et al. (2017), Ågren and Lidberg (2019) and Niemi (2021):

1. **Stream burning at road crossings.** NLS narrow watercourses are burned through
   road embankments (40 m width).
2. **Lake masking.** NLS lake polygons are set to nodata.
3. **Least-cost breaching** (maximum distance 100 cells, maximum cost 50). The cost cap
   lets culvert crossings be breached, while closed depressions such as esker kettle
   holes are left for filling instead of being incised.
4. **Lake reinsertion** at the lowest elevation of each lake's shoreline, so flow passes
   through lakes to their outlets.
5. **Depression filling** of remaining sinks, with flat resolution.
6. **D8 flow directions and flow accumulation**, with channels initiated at a 2 ha
   contributing area, the national optimum found for Sweden by Ågren and Lidberg (2019).

Without lake masking, breaching did not finish in over 80 minutes. Without burning
before masking, nodata leaked into land cells and the catchment came out 7.9% too small.

**Validation.** Contributing area at the lake outlet: 363.13 km² against 366.24 km² in
the SYKE division (−0.8%), IoU 0.97. The main difference is a 3.8 km² area of flat,
ditched peat near the outlet, where the divide follows the ditches. 59% of derived
channel cells lie within 10 m of a mapped NLS watercourse or ditch.

![Stream network and catchment validation](figures/flow_accumulation.png)

## 3. Catchment units
`src/03_catchments.py`

Units are stream-link sub-catchments for links with at least 1 km² contributing area.
Lakes of 10 ha or more act as unit boundaries, and the land draining directly into them
forms shoreline units. Units smaller than 0.1 km² are merged into a neighbour. The
result is 169 units (median 1.46 km²), each with its downstream unit recorded. Units of
1–3 km² are comparable to individual ditch networks. They nest within SYKE level-5 units
(median 98% of each unit's area in a single SYKE unit).

![Catchment units](figures/catchment_units.png)

## 4. Peatland, drainage and land use
`src/04_landuse_stats.py`

- **GTK/Luke Peatland site types of Finland 2023** (10 m) give the drainage status and
  site type of every peat pixel. Site types are grouped into mire groups: korpi (spruce
  mires), räme (pine bogs), neva (open mires), turvekangas (drained peatland forest, the
  end stage of forestry drainage) and peat fields. They are also grouped into three
  fertility classes.
- **CORINE Land Cover 2018** (20 m) for general land use.
- **Ditch density** from NLS narrow watercourses under 2 m wide.
- **GTK mire naturalness polygons** (classes 0–5) for area-weighted naturalness and the
  area of near-natural mire (class 3 or higher).

Categorical rasters are resampled to the 2 m unit grid by exact pixel replication, since
the 10 m and 20 m grids nest in the 2 m grid. Nearest-neighbour warping introduced
91 km² of spurious overlap between the drained and undrained layers.

**Cross-validation between sources** (Pearson r across units):

| Comparison | r |
|---|---|
| GTK peat extent vs CORINE peat classes | 0.93 |
| GTK drained share vs naturalness-polygon drainage | 0.84 |
| GTK drained peat vs ditch density | 0.90 |

![Land use per unit](figures/unit_landuse.png)

## 5. Sentinel-2 condition
`src/05_s2_condition.py`, Google Earth Engine

**Composite.** Sentinel-2 L2A, 15 June – 31 August of 2021–2025, with clouds masked by
Cloud Score+ (cs_cdf ≥ 0.6). NDVI and NDMI (B8A/B11) are computed per scene and
combined as a per-pixel median. A five-year summer median avoids dependence on a single
wet or dry year. Only MGRS tile 35VLL is used: the study area lies in the overlap of
three tiles, and including all of them would duplicate acquisitions. Result: 254 scenes,
median 97 clear observations per pixel.

**NDVI excess.** Forestry drainage lowers the water table and allows trees to establish
on formerly open or sparsely treed mire, so drained mire becomes greener. NDVI excess is
a pixel's NDVI minus the median NDVI of undrained pixels of the same mire group. Positive
values mean greener and more wooded than intact mire of that type. Reference groups:
- neva: undrained neva
- räme: undrained räme
- korpi and turvekangas: all undrained treed mire (undrained korpi is rare here, and
  turvekangas has no undrained form)

Drained räme has a median NDVI excess of +0.07, and drained turvekangas +0.11. At unit
level, NDVI excess correlates with drained share (r = 0.55) and GTK naturalness
(r = −0.59).

**NDMI was tested and not used.** NDMI separates drained from undrained open mire:
median 0.285 for drained neva against 0.333 for undrained neva. Under tree cover,
however, it is dominated by canopy water content. Drained räme (0.318) and turvekangas
(0.382) appear *wetter* than undrained räme (0.298). NDMI therefore cannot serve as a
drainage indicator across the catchment. Radar (Sentinel-1) or the OPTRAM model (Burdun et al. 2020) would
be needed to estimate wetness under canopy.

![Sentinel-2 condition](figures/s2_condition.png)

## 6. Prioritisation
`src/06_prioritise.py`

A weighted linear combination of seven indicators in three criteria. Each indicator is
scaled 0–1 by min-max scaling after clipping at the 5th and 95th percentiles, so single
extreme units do not compress the scale for the rest.

| Criterion | Indicator | Rationale |
|---|---|---|
| Need | Drained share of mire | Extent of degradation |
| Need | NDVI excess on drained mire | Observed vegetation response to drainage |
| Feasibility | Nutrient-poor share of drained mire | Poor sites have low timber value and are the standard restoration targets in Finnish practice (Similä et al. 2014) |
| Feasibility | Share of drained mire not yet turvekangas | Sites that retain mire vegetation recover faster after ditch blocking |
| Benefit | Drained mire as a share of unit land | Weight of drained peat in the unit's water balance; a share, so large units are not favoured for their size |
| Benefit | Lake position | 1 if the first lake of 10 ha or more downstream is Lestijärvi; 0.5 if another lake comes first and retains part of the load; 0 for the outlet unit below the lake |
| Benefit | Near-natural mire area in the unit | Restoring drained margins protects remaining intact mire |

Ditch density and the naturalness score were excluded because they largely repeat
drained share (r = 0.65 and −0.76). Units with no drained mire score 0 on need and
feasibility.

**Weighting scenarios.** The main ranking uses equal criterion weights; two alternatives
are reported:

| Scenario | Need / Feasibility / Benefit |
|---|---|
| Equal (main) | 1/3 / 1/3 / 1/3 |
| Need-weighted | 0.5 / 0.2 / 0.3 |
| Water protection | 0.35 / 0.25 / 0.4 (lake position and drained share stressed within benefit) |

**Sensitivity analysis.** 10,000 indicator weight vectors are drawn uniformly from the
simplex (Dirichlet with all parameters 1). For each unit, the median rank and the
proportion of runs in the top 10% are reported.

**Unit size check.** An earlier version used absolute drained-mire area (km²). It
correlated with unit size (Spearman 0.78), and large shoreline units entered the top 10%
mainly because of their size. Replacing it with drained mire as a share of unit land
reduced the rank–size correlation from −0.43 to −0.21. The overall ranking stayed
similar (Spearman 0.95 with the earlier version).

## 7. Summary figures
`src/07_summary_figures.py`

The overview map, the source–pathway–receptor map for the highest-ranked unit (flow path
traced along the D8 directions from the unit outlet to the lake) and NLS orthophotos
(1 m, open WMTS) of the three highest-ranked units.

## Data sources

| Data | Resolution | Date | Access | Licence |
|---|---|---|---|---|
| NLS elevation model 2 m | 2 m, LiDAR | scanning year varies by map sheet | OGC API Processes `avoin-paikkatieto.maanmittauslaitos.fi/tiedostopalvelu/ogcproc/v1/` (free API key) | CC BY 4.0 |
| NLS Topographic Database: lakes, watercourses, roads | vector, 1:5,000–1:10,000 | accessed Dec 2026 | OGC API Features `avoin-paikkatieto.maanmittauslaitos.fi/maastotiedot/features/v1` | CC BY 4.0 |
| NLS orthophotos | 1 m (WMTS level 13) | current | WMTS `avoin-karttakuva.maanmittauslaitos.fi/avoin/wmts` (layer `ortokuva`) | CC BY 4.0 |
| SYKE catchment division | vector, from a 10 m DEM | current | WFS `paikkatiedot.ymparisto.fi/geoserver/inspire_hy/wfs` | CC BY 4.0 |
| CORINE Land Cover 2018, Finland | 20 m | 2018 | `wwwd3.ymparisto.fi/d3/Static_rs/spesific/clc2018_fi20m.zip` | CC BY 4.0 |
| GTK/Luke Peatland site types of Finland 1.0 | 10 m | 2023 | GTK Hakku `hakku.gtk.fi` (free order) | CC BY 4.0 |
| GTK mire naturalness classification | vector | current | ArcGIS REST `gtkdata.gtk.fi/arcgis/rest/services/Turvevarat/Soiden_luonnontilaisuusluokitus/MapServer/0` | CC BY 4.0 |
| Sentinel-2 L2A (harmonised) | 10 / 20 m | Jun–Aug 2021–2025 | Earth Engine `COPERNICUS/S2_SR_HARMONIZED` | Copernicus open data terms |
| Cloud Score+ | 10 m | as Sentinel-2 | Earth Engine `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED` | see the Earth Engine data catalogue |

## References

- Ågren, A. M. and Lidberg, W. (2019). The importance of better mapping of stream
  networks using high resolution digital elevation models – upscaling from watershed
  scale to regional and national scales. *Hydrology and Earth System Sciences
  Discussions*, hess-2019-34.
- Burdun, I. et al. (2020). Satellite determination of peatland water table temporal
  dynamics by localizing representative pixels of a SWIR-based moisture index.
  *Remote Sensing of Environment* 242, 111736.
- Gorelick, N. et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for
  everyone. *Remote Sensing of Environment* 202, 18–27.
- Lidberg, W., Nilsson, M., Lundmark, T. and Ågren, A. M. (2017). Evaluating
  preprocessing methods of digital elevation models for hydrological modelling.
  *Hydrological Processes* 31, 4660–4668.
- Lindsay, J. B. (2016). Whitebox GAT: A case study in geomorphometric analysis.
  *Computers & Geosciences* 95, 75–84.
- Lindsay, J. B. (2016). Efficient hybrid breaching-filling sink removal methods for flow
  path enforcement in digital elevation models. *Hydrological Processes* 30, 846–857.
- Niemi, M. T. (2021). Improvements to stream extraction and soil wetness mapping within a
  forested catchment by increasing airborne LiDAR data density – a case study in
  Parkano, western Finland. *Silva Fennica* 55(5), article 10557.
  https://doi.org/10.14214/sf.10557
- Pasquarella, V. J. et al. (2023). Comprehensive quality assessment of optical satellite
  imagery using weakly supervised video learning (Cloud Score+). CVPR Workshops.
- Similä, M., Aapala, K. and Penttinen, J. (eds.) (2014). *Ecological restoration in
  drained peatlands – best practices from Finland*. Metsähallitus, Vantaa.

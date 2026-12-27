# 数据许可 · Data licence

| Tables | Licence |
|---|---|
| `state_climate`, `state_microbe`, `unit_climatology`, `unit_baseline`, `monitor_counts` | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL), contents under the [Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/) |
| `units_terrestrial.topojson` | CC BY 4.0, as the original |
| every other table in `dataset/` | [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (CC BY-SA 4.0) |

除了下面「例外」里列的，都可以用、改、转发，也可以商用。条件是写明来源，并且把改过的数据按同样的许可放出来。

Except for the parts listed under Exceptions, you may use, adapt and share all of them, also commercially, if you credit the source and release adapted data under the same licence.

Credit line:

> Digitaste. 全球生态总控台 / Global Ecology Console. Version 0.4. 2026. https://ecology.digitaste.ai. CC BY-SA 4.0 and ODbL 1.0.

## 为什么是同方式共享 · Why share-alike

Land temperature, and the microbial activity index computed from it, come from CRU TS 4.10 (Climatic Research Unit, University of East Anglia), which is under ODbL and asks for share-alike. Coordinates of many growing places come from DBpedia, which is under CC BY-SA 3.0.

## 还要一并致谢的来源 · Sources that ask for credit

Climatic Research Unit, University of East Anglia (CRU TS 4.10). GPCC, Deutscher Wetterdienst (precipitation). NOAA PSL, CPC, NCEI and GML. NASA GISS and NASA Ocean Biology Processing Group. ESA Ocean Colour Climate Change Initiative. RESOLVE Ecoregions 2017. ISRIC SoilGrids 2.0. Beck et al. Köppen-Geiger maps. Global Soil Respiration Database. GlobalFungi and SPUN. GBIF. FAO. GeoNames (CC BY 4.0) and DBpedia (CC BY-SA 3.0) for coordinates, marked row by row in `coord_source_id`. Natural Earth. UK GI register (Open Government Licence v3.0). The full list with links is `dataset/sources.csv`, and each paper keeps its own citation in the table that uses it.

## 例外 · Exceptions

| Part | Terms |
|---|---|
| Names and provinces of the marine ecoregions in `units.csv` | From Marine Ecoregions of the World (Spalding et al. 2007, The Nature Conservancy). TNC asks for credit, non-commercial use and no alteration. Ask TNC before commercial use of the names or outlines |
| Papers, reports and web pages named in the tables | Cited only. Rights stay with their authors and publishers |
| Digitaste name and logo | Not licensed |
| Fonts, d3 and topojson used by the map | Loaded from public servers under their own licences |

## 没有放进来的 · What was left out

These layers appear on the live map or were used in the work, but their terms do not clearly allow us to pass them on. Please get them from the original source.

| Layer | Reason |
|---|---|
| Outlines, areas and centre points of the 232 marine ecoregions, and grids made from them | TNC terms: non-commercial, no alteration |
| Cropland share per ecoregion | no licence stated on the dataset page |
| Dominant mycorrhizal type per ecoregion | licence of the maps not confirmed |
| North Pacific Gyre Oscillation index (NPGO) | free to use with citation, but no terms on redistribution |
| Marshall Southern Annular Mode index (the NOAA index `AAO` is included) | no licence stated |
| Burned area per ecoregion, 1997 to 2016, from GFED4.1s | free to use with citation, but no terms on redistribution |
| Sunspot number | CC BY-NC 4.0 |
| 136 drought and flood rows from GDACS | terms could not be checked |
| 293 algal bloom rows from HAEDAT | citation requested, but rights reserved |
| 321 growing places read from GAEZ v5 and MapSPAM grids | no licence stated on the pages we could open |

作者或数据方要求更正或撤下，请写信：https://www.digitaste.ai/contact/ 。先撤下，再核对。

An author or data owner who wants something corrected or removed can write through https://www.digitaste.ai/contact/. It is taken down first and checked afterwards.

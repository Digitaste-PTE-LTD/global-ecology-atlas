# 列说明 · Columns

Empty means unknown or not applicable. Text columns ending in `_zh` are Chinese, `_en` English.

## units.csv

生态区名录。The ecoregions. 1,079 rows.

| Column | Meaning |
|---|---|
| `unit_id` | ecoregion, joins to units.csv |
| `realm` | T land, M marine |
| `name_en` | English name from the source |
| `name_zh` | Chinese name, machine translated, not proofread |
| `biome_id` | biome number, land only |
| `biome_en` | biome |
| `biome_zh` | biome in Chinese |
| `biogeographic_realm_en` | biogeographic realm |
| `biogeographic_realm_zh` | realm in Chinese |
| `province_en` | marine province, marine only |
| `area_km2` | area, land only |
| `centroid_lon` | centre longitude, land only |
| `centroid_lat` | centre latitude, land only |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## units_terrestrial.topojson

陆地生态区轮廓（简化）。Outlines of the land ecoregions, simplified. 847 rows.

| Column | Meaning |
|---|---|
| `unit_id` | in the properties of each shape |

## unit_baseline.csv

默认设定：气候、地形、土壤、海水、菌群。Default setting: climate, relief, soil, sea water, microbes. 23,142 rows.

| Column | Meaning |
|---|---|
| `unit_id` | ecoregion, joins to units.csv |
| `var` | variable, see the list below |
| `value` | value |
| `unit` | unit |
| `period` | years the value stands for |
| `evidence` | microbial variables: direct, inferred or modelled |
| `n_sites` | soil fungi and soil respiration: measured sites inside the ecoregion; 0 means the biome average was used |
| `source_id` | source, joins to sources.csv; several are separated by ; |

Variables:

| var | Meaning |
|---|---|
| `bloom_month` | month of the climatological chlorophyll maximum, 1 to 12 |
| `chl_mean` | mg m-3 |
| `chl_seasonal_amp` | seasonal amplitude of surface chlorophyll-a, mg m-3 |
| `depth_mean` | m, positive down |
| `dtr_mean` | mean diurnal temperature range, degC |
| `elev_max` | m |
| `elev_mean` | m |
| `elev_min` | m |
| `fungal_richness_am` | arbuscular mycorrhizal fungi: virtual taxa per rarefied sample, geometric mean |
| `fungal_richness_ecm` | ectomycorrhizal fungi: taxa per rarefied sample, geometric mean |
| `koppen_dominant` | Koppen-Geiger class code, text |
| `koppen_share` | share of dominant class, 0 to 1 |
| `mic_activity_mean` | mean annual soil microbial activity index, unitless |
| `mic_season_amp` | seasonal amplitude of the soil microbial activity index, unitless |
| `nitrate_surface` | umol per kg |
| `o2_surface` | umol per kg |
| `p_ann` | mm |
| `p_driest_month` | mm |
| `p_seasonality` | coefficient of variation of monthly precipitation, percent |
| `p_wettest_month` | mm |
| `salinity` | PSU, surface |
| `shelf_share` | share of unit shallower than 200 m, 0 to 1 |
| `soil_cec` | cmol(c) per kg, topsoil |
| `soil_clay` | percent, topsoil |
| `soil_n` | g per kg, topsoil |
| `soil_ph` | pH in H2O, topsoil |
| `soil_respiration_ann` | annual soil respiration, g C m-2 yr-1 |
| `soil_sand` | percent, topsoil |
| `soil_soc` | g per kg, topsoil |
| `sst_coldest_month` | degC |
| `sst_mean_ann` | degC |
| `sst_warmest_month` | degC |
| `t_coldest_month` | degC |
| `t_mean_ann` | degC |
| `t_range_ann` | degC |
| `t_warmest_month` | degC |

## unit_climatology.csv

每月常态。Normal value for each month. 44,894 rows.

| Column | Meaning |
|---|---|
| `unit_id` | ecoregion, joins to units.csv |
| `month` | 1 to 12 |
| `var` | t, p, sst, sm, mica or chl, as in the tables below |
| `value` | value |
| `base_period` | years averaged |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## state_climate.csv.gz

逐季气候状态和偏离。Climate state and deviation by season. 421,585 rows.

| Column | Meaning |
|---|---|
| `unit_id` | ecoregion, joins to units.csv |
| `year` | year; DJF includes December of the year before |
| `season` | ANN, DJF, MAM, JJA, SON |
| `var` | t air temperature, p precipitation, sst sea surface temperature |
| `value` | degC, or mm per season |
| `anom` | difference from the 1991 to 2020 normal: degC, for p percent |
| `z` | the difference in standard deviations |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## state_microbe.csv.gz

逐季菌群活性、叶绿素、土壤湿度。Microbial activity, chlorophyll and soil moisture by season. 397,357 rows.

| Column | Meaning |
|---|---|
| `unit_id` | ecoregion, joins to units.csv |
| `year` | year; DJF includes December of the year before |
| `season` | ANN, DJF, MAM, JJA, SON |
| `var` | mica soil microbial activity index (inferred), chl surface chlorophyll-a, sm soil moisture |
| `value` | index without unit, mg per m3, or mm |
| `anom` | difference from the 1991 to 2020 normal; for chl the difference of log10 values from the 1998 to 2020 normal, so 0.3 is about twice the normal |
| `z` | the difference in standard deviations |
| `evidence` | direct, inferred or modelled |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## monitor_counts.csv

监测：每季有多少生态区越过关注线和预警线。Monitor: ecoregions beyond the watch and alert lines each season. 295 rows.

| Column | Meaning |
|---|---|
| `var` | mica (land) or chl (sea) |
| `year` | year; DJF includes December of the year before |
| `season` | ANN, DJF, MAM, JJA, SON |
| `units_with_data` | ecoregions with a value |
| `alert_low` | z of -2 or less |
| `watch_low` | z above -2, up to -1 |
| `watch_high` | z from 1 to below 2 |
| `alert_high` | z of 2 or more |
| `enough_data` | yes if at least half of the ecoregions have data; shares are only reported then |

## events.csv

重大事件：台风、火灾、火山、干旱、热浪、疫病等。Major events: storms, fires, eruptions, droughts, heatwaves, outbreaks. 903 rows.

| Column | Meaning |
|---|---|
| `event_id` | row; C ecological, M microbial |
| `type` | type |
| `cause` | natural, human, mixed or unknown |
| `name_en` | name |
| `name_zh` | name in Chinese |
| `start_date` | start |
| `end_date` | end |
| `lon` | longitude |
| `lat` | latitude |
| `magnitude` | size with its unit |
| `organism` | microbial events: organism |
| `evidence` | microbial events: direct, inferred or modelled |
| `food_relevance_zh` | why it matters for food, in Chinese |
| `summary_zh` | summary in Chinese |
| `summary_en` | summary |
| `unit_ids` | ecoregions touched, at most 80, separated by ; |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## modes.csv

气候模态指数说明。Climate mode indices. 26 rows.

| Column | Meaning |
|---|---|
| `index_id` | index |
| `name_en` | name |
| `name_zh` | name in Chinese |
| `what_it_measures_zh` | what it measures, in Chinese |
| `what_it_measures_en` | what it measures |
| `unit` | unit |
| `base_period` | base period |
| `first_year` | first year |
| `last_year` | last year |
| `last_month` | last month |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## modes_monthly.csv

气候模态逐月数值。Climate mode values by month. 22,750 rows.

| Column | Meaning |
|---|---|
| `index_id` | joins to modes.csv |
| `year` | year |
| `month` | month |
| `value` | value |

## enso_years.csv

厄尔尼诺和拉尼娜年份。El Niño and La Niña seasons. 78 rows.

| Column | Meaning |
|---|---|
| `season_label` | for example 2015-16 |
| `start_year` | first year |
| `phase` | el_nino, la_nina or neutral |
| `strength` | weak to very_strong |
| `peak_oni` | highest or lowest Oceanic Niño Index |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## atmosphere_annual.csv

大气：二氧化碳、甲烷、全球气温。Atmosphere: carbon dioxide, methane, global temperature. 255 rows.

| Column | Meaning |
|---|---|
| `year` | year |
| `var` | co2_ppm, ch4_ppb, gmst_anom_c |
| `value` | value |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## teleconnections.csv

遥相关：哪种气候模态影响哪里。Which climate mode affects which region. 192 rows.

| Column | Meaning |
|---|---|
| `tc_id` | row |
| `index_id` | climate mode |
| `phase` | pos or neg |
| `region_en` | region |
| `region_zh` | region in Chinese |
| `lon_min` | box, west |
| `lat_min` | box, south |
| `lon_max` | box, east |
| `lat_max` | box, north |
| `season` | season |
| `effect` | what the region tends to get |
| `strength` | strength |
| `confidence` | high, medium, low |
| `summary_zh` | summary in Chinese |
| `summary_en` | summary |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## commodities.csv

200 种作物、牲畜和水产。200 crops, animals and seafoods. 200 rows.

| Column | Meaning |
|---|---|
| `commodity_id` | food |
| `name_en` | name |
| `name_zh` | name in Chinese |
| `latin_name` | Latin name, checked against GBIF |
| `kingdom` | kingdom |
| `category` | category |
| `production_system` | how it is usually produced |
| `coupling` | 0 to 3, how far it is exposed to the weather; editors' judgement |
| `realm_type` | T land, M marine, F fresh water |
| `key_window_en` | life stage that decides quality; editors' judgement |
| `key_window_zh` | the same in Chinese |
| `quality_traits` | traits, separated by ; |
| `why_ecology_matters_zh` | why the environment matters, in Chinese; editors' judgement |
| `source_id` | source, joins to sources.csv; several are separated by ; |

## places.csv

产地、渔场和地理标志。Growing places, fishing grounds and geographical indications. 580 rows.

| Column | Meaning |
|---|---|
| `place_id` | row |
| `commodity_id` | food |
| `place_en` | place |
| `place_zh` | place in Chinese |
| `country_iso3` | country |
| `lon` | longitude |
| `lat` | latitude |
| `kind` | type of place |
| `detail` | rank, share or status given by the source |
| `harvest_months` | months, 1 to 12 |
| `unit_id` | ecoregion, joins to units.csv |
| `coord_source_id` | gazetteer the coordinates come from; empty means they come from the source itself or were set by the editors |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## rules.csv

天气和菌群怎样改变食物品质。How weather and microbes change food quality. 864 rows.

| Column | Meaning |
|---|---|
| `rule_id` | row |
| `food_en` | food |
| `food_zh` | food in Chinese |
| `category` | category |
| `latin_name` | Latin name |
| `life_stage` | life stage |
| `driver` | what changed |
| `condition` | condition in the study |
| `trigger` | state variable that switches the rule on, or none |
| `trait` | quality trait |
| `trait_detail` | what was measured |
| `direction` | increase, decrease, nonlinear, shift, no_effect or mixed |
| `effect_size` | size, if the study gives one |
| `mechanism_zh` | why, in Chinese |
| `mechanism_en` | why |
| `sensory_zh` | what it means for eating, in Chinese |
| `evidence_grade` | A to D, see RULES.md |
| `confidence` | high, medium, low |
| `study_region` | where |
| `microbe_group` | microbial rules: group |
| `microbe_evidence` | microbial rules: direct, inferred or modelled |
| `citation` | citation |
| `year` | year |
| `doi` | DOI |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## ferment_microbiota.csv

发酵食品里的菌群和产地。Microbes of fermented foods and their places. 233 rows.

| Column | Meaning |
|---|---|
| `fm_id` | row |
| `food_en` | food |
| `food_zh` | food in Chinese |
| `stage` | stage |
| `microbe_group` | group |
| `organism` | organism |
| `place_en` | place |
| `place_zh` | place in Chinese |
| `country_iso3` | country |
| `lon` | longitude |
| `lat` | latitude |
| `place_level` | how exact the place is |
| `native_or_starter` | native or added culture |
| `where_from` | where the microbe comes from |
| `sensory_role_zh` | what it does to flavour, in Chinese |
| `sensory_role_en` | what it does to flavour |
| `compound` | compound formed |
| `condition` | conditions |
| `evidence` | direct, inferred or modelled |
| `unit_id` | ecoregion, joins to units.csv |
| `coord_source_id` | gazetteer the coordinates come from |
| `citation` | citation |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## cases.csv

回测案例：某年某地的食物真的变了。Cases: years and places where food quality or yield changed. 127 rows.

| Column | Meaning |
|---|---|
| `case_id` | row |
| `year` | year |
| `season` | season or months |
| `place_en` | place |
| `place_zh` | place in Chinese |
| `country_iso3` | country |
| `lon` | longitude |
| `lat` | latitude |
| `food_en` | food |
| `food_zh` | food in Chinese |
| `category` | category |
| `drivers` | drivers, separated by ; |
| `event` | event |
| `trait` | trait |
| `direction` | direction |
| `metric` | what was measured |
| `value` | value |
| `unit` | unit of the value |
| `reference` | value it is compared with |
| `summary_zh` | summary in Chinese |
| `summary_en` | summary |
| `evidence_type` | official_statistic, peer_reviewed, industry_report or news |
| `unit_id` | ecoregion, joins to units.csv |
| `source_id` | source, joins to sources.csv; several are separated by ; |
| `url` | link |

## sources.csv

全部来源和许可。All sources with their licences. 837 rows.

| Column | Meaning |
|---|---|
| `source_id` | source |
| `title` | title |
| `organisation` | publisher or authors |
| `url` | link |
| `licence` | licence as found on the source's own pages |
| `licence_url` | link to the terms |
| `licence_tier` | open, attribution, nc (non-commercial), restricted (publisher copyright, cited only) or unknown |
| `retrieved_on` | date |
| `rows_using_it` | rows in these tables |

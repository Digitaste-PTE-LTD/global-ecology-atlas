# 全球生态总控台 · Global Ecology Console

1,079 个陆地和海洋生态区的默认设定，1982 年以来逐季的状态，重大事件和菌群活动，以及有文献出处的「天气怎样影响食物品质」规则。在线地图：https://ecology.digitaste.ai

Default settings for 1,079 land and marine ecoregions, their state season by season since 1982, major events and microbial activity, and sourced rules on how weather shifts food quality. Live map: https://ecology.digitaste.ai

Version 0.3, 2026-12-26. Trial version.

## 数据表 · Tables

All tables are in `dataset/`, UTF-8 CSV. The two large ones are gzipped, and pandas, R and DuckDB read them directly. Every column is explained in [docs/COLUMNS.md](docs/COLUMNS.md).

| File | 内容 · Content | Rows |
|---|---|---|
| `units.csv` | 生态区名录 · The ecoregions | 1,079 |
| `units_terrestrial.topojson` | 陆地生态区轮廓（简化） · Outlines of the land ecoregions, simplified | 847 |
| `unit_baseline.csv` | 默认设定：气候、地形、土壤、海水、菌群 · Default setting: climate, relief, soil, sea water, microbes | 23,142 |
| `unit_climatology.csv` | 每月常态 · Normal value for each month | 44,894 |
| `state_climate.csv.gz` | 逐季气候状态和偏离 · Climate state and deviation by season | 421,585 |
| `state_microbe.csv.gz` | 逐季菌群活性、叶绿素、土壤湿度 · Microbial activity, chlorophyll and soil moisture by season | 397,357 |
| `monitor_counts.csv` | 监测：每季有多少生态区越过关注线和预警线 · Monitor: ecoregions beyond the watch and alert lines each season | 295 |
| `events.csv` | 重大事件：台风、火灾、火山、干旱、热浪、疫病等 · Major events: storms, fires, eruptions, droughts, heatwaves, outbreaks | 903 |
| `modes.csv` | 气候模态指数说明 · Climate mode indices | 26 |
| `modes_monthly.csv` | 气候模态逐月数值 · Climate mode values by month | 22,750 |
| `enso_years.csv` | 厄尔尼诺和拉尼娜年份 · El Niño and La Niña seasons | 78 |
| `atmosphere_annual.csv` | 大气：二氧化碳、甲烷、全球气温 · Atmosphere: carbon dioxide, methane, global temperature | 255 |
| `teleconnections.csv` | 遥相关：哪种气候模态影响哪里 · Which climate mode affects which region | 192 |
| `commodities.csv` | 200 种作物、牲畜和水产 · 200 crops, animals and seafoods | 200 |
| `places.csv` | 产地、渔场和地理标志 · Growing places, fishing grounds and geographical indications | 580 |
| `rules.csv` | 天气和菌群怎样改变食物品质 · How weather and microbes change food quality | 845 |
| `ferment_microbiota.csv` | 发酵食品里的菌群和产地 · Microbes of fermented foods and their places | 233 |
| `cases.csv` | 回测案例：某年某地的食物真的变了 · Cases: years and places where food quality or yield changed | 127 |
| `sources.csv` | 全部来源和许可 · All sources with their licences | 826 |

`unit_id` 把所有表连起来：T 开头是陆地，M 开头是海洋。`source_id` 对应 `sources.csv`。

`unit_id` joins the tables: T is land, M is marine. `source_id` points to `sources.csv`.

## 怎么用 · Quick start

```python
import pandas as pd
units = pd.read_csv("dataset/units.csv")
state = pd.read_csv("dataset/state_climate.csv.gz")
# the ten ecoregions furthest above their June to August normal in 2022
s = state[(state["var"] == "t") & (state.year == 2022) & (state.season == "JJA")]
print(s.nlargest(10, "z").merge(units, on="unit_id")[["name_en", "anom", "z"]])
```

Check the tables: `python3 tools/check_dataset.py`

Run the map on your own computer:

```bash
python3 tools/fetch_site_data.py        # copies the four data files of the live map into site/data/
python3 -m http.server 8000 --directory site
```

## 文件夹 · Folders

| Folder | Content |
|---|---|
| `dataset/` | the tables |
| `site/` | code of the map: plain HTML, CSS and JavaScript with d3 and topojson, no build step |
| `pipeline/` | scripts that compute the seasonal and default tables from the original grids |
| `tools/` | check the tables, fetch the map data |
| `docs/` | columns, methods, monitor thresholds |

`pipeline/` is published so that every number can be traced. It does not run from this repository alone. See [docs/METHODS.md](docs/METHODS.md).

## 不能拿来说什么 · What it cannot tell you

- 菌群活性指数是用气温和土壤湿度推算的，不是菌群数量。The microbial activity index is inferred from temperature and soil moisture. It is not a count of microbes.
- 规则说的是文献里见到的方向，不是对某个农场、某一批货的预测。Rules give the direction seen in published studies. They do not predict a given farm or batch.
- 回测案例是收集来的，不是严格的验证。The cases were collected, not drawn as a strict test.
- 事件多少受各地上报习惯影响，不能当趋势。Event counts depend on reporting and are not a trend.
- 中文生态区名是机器翻译，还没有逐条校对。Chinese ecoregion names are machine translations and have not been proofread.

## 规矩和许可 · Rules and licence

- 数据怎么进、怎么查、怎么改：[RULES.md](RULES.md)。提修改：[CONTRIBUTING.md](CONTRIBUTING.md)。
- Code: [MIT](LICENSE). Data: CC BY-SA 4.0, and ODbL 1.0 for the climate and microbial activity tables. Details, and the layers we may not pass on, are in [LICENSE-DATA.md](LICENSE-DATA.md).
- How to cite: [CITATION.cff](CITATION.cff).

Made by [Digitaste Pte. Ltd.](https://www.digitaste.ai) (爱味觉), Singapore.

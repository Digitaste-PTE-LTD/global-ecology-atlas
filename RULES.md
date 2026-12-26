# 规矩 · Rules

中文在前，英文在后。两个版本不一致时，以中文为准。

## 1. 什么数据能进来

1. **先看许可，再看内容。** 每个来源进来之前，要在 `sources.csv` 里写明许可、链接和取得日期。
2. 成片的数据（栅格、整张表、整套名录）只有在许可明确允许再分发时，才放进这个仓库。许可没写、只写「请引用」、或只许非商业使用的，不放。唯一的例外是 232 个海洋生态区的名称，没有名称这些行就没法辨认，条件写在 [LICENSE-DATA.md](LICENSE-DATA.md)。
3. 单条事实（某年某地发生了什么、某篇论文测到什么方向）可以收，但要用自己的话写，并附出处链接。不抄原文句子。
4. 不收个人信息，不收没有公开出处的内部数据。

## 2. 证据怎么标

1. 每条规则、案例、事件都要有打得开的出处。写的人必须读过摘要或正文，不能只看标题。
2. 规则的证据分四级：A 荟萃分析或系统综述，B 对照实验，C 田间观察或长期序列，D 综述、行业报告或专家说法。
3. 菌群数据分三类：`direct` 直接测到菌群，`inferred` 从结果或环境推断，`modelled` 模型预测。推断的不能写成实测。
4. 编辑自己判断的内容要标成判断，不能混进有出处的内容里。

## 3. 谁来查

写的人和查的人必须是两方。查到什么程度，看错了的后果：

| 后果 | 例子 | 进来之前 |
|---|---|---|
| 高 | 毒素、疫病、安全限量 | 两方分别重开出处核对，数字逐个对 |
| 中 | 食物品质规则、回测案例、产地 | 一方重开出处核对方向和数字 |
| 低 | 译名、错别字、坏链接 | 直接改 |

会让人得出错误结论的问题没有解决，这批数据就不发布。

这一节从 0.4 版起适用于新进来的数据。0.3 版的规则、案例、事件和发酵菌群是抽查的，产地没有独立审计，数字见 [docs/METHODS.md](docs/METHODS.md)。

## 4. 监测线不许事后改

1. 基准是每个生态区自己 1991 到 2020 年同一季的常态。叶绿素从 1998 年才有卫星数据，用它自己的基期。
2. 偏离满 1 个标准差叫关注，满 2 个叫预警。连续两季以上同方向偏离叫持续。
3. 要换标准，先把新标准和理由写下来，再去算，并升一个版本号。不能先看结果再挑标准。
4. 当季有数据的生态区不到一半，就不报这一季的占比。

## 5. 更新

1. 每年 3、6、9、12 月的 18 日左右更新气温、降水、海温、土壤湿度、叶绿素、气候模态和监测。
2. 更新要过三关才发布：旧年份里变动超过 0.5 个标准差的不超过 2%；页面数字和独立重算完全一致；页面打开没有报错。
3. 事件、规则、产地和案例由人更新，不跟着季度走。
4. 最近一年的数值是暂定的，来源修订后会变。

## 6. 编号和版本

1. 编号一旦发布就不改含义，也不给别的内容用。
2. 撤下的行写进 [CHANGELOG.md](CHANGELOG.md)，写明编号和原因。
3. 改了数字、方向或标准，版本号要升。

## 7. 谁说了算

1. Digitaste 负责维护，决定什么进来，改动直接合并到 `main`。
2. 有争议时看证据：等级高的优先，同级看哪一个更贴近当地和当时的条件。定不下来就标成有争议，两边都写。
3. 作者或数据方要求更正或撤下时，先撤下再核对。联系：https://www.digitaste.ai/contact/

---

If the two versions differ, the Chinese one prevails.

## 1. What may enter

1. **Licence first, content second.** Before a source is used, its licence, link and retrieval date go into `sources.csv`.
2. Bulk data (grids, whole tables, whole registers) enter this repository only if the licence clearly allows redistribution. Sources with no stated licence, with only a request for citation, or limited to non-commercial use stay out. The one exception is the names of the 232 marine ecoregions, without which those rows could not be identified. Their terms are in [LICENSE-DATA.md](LICENSE-DATA.md).
3. Single facts (what happened where in a given year, which direction a paper measured) may enter if written in our own words with a link to the source. No sentences are copied.
4. No personal data, and no internal data without a public source.

## 2. How evidence is marked

1. Every rule, case and event has a source that can be opened. Whoever writes the row has read the abstract or the text, not only the title.
2. Rules carry one of four grades: A meta-analysis or systematic review, B controlled experiment, C field observation or long series, D narrative review, industry report or expert statement.
3. Microbial data are `direct` (the community was measured), `inferred` (worked out from an outcome or from the environment) or `modelled`. Inferred values are never described as measurements.
4. An editor's own judgement is marked as such and kept apart from sourced content.

## 3. Who checks

The person who writes a row is not the one who checks it. The depth of the check follows the harm an error could do:

| Harm | Examples | Before it enters |
|---|---|---|
| High | toxins, disease outbreaks, safety limits | two parties reopen the source separately and compare every number |
| Medium | food quality rules, cases, growing places | one party reopens the source and compares direction and numbers |
| Low | names, typing errors, dead links | corrected directly |

A batch is not released while a problem that could lead readers to a wrong conclusion is open.

This section applies to data added from version 0.4 on. In version 0.3 the rules, cases, events and fermentation microbes were checked by sample and the growing places were not audited independently. See [docs/METHODS.md](docs/METHODS.md) for the numbers.

## 4. Monitor thresholds are not changed after the fact

1. The baseline is each ecoregion's own normal for the same season, 1991 to 2020. Satellite chlorophyll starts in 1998 and uses its own base period.
2. One standard deviation from normal is watch, two is alert. Two or more seasons running in the same direction is persistent.
3. A new threshold is written down with its reason before anything is computed, and the version number goes up. Thresholds are never picked after looking at the result.
4. If fewer than half of the ecoregions have data in a season, no share is reported for it.

## 5. Updates

1. Temperature, precipitation, sea temperature, soil moisture, chlorophyll, climate modes and the monitor are updated around the 18th of March, June, September and December.
2. An update is released only if no more than 2% of settled values moved by over 0.5 standard deviations, the numbers on the page equal an independent recount, and the page opens without errors.
3. Events, rules, growing places and cases are updated by people, outside the quarterly cycle.
4. Values for the latest year are provisional and change when the sources are revised.

## 6. Identifiers and versions

1. A published identifier keeps its meaning and is never reused.
2. Withdrawn rows are listed in [CHANGELOG.md](CHANGELOG.md) with the identifier and the reason.
3. A change to a number, a direction or a threshold raises the version number.

## 7. Who decides

1. Digitaste maintains the project, decides what enters and merges changes straight into `main`.
2. Disputes are settled on evidence: the higher grade first, then the study closest to the place and conditions in question. If that does not settle it, the row is marked as disputed and both sides are shown.
3. When an author or data owner asks for a correction or removal, the row is taken down first and checked afterwards. Contact: https://www.digitaste.ai/contact/

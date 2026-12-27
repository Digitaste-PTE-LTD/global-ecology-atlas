# 改动记录 · Changelog

## 0.5 (2026-12-27)

- 加了 AI 对话。提问以后，模型决定查什么，查询在页面里用地图自己的数据完成，回答边写边显示。生态区、食物、事件和出处都能点开。
- 网站版通过 `site/ask.php` 接 DeepSeek 或 Claude 接口，看密钥决定。密钥只放在服务器上的 `ask-config.php`，样例见 `site-config-example.php`。没有密钥时，页面不显示对话。

Chat with the database. The model decides what to look up, the lookups run in the page on the map's own data, and the answer streams in. Ecoregions, foods, events and sources in an answer can be opened. On the website `site/ask.php` talks to DeepSeek or Claude, depending on the key; the key stays on the server in `ask-config.php`, see `site-config-example.php`. Without a key the page shows no chat.

## 0.4 (2026-12-27)

界面重做，规则更正和补充。New interface, rules corrected and added.

**更正 · Correction.** 10 条讲低温的规则在 0.3 版里被误接到“偏热”，方向反了：F2-0004、F2-0023、F2-0069、F2-0080、F2-0081、F2-0092、F2-0123、F2-0149、F3-0002、F3-0085。现在都由“偏冷”触发，构建脚本加了检查。Ten low-temperature rules were wired to heat in version 0.3 and fired on the opposite weather. They now fire on cold, and the build stops if this happens again.

**新增 · Added.** 19 条肉质规则，来自 11 篇文献，由写规则以外的一方逐条对过摘要。16 条能由天气触发，3 条只作参考。3 条冰冻条件的规则只在最冷月低于 0 度的地方生效。Nineteen meat rules from eleven papers, each compared with its abstract by a second party. Sixteen can be fired by weather, three are kept as reference. Three freezing rules apply only where the coldest month averages below 0 °C.

界面 · Interface:

- 地图铺满屏幕，图层在右边竖栏，时间轴在底部，电脑和手机同一套用法。
- 打开就是最新一季。点一个地方，先给出这一年对当地食物的影响，原因和数据折叠在下面。
- 可以搜食物、产地和生态区。食物页按当年受影响程度排序。
- 事件可以单独点开。新增“关于”页，写明判断办法、缺口和出处。

The map fills the screen, layers sit in a bar on the right and the timeline along the bottom, on computers and phones alike. It opens on the newest quarter. Picking a place gives the effect on local foods first, with reasons and data folded below. Search covers foods, growing places and ecoregions; foods are ranked by how much the year affects them; events open on their own; an About panel explains the method, the gaps and the sources.

## 0.3 (2026-12-26)

第一次公开。First public release.

- 1,079 个生态区的默认设定，1982 到 2026 年的逐季状态，事件，规则，产地，发酵菌群，回测案例。
- 菌群监测：关注线 1 个标准差，预警线 2 个。
- 地图加了手机版。
- 从这一版起，撤下的行会列在这里。

Defaults for 1,079 ecoregions, seasonal state from 1982 to 2026, events, rules, growing places, fermentation microbes and cases. Microbial monitor with a watch line at one and an alert line at two standard deviations. Phone layout for the map. Rows withdrawn from now on will be listed here.

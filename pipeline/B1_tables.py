#!/usr/bin/env python3
"""Lane B1: write teleconnections.csv and sources.csv.
Every row cites a page, image or literature record that was opened.
Bounding boxes: rows taken from the NOAA Climate.gov maps are converted from pixel boxes read off the
1800 x 782 px images (see px()); all other boxes are the lane author's approximate outline of the region
named by the source. When lon_min > lon_max the box crosses the antimeridian.
Run: python3 -I pipeline/B1_tables.py
"""
import csv, os

OUT = '/opt/eco/store/B1'
TODAY = '2026-12-25'


def px(x0, x1, y0, y1):
    """Pixel box on the Climate.gov ENSO maps -> (lon_min, lon_max, lat_min, lat_max).
    Calibration from coast landmarks: lon = (x - 97) / 5.03 deg east, lat = (449 - y) / 5.05."""
    def lon(x):
        v = (x - 97) / 5.03
        if v > 180:
            v -= 360
        return int(round(v))
    def lat(y):
        return int(round((449 - y) / 5.05))
    return (lon(x0), lon(x1), lat(y1), lat(y0))


CG = 'https://www.climate.gov/sites/default/files/2021-10/'
MAPS = {
    ('pos', 'DJF'): ('ElNinoDJF.jpg', 'El Niño', '厄尔尼诺', 'December to February', '12月至次年2月'),
    ('pos', 'JJA'): ('ElNinoJJA.jpg', 'El Niño', '厄尔尼诺', 'June to August', '6至8月'),
    ('neg', 'DJF'): ('LaNinaDJF.jpg', 'La Niña', '拉尼娜', 'December to February', '12月至次年2月'),
    ('neg', 'JJA'): ('LaNinaJJA.jpg', 'La Niña', '拉尼娜', 'June to August', '6至8月'),
}
EFF_EN = {'wet': 'wetter than normal', 'drought': 'drier than normal', 'heat': 'warmer than normal', 'cold': 'cooler than normal'}
EFF_ZH = {'wet': '偏湿', 'drought': '偏干', 'heat': '偏暖', 'cold': '偏冷'}

# (phase, season, region_en, region_zh, pixel box, [effects], strength)
MAP_ROWS = [
 ('pos', 'DJF', 'Alaska, western Canada and northern United States', '阿拉斯加、加拿大西部和美国北部', (1075, 1415, 120, 240), ['heat'], 'moderate'),
 ('pos', 'DJF', 'Japan and Korea', '日本和朝鲜半岛', (722, 840, 227, 302), ['heat'], 'moderate'),
 ('pos', 'DJF', 'South Asia and mainland Southeast Asia', '南亚和中南半岛', (443, 760, 290, 400), ['heat'], 'moderate'),
 ('pos', 'DJF', 'South-east China', '中国东南部', (645, 748, 294, 343), ['wet'], 'moderate'),
 ('pos', 'DJF', 'Maritime Continent (Indonesia, Malaysia, Philippines)', '海洋大陆（印度尼西亚、马来西亚、菲律宾）', (557, 778, 352, 488), ['drought', 'heat'], 'strong'),
 ('pos', 'DJF', 'Western tropical North Pacific (Philippine Sea toward Hawaii)', '热带西北太平洋（菲律宾海至夏威夷以西）', (760, 1165, 325, 420), ['drought'], 'moderate'),
 ('pos', 'DJF', 'Northern Australia, New Guinea and south-west Pacific islands', '澳大利亚北部、新几内亚和西南太平洋岛屿', (620, 1035, 455, 565), ['drought'], 'strong'),
 ('pos', 'DJF', 'Central and eastern equatorial Pacific', '赤道中东太平洋', (865, 1515, 410, 498), ['wet'], 'strong'),
 ('pos', 'DJF', 'South-eastern Africa', '非洲东南部', (200, 342, 502, 635), ['drought', 'heat'], 'strong'),
 ('pos', 'DJF', 'Equatorial East Africa', '赤道东非', (243, 290, 420, 480), ['wet'], 'moderate'),
 ('pos', 'DJF', 'Northern South America (Guianas and northern Brazil)', '南美洲北部（圭亚那地区和巴西北部）', (1565, 1720, 410, 487), ['drought'], 'strong'),
 ('pos', 'DJF', 'South-eastern Brazil', '巴西东南部', (1640, 1725, 505, 596), ['heat'], 'moderate'),
 ('pos', 'DJF', 'Southern Brazil, Uruguay and north-east Argentina', '巴西南部、乌拉圭和阿根廷东北部', (1578, 1670, 577, 658), ['wet'], 'strong'),
 ('pos', 'DJF', 'United States Southwest and northern Mexico', '美国西南部和墨西哥北部', (1320, 1400, 258, 320), ['wet'], 'moderate'),
 ('pos', 'DJF', 'United States Gulf Coast and Southeast', '美国墨西哥湾沿岸和东南部', (1363, 1524, 275, 327), ['wet', 'cold'], 'strong'),
 ('pos', 'DJF', 'South-eastern Australia', '澳大利亚东南部', (760, 882, 600, 652), ['heat'], 'moderate'),
 ('pos', 'JJA', 'India', '印度', (444, 549, 303, 390), ['drought'], 'strong'),
 ('pos', 'JJA', 'Indonesia, Philippines and New Guinea', '印度尼西亚、菲律宾和新几内亚', (623, 860, 365, 500), ['drought'], 'strong'),
 ('pos', 'JJA', 'Eastern Australia', '澳大利亚东部', (740, 870, 500, 642), ['drought'], 'strong'),
 ('pos', 'JJA', 'Central equatorial Pacific', '赤道中太平洋', (920, 1202, 390, 530), ['wet'], 'moderate'),
 ('pos', 'JJA', 'South-west Pacific (Coral Sea, Fiji, Tonga, northern New Zealand)', '西南太平洋（珊瑚海、斐济、汤加、新西兰北部）', (782, 1098, 500, 655), ['drought', 'cold'], 'moderate'),
 ('pos', 'JJA', 'Central America, Caribbean and northern South America', '中美洲、加勒比和南美洲北部', (1449, 1634, 344, 418), ['drought', 'heat'], 'moderate'),
 ('pos', 'JJA', 'West coast of South America (Ecuador, Peru, northern Chile)', '南美洲西海岸（厄瓜多尔、秘鲁、智利北部）', (1479, 1575, 432, 610), ['heat'], 'strong'),
 ('pos', 'JJA', 'Central Chile', '智利中部', (1528, 1568, 607, 655), ['wet'], 'moderate'),
 ('pos', 'JJA', 'South-eastern Brazil', '巴西东南部', (1610, 1747, 493, 612), ['heat'], 'moderate'),
 ('neg', 'DJF', 'Alaska, western Canada and northern United States', '阿拉斯加、加拿大西部和美国北部', (1093, 1433, 132, 250), ['cold'], 'moderate'),
 ('neg', 'DJF', 'Pacific Northwest and northern California', '美国太平洋西北地区和加利福尼亚北部', (1270, 1310, 202, 262), ['wet'], 'moderate'),
 ('neg', 'DJF', 'Ohio and Tennessee valleys', '俄亥俄河谷和田纳西河谷', (1460, 1500, 248, 285), ['wet'], 'moderate'),
 ('neg', 'DJF', 'United States southern tier and northern Mexico', '美国南部各州和墨西哥北部', (1340, 1527, 277, 337), ['drought', 'heat'], 'strong'),
 ('neg', 'DJF', 'Japan and Korea', '日本和朝鲜半岛', (719, 839, 222, 299), ['cold'], 'moderate'),
 ('neg', 'DJF', 'South-east China and Taiwan', '中国东南部和台湾', (664, 736, 295, 357), ['drought'], 'moderate'),
 ('neg', 'DJF', 'Maritime Continent (Indonesia, Malaysia, Philippines)', '海洋大陆（印度尼西亚、马来西亚、菲律宾）', (565, 815, 355, 500), ['wet'], 'strong'),
 ('neg', 'DJF', 'Western tropical North Pacific', '热带西北太平洋', (700, 1175, 323, 420), ['wet'], 'moderate'),
 ('neg', 'DJF', 'Northern Australia, New Guinea and south-west Pacific islands', '澳大利亚北部、新几内亚和西南太平洋岛屿', (650, 1050, 455, 567), ['wet'], 'strong'),
 ('neg', 'DJF', 'Central and eastern equatorial Pacific', '赤道中东太平洋', (920, 1525, 414, 491), ['drought', 'cold'], 'strong'),
 ('neg', 'DJF', 'West Africa (Guinea coast)', '西非（几内亚湾沿岸）', (12, 125, 360, 427), ['cold'], 'moderate'),
 ('neg', 'DJF', 'Equatorial East Africa', '赤道东非', (237, 288, 428, 486), ['drought'], 'strong'),
 ('neg', 'DJF', 'Southern Africa', '非洲南部', (204, 350, 503, 638), ['wet', 'cold'], 'strong'),
 ('neg', 'DJF', 'Northern South America (Guianas and northern Brazil)', '南美洲北部（圭亚那地区和巴西北部）', (1571, 1722, 420, 490), ['wet'], 'strong'),
 ('neg', 'DJF', 'South-eastern Brazil', '巴西东南部', (1637, 1722, 506, 592), ['cold'], 'moderate'),
 ('neg', 'JJA', 'West Africa (Guinea coast)', '西非（几内亚湾沿岸）', (18, 138, 357, 428), ['cold'], 'moderate'),
 ('neg', 'JJA', 'South and Southeast Asia', '南亚和东南亚', (425, 770, 280, 468), ['cold'], 'moderate'),
 ('neg', 'JJA', 'India', '印度', (450, 548, 290, 372), ['wet'], 'strong'),
 ('neg', 'JJA', 'Indonesia', '印度尼西亚', (565, 805, 404, 525), ['wet'], 'strong'),
 ('neg', 'JJA', 'Eastern New Guinea', '新几内亚东部', (772, 855, 438, 500), ['wet', 'heat'], 'moderate'),
 ('neg', 'JJA', 'Eastern Australia, Coral Sea and northern New Zealand', '澳大利亚东部、珊瑚海和新西兰北部', (770, 1028, 452, 653), ['heat'], 'moderate'),
 ('neg', 'JJA', 'Central equatorial Pacific', '赤道中太平洋', (920, 1202, 387, 527), ['drought'], 'moderate'),
 ('neg', 'JJA', 'Tasmania and far south-east Australia', '塔斯马尼亚和澳大利亚东南端', (805, 865, 627, 668), ['wet'], 'moderate'),
 ('neg', 'JJA', 'Central America, Caribbean and northern South America', '中美洲、加勒比和南美洲北部', (1455, 1634, 350, 420), ['wet', 'cold'], 'moderate'),
 ('neg', 'JJA', 'West coast of South America (Ecuador, Peru, northern Chile)', '南美洲西海岸（厄瓜多尔、秘鲁、智利北部）', (1476, 1572, 433, 615), ['cold'], 'strong'),
 ('neg', 'JJA', 'Uruguay, north-east Argentina and southern Brazil', '乌拉圭、阿根廷东北部和巴西南部', (1578, 1665, 578, 676), ['drought'], 'strong'),
]

U = {
 'warm': 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/impacts/warm_impacts.shtml',
 'faq': 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ensofaq.shtml',
 'wenso': 'https://en.wikipedia.org/wiki/El_Ni%C3%B1o%E2%80%93Southern_Oscillation',
 'wiod': 'https://en.wikipedia.org/wiki/Indian_Ocean_Dipole',
 'wsam': 'https://en.wikipedia.org/wiki/Antarctic_oscillation',
 'wpdo': 'https://en.wikipedia.org/wiki/Pacific_decadal_oscillation',
 'wnao': 'https://en.wikipedia.org/wiki/North_Atlantic_oscillation',
 'wamo': 'https://en.wikipedia.org/wiki/Atlantic_multidecadal_oscillation',
 'wao': 'https://en.wikipedia.org/wiki/Arctic_oscillation',
 'bomiod': 'http://www.bom.gov.au/climate/iod/',
 'bomsam': 'http://www.bom.gov.au/climate/sam/',
 'aoml': 'https://www.aoml.noaa.gov/phod/amo_faq.php',
 'nwfsc': 'https://www.fisheries.noaa.gov/west-coast/science-data/climate-and-atmospheric-indicators',
 'spc': 'https://oceanfish.spc.int/en/environmental-research/oceanographic-variability',
 'fao': 'https://openknowledge.fao.org/server/api/core/bitstreams/1273bc36-339b-43d2-8163-af4d805f2ad2/content/sofia/2024/impacts-marine-fisheries-aquaculture.html',
 'hare': 'https://cig.uw.edu/publications/inverse-production-regimes-alaskan-and-west-coast-pacific-salmon/',
 'mantua': 'https://doi.org/10.1175/1520-0477(1997)078<1069:apicow>2.0.co;2',
 'chavez': 'https://doi.org/10.1126/science.1075880',
 'cai': 'https://doi.org/10.1029/2009gl039902',
 'wangcai': 'https://doi.org/10.1186/s40562-020-00168-2',
 'huijnen': 'https://pmc.ncbi.nlm.nih.gov/articles/PMC4886261',
 'pnas': 'https://pmc.ncbi.nlm.nih.gov/articles/PMC7382209',
 'gillett': 'https://doi.org/10.1029/2006gl027721',
 'selv': 'https://doi.org/10.1002/joc.869',
 'podesta': 'https://doi.org/10.1175/1520-0450(1999)038<1488:abgcyi>2.0.co;2',
 'ucm': 'https://docta.ucm.es/handle/20.500.14352/59841',
 'npgo': 'http://www.o3d.org/npgo/',
 'nao': 'https://www.cpc.ncep.noaa.gov/data/teledoc/nao.shtml',
 'pna': 'https://www.cpc.ncep.noaa.gov/data/teledoc/pna.shtml',
 'ea': 'https://www.cpc.ncep.noaa.gov/data/teledoc/ea.shtml',
 'wp': 'https://www.cpc.ncep.noaa.gov/data/teledoc/wp.shtml',
 'ep': 'https://www.cpc.ncep.noaa.gov/data/teledoc/ep.shtml',
 'eawr': 'https://www.cpc.ncep.noaa.gov/data/teledoc/eawruss.shtml',
 'scand': 'https://www.cpc.ncep.noaa.gov/data/teledoc/scand.shtml',
}
INDIA = (68, 89, 8, 31)
ATL_MDR = (-90, -20, 8, 30)
SE_AUS = (140, 154, -39, -28)

# index, phase, region_en, region_zh, box, season, effect, strength, confidence, zh, en, source_id, url_key
T = [
 # ---- ENSO, text sources
 ('ONI', 'pos', 'Central and eastern equatorial Pacific', '赤道中东太平洋', (153, -78, -10, 8), 'DJF', 'sst_warm', 'strong', 'high',
  '厄尔尼诺期间赤道中东太平洋海水异常偏暖，对流和降水随之东移，北半球冬春季最明显。', 'During El Niño the equatorial central and eastern Pacific is abnormally warm, and cloudiness and rainfall move there, most clearly in boreal winter and spring.', 'B1-S024', 'warm'),
 ('ONI', 'pos', 'North-west India', '印度西北部', (68, 78, 22, 32), 'JJA', 'drought', 'strong', 'high',
  '厄尔尼诺年夏季印度季风降水偏少，西北部最明显，农作物受损。', 'In El Niño summers Indian monsoon rainfall tends to fall short, most of all in north-west India where crops suffer.', 'B1-S024', 'warm'),
 ('ONI', 'pos', 'West coast of tropical South America (Ecuador and northern Peru)', '南美洲热带西海岸（厄瓜多尔和秘鲁北部）', (-82, -76, -8, 2), 'DJF', 'wet', 'strong', 'high',
  '厄尔尼诺期间南美洲热带西海岸偏湿，平时干旱的厄瓜多尔和秘鲁北部沿海出现降雨。', 'El Niño brings wetter conditions to the west coast of tropical South America, including rain on the normally arid coast of Ecuador and northern Peru.', 'B1-S024', 'warm'),
 ('ONI', 'pos', 'Tropical North Atlantic hurricane region', '热带北大西洋飓风区', ATL_MDR, 'SON', 'cyclone_fewer', 'strong', 'high',
  '厄尔尼诺年8至10月热带北大西洋高空西风增强，垂直风切变偏大，飓风活动减少。', 'In El Niño years stronger upper-level westerlies raise vertical wind shear over the tropical North Atlantic in August to October and hurricane activity drops.', 'B1-S025', 'faq'),
 ('ONI', 'pos', 'Eastern tropical North Pacific', '热带东北太平洋', (-140, -90, 8, 25), 'SON', 'cyclone_more', 'moderate', 'high',
  '厄尔尼诺年8至10月热带东北太平洋垂直风切变偏小，飓风活动增多。', 'In El Niño years wind shear is below average over the eastern tropical North Pacific in August to October and hurricane activity increases.', 'B1-S025', 'faq'),
 ('ONI', 'neg', 'Tropical North Atlantic hurricane region', '热带北大西洋飓风区', ATL_MDR, 'SON', 'cyclone_more', 'strong', 'high',
  '拉尼娜年8至10月热带北大西洋垂直风切变减小，飓风活动增多。', 'In La Niña years vertical wind shear over the tropical North Atlantic is reduced in August to October and hurricane activity increases.', 'B1-S025', 'faq'),
 ('ONI', 'neg', 'Eastern tropical North Pacific', '热带东北太平洋', (-140, -90, 8, 25), 'SON', 'cyclone_fewer', 'moderate', 'high',
  '拉尼娜年8至10月热带东北太平洋垂直风切变偏大，飓风活动减少。', 'In La Niña years wind shear is above average over the eastern tropical North Pacific in August to October and hurricane activity decreases.', 'B1-S025', 'faq'),
 ('ONI', 'pos', 'Peru coastal upwelling system', '秘鲁沿岸上升流区', (-84, -70, -18, -3), 'MAM', 'upwelling_weak', 'strong', 'high',
  '厄尔尼诺削弱南美洲西海岸富营养冷水的上涌，2至4月影响最关键，秘鲁近海出现鱼类死亡，鳀鱼等渔业受损。', 'El Niño cuts the upwelling of cold nutrient-rich water along the west coast of South America, most critically in February to April, causing fish kills off Peru and hurting the anchoveta fishery.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Northern Peru and Ecuador coast', '秘鲁北部和厄瓜多尔沿海', (-82, -76, -8, 2), 'MAM', 'wet', 'strong', 'medium',
  '厄尔尼诺年4至10月秘鲁北部和厄瓜多尔沿海天气偏暖且多雨，强事件时发生大洪水。', 'El Niño is linked with warm and very wet months from April to October on the coasts of northern Peru and Ecuador, with major flooding in strong events.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Queensland coast', '昆士兰沿海', (138, 155, -28, -10), 'DJF', 'cyclone_fewer', 'moderate', 'medium',
  '厄尔尼诺期间南太平洋热带气旋生成区东移，登陆昆士兰的概率约减半。', 'During El Niño cyclone formation in the South Pacific shifts east and landfall on Queensland becomes about half as likely.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Central South Pacific islands (Tonga, Niue, Cook Islands, French Polynesia)', '南太平洋中部岛屿（汤加、纽埃、库克群岛、法属波利尼西亚）', (176, -135, -25, -5), 'DJF', 'cyclone_more', 'moderate', 'medium',
  '厄尔尼诺期间纽埃、法属波利尼西亚、汤加、图瓦卢和库克群岛等岛国的热带气旋风险升高。', 'During El Niño the tropical cyclone risk rises for island nations such as Niue, French Polynesia, Tonga, Tuvalu and the Cook Islands.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Micronesia', '密克罗尼西亚', (135, 172, 3, 15), 'SON', 'cyclone_more', 'moderate', 'medium',
  '厄尔尼诺期间西北太平洋热带气旋生成位置东移，密克罗尼西亚更易受影响，中国受影响的可能性降低。', 'During El Niño western Pacific cyclone formation shifts east, so Micronesia is more likely and China less likely to be hit.', 'B1-S030', 'wenso'),
 ('ONI', 'neg', 'South China coast', '中国华南沿海', (105, 125, 18, 32), 'SON', 'cyclone_more', 'moderate', 'medium',
  '拉尼娜年西太平洋热带气旋生成位置和副热带高压脊西移，登陆中国的威胁增加。', 'In La Niña years cyclone formation and the subtropical ridge shift west across the western Pacific, raising the landfall threat in China.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'South-eastern Australia', '澳大利亚东南部', SE_AUS, 'DJF', 'fire_more', 'moderate', 'medium',
  '厄尔尼诺事件之后澳大利亚东南部出现严重丛林火灾季的风险升高，与印度洋偶极子正位相叠加时更明显。', 'The risk of a significant bushfire season in south-eastern Australia is higher after an El Niño, especially when it coincides with a positive Indian Ocean Dipole.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Northern tropical Australia', '澳大利亚北部热带地区', (120, 146, -20, -11), 'DJF', 'drought', 'moderate', 'medium',
  '厄尔尼诺年澳大利亚北部季风爆发推迟两到六周，北部热带降雨减少。', 'In El Niño years the monsoon onset over tropical Australia is delayed by two to six weeks and rainfall over the northern tropics is reduced.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Borneo', '婆罗洲', (108, 119, -4, 7), 'SON', 'fire_more', 'strong', 'medium',
  '1982至83年、1997至98年和2015至16年厄尔尼诺期间，婆罗洲热带森林经历长时间干旱并发生大范围火灾。', 'In the 1982-83, 1997-98 and 2015-16 events Bornean tropical forests went through prolonged dry spells with widespread fires.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Amazon basin', '亚马孙流域', (-75, -50, -12, 3), 'ANN', 'fire_more', 'moderate', 'medium',
  '强厄尔尼诺期间亚马孙热带森林出现长时间干旱和大范围火灾，森林结构和物种组成随之改变。', 'In strong El Niño events Amazonian forests saw prolonged dry periods and widespread fires that changed forest structure and species composition.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Amazon basin, Colombia and Central America', '亚马孙流域、哥伦比亚和中美洲', (-92, -50, -12, 15), 'ANN', 'drought', 'moderate', 'medium',
  '厄尔尼诺年亚马孙流域部分地区、哥伦比亚和中美洲天气偏干偏热。', 'El Niño years bring drier and hotter weather to parts of the Amazon basin, Colombia and Central America.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'New Zealand east coast', '新西兰东海岸', (172, 179, -46, -37), 'DJF', 'drought', 'moderate', 'medium',
  '厄尔尼诺年夏季新西兰西风偏强或偏多，东海岸偏干的风险升高。', 'In El Niño summers New Zealand has stronger or more frequent westerlies and the east coast runs a higher risk of dry conditions.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Fiji and Samoa', '斐济和萨摩亚', (176, -168, -20, -12), 'ANN', 'drought', 'moderate', 'medium',
  '厄尔尼诺期间斐济通常偏干并可能形成干旱，萨摩亚群岛降雨偏少、气温偏高，可引发干旱和森林火灾。', 'During El Niño Fiji is usually drier and may slide into drought, and the Samoan islands get less rain and higher temperatures that can lead to drought and forest fires.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Hawaii', '夏威夷', (-161, -154, 18, 23), 'MAM', 'drought', 'moderate', 'medium',
  '厄尔尼诺年冬末和春季夏威夷偏干。', 'In El Niño years late winter and spring are drier than average in Hawaii.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'West and south coasts of South Africa', '南非西海岸和南海岸', (14, 27, -36, -28), 'ANN', 'upwelling_weak', 'moderate', 'medium',
  '厄尔尼诺期间驱动上升流的东南风减弱，南非西、南海岸近岸海水偏暖。', 'During El Niño the south-easterly winds that drive upwelling weaken, leaving coastal waters off western and southern South Africa warmer than normal.', 'B1-S030', 'wenso'),
 ('ONI', 'neg', 'West and south coasts of South Africa', '南非西海岸和南海岸', (14, 27, -36, -28), 'ANN', 'upwelling_strong', 'moderate', 'medium',
  '拉尼娜期间东南风增强，南非西、南海岸近岸海水偏冷。', 'During La Niña the same south-easterly winds strengthen and coastal waters off western and southern South Africa turn colder.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Western Asia', '西亚', (35, 65, 25, 40), 'DJF', 'wet', 'weak', 'medium',
  '西亚11月至次年4月雨季的降水在厄尔尼诺位相平均偏多。', 'Precipitation in the November to April rainy season of Western Asia is higher on average in the El Niño phase.', 'B1-S030', 'wenso'),
 ('ONI', 'neg', 'Western Asia', '西亚', (35, 65, 25, 40), 'DJF', 'drought', 'weak', 'medium',
  '西亚11月至次年4月雨季的降水在拉尼娜位相平均偏少。', 'Precipitation in the November to April rainy season of Western Asia is lower on average in the La Niña phase.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Tropical coral reef belt', '热带珊瑚礁带', (-180, 180, -25, 25), 'ANN', 'other', 'strong', 'medium',
  '1997至98年和2015至16年厄尔尼诺期间发生全球性珊瑚大规模白化，礁区渔业资源受影响。效应类型为珊瑚白化。', 'Global mass coral bleaching was recorded in the 1997-98 and 2015-16 El Niño events, which also affects reef fisheries. Effect type: coral bleaching.', 'B1-S030', 'wenso'),
 ('ONI', 'neg', 'Coastal Peru and Chile', '秘鲁和智利沿海', (-82, -70, -35, -5), 'ANN', 'drought', 'moderate', 'medium',
  '拉尼娜期间秘鲁和智利沿海地区出现干旱。', 'During La Niña drought affects the coastal regions of Peru and Chile.', 'B1-S030', 'wenso'),
 ('ONI', 'neg', 'Central Andes and Bolivian lowlands', '安第斯中部和玻利维亚低地', (-69, -62, -18, -11), 'DJF', 'wet', 'moderate', 'medium',
  '拉尼娜使安第斯中部降雨偏多，玻利维亚贝尼省莫霍斯平原发生严重洪水。', 'La Niña brings above-normal rainfall to the central Andes and severe flooding on the Llanos de Mojos in Beni, Bolivia.', 'B1-S030', 'wenso'),
 ('ONI', 'pos', 'Southern Rockies and Sierra Nevada', '落基山脉南段和内华达山脉', (-122, -104, 33, 40), 'DJF', 'wet', 'moderate', 'medium',
  '厄尔尼诺年落基山脉南段和内华达山脉降雪多于平均，上中西部和五大湖各州降雪明显偏少。', 'In El Niño winters snowfall is above average in the southern Rockies and the Sierra Nevada and well below normal in the Upper Midwest and Great Lakes states.', 'B1-S030', 'wenso'),
 # ---- ENSO and fisheries, crops
 ('ONI', 'pos', 'Western and central equatorial Pacific tuna grounds', '中西部赤道太平洋金枪鱼渔场', (140, -150, -10, 10), 'ANN', 'other', 'strong', 'high',
  '厄尔尼诺使中西太平洋金枪鱼围网渔获位置随暖池东移而东移，各岛国专属经济区的渔获量和收入随之变化。厄尔尼诺扩大暖水产卵场，有利于鲣鱼和黄鳍金枪鱼补充。效应类型为分布东移。', 'El Niño shifts purse-seine tuna catches in the western and central Pacific eastward with the warm pool, changing catch and revenue in island exclusive economic zones; it also extends warm spawning habitat for skipjack and yellowfin. Effect type: eastward distribution shift.', 'B1-S041', 'spc'),
 ('ONI', 'neg', 'Western and central equatorial Pacific tuna grounds', '中西部赤道太平洋金枪鱼渔场', (140, -150, -10, 10), 'ANN', 'other', 'moderate', 'medium',
  '拉尼娜缩小鲣鱼和黄鳍金枪鱼的产卵区并降低补充量，南太平洋长鳍金枪鱼的趋势相反。效应类型为补充量变化。', 'La Niña restricts spawning areas and lowers recruitment of skipjack and yellowfin, while South Pacific albacore shows the opposite trend. Effect type: recruitment change.', 'B1-S041', 'spc'),
 ('ONI', 'pos', 'Eastern Pacific island exclusive economic zones', '太平洋东部岛国专属经济区', (170, -150, -12, 8), 'ANN', 'other', 'moderate', 'medium',
  '2023年厄尔尼诺期间鲣鱼东移，最东部太平洋岛国专属经济区的捕捞受益；黄鳍金枪鱼在西部专属经济区更易被围网捕获。效应类型为分布东移。', 'In the 2023 El Niño skipjack moved east, which helped fishing in the easternmost Pacific island zones through the end of 2023, while yellowfin became more available to purse seiners in the western zones. Effect type: eastward distribution shift.', 'B1-S042', 'fao'),
 ('ONI', 'pos', 'Peruvian anchoveta grounds', '秘鲁鳀鱼渔场', (-84, -70, -18, -3), 'ANN', 'upwelling_weak', 'strong', 'high',
  '厄尔尼诺缩小鳀鱼的栖息地和饵料，影响其分布、繁殖和补充。2023年秘鲁工业捕捞上岸量比2022年减少50%。', 'El Niño shrinks anchoveta habitat and food and disturbs distribution, reproduction and recruitment; Peruvian industrial landings in 2023 were 50 percent lower than in 2022.', 'B1-S042', 'fao'),
 ('ONI', 'pos', 'Philippine seaweed farming areas', '菲律宾海藻养殖区', (117, 127, 5, 19), 'ANN', 'other', 'moderate', 'medium',
  '厄尔尼诺干旱条件下水温和盐度升高，损害菲律宾的麒麟菜类养殖，该产业支撑约20万个家庭农场。效应类型为养殖海藻受损。', 'Higher temperature and salinity under dry El Niño conditions harmed farmed elkhorn sea moss in the Philippines, a crop that supports about 200,000 family farms. Effect type: seaweed crop damage.', 'B1-S042', 'fao'),
 ('ONI', 'pos', 'India', '印度', INDIA, 'JJA', 'drought', 'strong', 'high',
  '1950至1999年间，13个厄尔尼诺年中有12年印度粮食总产下降，降幅为1%至15%；夏季尼诺3区海温与粮食产量显著负相关。', 'Over 1950-99 Indian foodgrain production fell by 1 to 15 percent in 12 of 13 warm ENSO years, and summer Niño 3 temperature was inversely related to production.', 'B1-S050', 'selv'),
 ('ONI', 'pos', 'Argentine Pampas', '阿根廷潘帕斯', (-65, -57, -39, -31), 'DJF', 'wet', 'moderate', 'medium',
  '厄尔尼诺年阿根廷潘帕斯玉米和高粱单产偏高的年份多于随机预期。季节按当地夏季作物生长期标注。', 'In warm ENSO events maize and sorghum yields in the Argentine Pampas are above normal more often than chance would give. Season set to the local summer crop period.', 'B1-S051', 'podesta'),
 ('ONI', 'neg', 'Argentine Pampas', '阿根廷潘帕斯', (-65, -57, -39, -31), 'DJF', 'drought', 'moderate', 'medium',
  '拉尼娜年阿根廷潘帕斯玉米和高粱单产偏低，减产幅度平均大于厄尔尼诺年的增产幅度。季节按当地夏季作物生长期标注。', 'In cold ENSO events maize and sorghum yields in the Argentine Pampas drop, and the drop is on average larger than the gain in warm events. Season set to the local summer crop period.', 'B1-S051', 'podesta'),
 ('ONI', 'pos', 'Southern Sumatra and southern Kalimantan', '苏门答腊南部和加里曼丹南部', (100, 117, -5, 0), 'SON', 'fire_more', 'strong', 'high',
  '强厄尔尼诺抑制海洋大陆降水。2015年9至10月苏门答腊南部和加里曼丹南部持续干燥，火烧入排水后的泥炭地，碳排放为1997年以来最高，烟霾影响数百万人。', 'Strong El Niño suppresses rainfall over maritime Southeast Asia; in September to October 2015 southern Sumatra and southern Kalimantan dried out, fires spread into drained peat, and fire carbon emissions were the largest since 1997.', 'B1-S047', 'huijnen'),
 # ---- Indian Ocean Dipole
 ('DMI', 'pos', 'Southern and south-eastern Australia', '澳大利亚南部和东南部', (135, 153, -39, -28), 'JJA', 'drought', 'strong', 'high',
  '印度洋偶极子正位相时澳大利亚西北方向水汽减少，冬春季澳大利亚部分地区降雨偏少。', 'A positive Indian Ocean Dipole reduces the moisture available north-west of Australia, which often means less winter and spring rainfall over parts of the country.', 'B1-S028', 'bomiod'),
 ('DMI', 'pos', 'Southern and south-eastern Australia', '澳大利亚南部和东南部', (135, 153, -39, -28), 'SON', 'drought', 'strong', 'high',
  '印度洋偶极子正位相通常在8至10月达到峰值，澳大利亚南部尤其东南部春季降雨明显低于平均。', 'Positive events peak between August and October, and spring rainfall over southern Australia, the south-east in particular, is well below average.', 'B1-S032', 'wiod'),
 ('DMI', 'pos', 'Southern and south-eastern Australia', '澳大利亚南部和东南部', (135, 153, -39, -28), 'SON', 'heat', 'moderate', 'high',
  '印度洋偶极子正位相时澳大利亚部分地区冬春季气温偏高。', 'A positive Indian Ocean Dipole often brings higher winter and spring temperatures to parts of Australia.', 'B1-S028', 'bomiod'),
 ('DMI', 'neg', 'Southern Australia', '澳大利亚南部', (115, 153, -39, -28), 'JJA', 'wet', 'strong', 'high',
  '印度洋偶极子负位相通常给澳大利亚南部部分地区带来偏多的冬春季降雨。', 'A negative Indian Ocean Dipole typically brings above-average winter and spring rainfall to parts of southern Australia.', 'B1-S028', 'bomiod'),
 ('DMI', 'neg', 'Southern Australia', '澳大利亚南部', (115, 153, -39, -28), 'SON', 'wet', 'strong', 'high',
  '印度洋偶极子负位相时东印度洋偏暖，气流把水汽带向澳大利亚南部，春季降雨偏多。', 'In the negative phase the eastern Indian Ocean is warm and winds carry moisture toward southern Australia, lifting spring rainfall.', 'B1-S032', 'wiod'),
 ('DMI', 'pos', 'East Africa short-rains region', '东非小雨季地区', (33, 48, -8, 10), 'SON', 'wet', 'strong', 'high',
  '印度洋偶极子正位相时东非10至12月小雨季降雨偏多。2019年底降雨量约为常年的三倍，多国发生洪水和滑坡。', 'A positive Indian Ocean Dipole lifts the October to December short rains over East Africa; late 2019 rainfall was about three times normal with floods and landslides in several countries.', 'B1-S032', 'wiod'),
 ('DMI', 'pos', 'Western Indonesia', '印度尼西亚西部', (95, 120, -10, 5), 'SON', 'drought', 'strong', 'medium',
  '印度洋偶极子正位相时东印度洋偏冷，印度尼西亚邻近陆地容易干旱。', 'In the positive phase the eastern Indian Ocean cools, which tends to cause drought on adjacent land in Indonesia.', 'B1-S032', 'wiod'),
 ('DMI', 'pos', 'Western tropical Indian Ocean', '热带西印度洋', (50, 70, -10, 10), 'SON', 'sst_warm', 'strong', 'high',
  '印度洋偶极子正位相时热带西印度洋海温偏暖、降水偏多。', 'In the positive phase the western tropical Indian Ocean is warmer with more precipitation.', 'B1-S028', 'bomiod'),
 ('DMI', 'pos', 'South-eastern tropical Indian Ocean (off Sumatra and Java)', '热带东南印度洋（苏门答腊和爪哇外海）', (90, 110, -10, 0), 'SON', 'sst_cold', 'strong', 'high',
  '印度洋偶极子正位相时热带东南印度洋海温偏冷。', 'In the positive phase the south-eastern tropical Indian Ocean is cooler than normal.', 'B1-S028', 'bomiod'),
 ('DMI', 'neg', 'South-eastern tropical Indian Ocean (off Sumatra and Java)', '热带东南印度洋（苏门答腊和爪哇外海）', (90, 110, -10, 0), 'SON', 'sst_warm', 'strong', 'high',
  '印度洋偶极子负位相时东印度洋偏暖、降水偏多，西印度洋偏冷偏干。', 'In the negative phase the eastern Indian Ocean is warmer and wetter while the west is cooler and drier.', 'B1-S032', 'wiod'),
 ('DMI', 'pos', 'Victoria, south-east Australia', '澳大利亚东南部维多利亚州', (141, 150, -39, -34), 'DJF', 'fire_more', 'strong', 'high',
  '1950年以来21个严重丛林火灾季中有11个之前出现了印度洋偶极子正位相。正位相使维多利亚州春季降雨偏少、气温偏高，为随后夏季的火灾创造条件。', 'Of 21 significant bushfire seasons since 1950, 11 followed a positive Indian Ocean Dipole; the positive phase lowers spring rainfall and raises temperatures in Victoria, preconditioning summer fires.', 'B1-S046', 'cai'),
 ('DMI', 'pos', 'Eastern Australia', '澳大利亚东部', (140, 154, -39, -24), 'DJF', 'fire_more', 'strong', 'medium',
  '2018年和2019年连续两年印度洋偶极子正位相与中太平洋型厄尔尼诺同时出现，为2019至20年澳大利亚黑色夏季丛林大火准备了创纪录的干热条件。', 'Two consecutive years (2018 and 2019) of positive Indian Ocean Dipole together with central Pacific El Niño preconditioned the record dry and hot anomalies before the 2019-20 Australian black summer fires.', 'B1-S053', 'wangcai'),
 # ---- Southern Annular Mode
 ('SAM', 'pos', 'Eastern Australia (East Gippsland to south-east Queensland)', '澳大利亚东部（东吉普斯兰至昆士兰东南部）', (147, 154, -38, -26), 'JJA', 'wet', 'moderate', 'medium',
  '南半球环状模正位相时冬季来自塔斯曼海的向岸气流增强，澳大利亚东部降雨偏多。', 'In the positive phase stronger onshore flow from the Tasman Sea brings more winter rain to eastern Australia.', 'B1-S033', 'wsam'),
 ('SAM', 'pos', 'South-west Western Australia', '西澳大利亚州西南部', (114, 120, -35, -30), 'JJA', 'drought', 'moderate', 'medium',
  '南半球环状模正位相时西风带南缩，澳大利亚南部和西南部冬季降雨偏少，高山积雪减少。', 'In the positive phase the westerly belt contracts south and winter rainfall drops over southern and south-western Australia, with less alpine snow.', 'B1-S033', 'wsam'),
 ('SAM', 'pos', 'Southern Victoria and Tasmania', '维多利亚州南部和塔斯马尼亚', (140, 149, -44, -36), 'JJA', 'drought', 'moderate', 'medium',
  '南半球环状模正位相时澳大利亚南部冬季降雨偏少。', 'In the positive phase winter rainfall is lower over southern Australia.', 'B1-S033', 'wsam'),
 ('SAM', 'pos', 'Eastern Australia', '澳大利亚东部', (145, 154, -38, -24), 'DJF', 'wet', 'moderate', 'medium',
  '南半球环状模正位相时春夏季潮湿的向岸气流使澳大利亚东部偏凉或偏湿，极端高温的可能性降低。', 'In the positive phase humid onshore flow makes late spring and summer cooler or wetter in eastern Australia and extreme heat less likely.', 'B1-S033', 'wsam'),
 ('SAM', 'neg', 'Eastern Australia', '澳大利亚东部', (145, 154, -38, -24), 'SON', 'drought', 'moderate', 'medium',
  '南半球环状模负位相时澳大利亚东部春夏季降雨减少。', 'In the negative phase spring and summer rainfall decreases over eastern Australia.', 'B1-S033', 'wsam'),
 ('SAM', 'neg', 'Eastern Australia', '澳大利亚东部', (145, 154, -38, -24), 'DJF', 'heat', 'moderate', 'medium',
  '南半球环状模负位相时澳大利亚东部春夏季出现热浪的可能性升高。', 'In the negative phase the chance of spring and summer heatwaves rises over eastern Australia.', 'B1-S033', 'wsam'),
 ('SAM', 'neg', 'Southern and south-western Australia', '澳大利亚南部和西南部', (114, 149, -44, -30), 'JJA', 'wet', 'moderate', 'medium',
  '南半球环状模负位相时西风带北移，澳大利亚南部和西南部冬季偏湿，高山降雪范围扩大。', 'In the negative phase the westerly belt moves toward the equator and winter is wetter than normal in southern and south-western Australia, with more widespread snow.', 'B1-S033', 'wsam'),
 ('SAM', 'neg', 'East of the Great Dividing Range, Australia', '澳大利亚大分水岭以东', (148, 154, -37, -27), 'JJA', 'fire_more', 'moderate', 'medium',
  '南半球环状模负位相时冬季东海岸偏干，越过大分水岭的焚风使山脉以东气温和火险明显升高。', 'In the negative phase the east coast is drier in winter and foehn winds off the Great Dividing Range raise temperatures and fire danger east of the ranges.', 'B1-S033', 'wsam'),
 ('SAM', 'neg', 'Southern Australia', '澳大利亚南部', (115, 153, -39, -30), 'SON', 'heat', 'moderate', 'medium',
  '南半球环状模负位相期间春季澳大利亚南部出现极端气温的概率加倍。', 'During a negative phase southern Australia has double the chance of extreme temperatures in spring.', 'B1-S029', 'bomsam'),
 ('SAM', 'neg', 'Northern and central Australia', '澳大利亚北部和中部', (120, 148, -28, -12), 'JJA', 'heat', 'moderate', 'medium',
  '南半球环状模负位相期间秋冬季澳大利亚北部和中部出现极端气温的概率加倍。', 'During a negative phase northern and central Australia have double the chance of extreme temperatures in autumn and winter.', 'B1-S029', 'bomsam'),
 ('SAM', 'pos', 'Central Chile', '智利中部', (-72, -70, -37, -30), 'ANN', 'drought', 'strong', 'medium',
  '南半球环状模正位相与智利中部偏干相联系，其长期正向趋势部分由平流层臭氧损耗驱动，与该地区的干旱化有关。', 'The positive phase goes with drier conditions in central Chile, and its persistent positive trend, partly driven by stratospheric ozone depletion, is linked to drying there.', 'B1-S048', 'pnas'),
 ('SAM', 'pos', 'Patagonia', '巴塔哥尼亚', (-75, -66, -52, -40), 'ANN', 'drought', 'moderate', 'medium',
  '南半球环状模正位相与巴塔哥尼亚偏干相联系。', 'The positive phase goes with drier conditions in Patagonia.', 'B1-S048', 'pnas'),
 ('SAM', 'pos', 'New Zealand', '新西兰', (166, 179, -47, -34), 'ANN', 'drought', 'moderate', 'medium',
  '南半球环状模正位相与新西兰偏干相联系。', 'The positive phase goes with drier conditions in New Zealand.', 'B1-S048', 'pnas'),
 ('SAM', 'pos', 'Tasmania', '塔斯马尼亚', (144, 149, -44, -40), 'ANN', 'drought', 'moderate', 'medium',
  '南半球环状模正位相与塔斯马尼亚偏干相联系。', 'The positive phase goes with drier conditions in Tasmania.', 'B1-S048', 'pnas'),
 ('SAM', 'pos', 'Antarctica', '南极大陆', (-180, 180, -90, -65), 'ANN', 'cold', 'moderate', 'high',
  '台站观测表明南半球环状模正位相时南极大陆显著偏冷。', 'Station observations show a significant cooling over Antarctica in the positive phase.', 'B1-S049', 'gillett'),
 ('SAM', 'pos', 'Australia', '澳大利亚', (113, 154, -39, -11), 'ANN', 'cold', 'weak', 'medium',
  '台站观测表明南半球环状模正位相时澳大利亚大部偏冷。', 'Station observations show cooling over much of Australia in the positive phase.', 'B1-S049', 'gillett'),
 ('SAM', 'pos', 'Antarctic Peninsula', '南极半岛', (-70, -55, -72, -63), 'ANN', 'heat', 'moderate', 'high',
  '台站观测表明南半球环状模正位相时南极半岛显著偏暖。', 'Station observations show a significant warming over the Antarctic Peninsula in the positive phase.', 'B1-S049', 'gillett'),
 ('SAM', 'pos', 'Argentina', '阿根廷', (-72, -54, -52, -25), 'ANN', 'heat', 'weak', 'medium',
  '台站观测表明南半球环状模正位相时阿根廷偏暖。', 'Station observations show warming over Argentina in the positive phase.', 'B1-S049', 'gillett'),
 # ---- NAO
 ('NAO', 'pos', 'Northern Europe and Scandinavia', '北欧和斯堪的纳维亚', (-10, 30, 50, 70), 'DJF', 'wet', 'strong', 'high',
  '北大西洋涛动强正位相时冬季北欧和斯堪的纳维亚降水偏多。', 'Strong positive phases bring above-average winter precipitation to northern Europe and Scandinavia.', 'B1-S026', 'nao'),
 ('NAO', 'pos', 'Northern Europe', '北欧', (-10, 30, 50, 70), 'DJF', 'heat', 'strong', 'high',
  '北大西洋涛动强正位相时北欧气温偏高。', 'Strong positive phases bring above-average temperatures across northern Europe.', 'B1-S026', 'nao'),
 ('NAO', 'pos', 'Southern and central Europe', '南欧和中欧', (-10, 25, 36, 47), 'DJF', 'drought', 'strong', 'high',
  '北大西洋涛动强正位相时冬季南欧和中欧降水偏少，地中海雨养冬小麦和橄榄的水分供给减少。', 'Strong positive phases bring below-average winter precipitation to southern and central Europe, the rain source for Mediterranean winter wheat and olives.', 'B1-S026', 'nao'),
 ('NAO', 'pos', 'Southern Europe and the Middle East', '南欧和中东', (-10, 45, 30, 45), 'DJF', 'cold', 'moderate', 'medium',
  '北大西洋涛动强正位相时南欧和中东常常偏冷。', 'Strong positive phases often bring below-average temperatures to southern Europe and the Middle East.', 'B1-S026', 'nao'),
 ('NAO', 'pos', 'Eastern United States', '美国东部', (-90, -70, 30, 45), 'DJF', 'heat', 'moderate', 'high',
  '北大西洋涛动强正位相时美国东部气温偏高。', 'Strong positive phases bring above-average temperatures to the eastern United States.', 'B1-S026', 'nao'),
 ('NAO', 'pos', 'Greenland', '格陵兰', (-60, -20, 60, 80), 'DJF', 'cold', 'moderate', 'high',
  '北大西洋涛动强正位相时格陵兰气温偏低。', 'Strong positive phases bring below-average temperatures to Greenland.', 'B1-S026', 'nao'),
 ('NAO', 'neg', 'Northern Europe', '北欧', (-10, 30, 50, 70), 'DJF', 'cold', 'strong', 'high',
  '北大西洋涛动负位相时北欧冬季寒冷干燥，风暴路径南移。', 'In the negative phase northern Europe has cold, dry winters as storms track south.', 'B1-S035', 'wnao'),
 ('NAO', 'neg', 'Southern Europe and North Africa', '南欧和北非', (-10, 25, 30, 45), 'DJF', 'wet', 'strong', 'high',
  '北大西洋涛动负位相时南欧和北非风暴活动和降雨增多。', 'In the negative phase storm activity and rainfall increase over southern Europe and North Africa.', 'B1-S035', 'wnao'),
 ('NAO', 'neg', 'Upper central and north-eastern United States', '美国中北部和东北部', (-95, -68, 38, 48), 'DJF', 'cold', 'moderate', 'medium',
  '北大西洋涛动负位相时美国中北部和东北部冬季出现寒潮和大雪。', 'In the negative phase the upper central and north-eastern United States see winter cold outbreaks and heavy snowstorms.', 'B1-S035', 'wnao'),
 ('NAO', '', 'Spain', '西班牙', (-9, 3, 36, 44), 'ANN', 'other', 'moderate', 'low',
  '西班牙的研究发现柠檬、小麦、黑麦和橄榄的单产与北大西洋涛动指数显著相关，与ENSO的关系较弱。该记录未给出相关方向，位相列留空。效应类型为作物单产相关。', 'A Spanish study found lemon, wheat, rye and olive yields significantly related to the NAO index and only weakly to ENSO. The record opened does not state the direction, so the phase column is left empty. Effect type: crop yield association.', 'B1-S052', 'ucm'),
 ('NAO', 'pos', 'North Sea', '北海', (-4, 9, 51, 61), 'ANN', 'sst_warm', 'moderate', 'medium',
  '北大西洋涛动正位相使北海变暖，鳕鱼仔鱼存活率下降。', 'The positive phase warms the North Sea, which reduces the survival of cod larvae.', 'B1-S035', 'wnao'),
 ('NAO', 'pos', 'Labrador Sea', '拉布拉多海', (-62, -48, 52, 62), 'ANN', 'sst_cold', 'moderate', 'medium',
  '北大西洋涛动正位相使拉布拉多海变冷，鳕鱼仔鱼存活率同样下降，雪蟹种群则在偏冷时期兴旺。', 'The positive phase cools the Labrador Sea, which also lowers cod larval survival, while snow crab thrived in the cooler regime.', 'B1-S035', 'wnao'),
 ('NAO', 'pos', 'Gulf of Maine and Georges Bank', '缅因湾和乔治浅滩', (-71, -65, 40, 45), 'ANN', 'upwelling_weak', 'moderate', 'medium',
  '北大西洋涛动正位相时美国东海岸偏暖偏湿，表层海水变暖变淡，上升流和生产力下降，影响乔治浅滩和缅因湾。', 'In the positive phase the United States east coast is warmer and wetter, and warmer, fresher surface water reduces upwelling and productivity on Georges Bank and in the Gulf of Maine.', 'B1-S035', 'wnao'),
 # ---- AO
 ('AO', 'pos', 'Scotland and Scandinavia', '苏格兰和斯堪的纳维亚', (-8, 30, 55, 70), 'DJF', 'wet', 'moderate', 'medium',
  '北极涛动正位相时苏格兰和斯堪的纳维亚偏湿。季节按冬季标注，来源未写明季节。', 'In the positive phase Scotland and Scandinavia are wetter. Season set to winter; the source does not state one.', 'B1-S037', 'wao'),
 ('AO', 'pos', 'Mediterranean', '地中海地区', (-6, 36, 30, 45), 'DJF', 'drought', 'moderate', 'medium',
  '北极涛动正位相时地中海地区偏干。季节按冬季标注，来源未写明季节。', 'In the positive phase the Mediterranean is drier. Season set to winter; the source does not state one.', 'B1-S037', 'wao'),
 ('AO', 'pos', 'United States east of the Rocky Mountains', '美国落基山脉以东', (-105, -70, 30, 48), 'DJF', 'heat', 'moderate', 'medium',
  '北极涛动正位相时美国落基山脉以东气温高于常年。', 'In the positive phase the United States east of the Rocky Mountains is warmer than normal.', 'B1-S037', 'wao'),
 ('AO', 'pos', 'Greenland and Newfoundland', '格陵兰和纽芬兰', (-60, -20, 47, 80), 'DJF', 'cold', 'moderate', 'medium',
  '北极涛动正位相时格陵兰和纽芬兰比常年冷。', 'In the positive phase Greenland and Newfoundland are colder than usual.', 'B1-S037', 'wao'),
 ('AO', 'pos', 'Alaska', '阿拉斯加', (-168, -130, 55, 71), 'DJF', 'wet', 'weak', 'medium',
  '北极涛动正位相时阿拉斯加偏湿。', 'In the positive phase Alaska is wetter.', 'B1-S037', 'wao'),
 ('AO', 'neg', 'Central and eastern North America', '北美洲中东部', (-105, -70, 25, 50), 'DJF', 'cold', 'strong', 'high',
  '北极涛动负位相时极地冷空气深入北美中部和美国东部，2010年2月美国大西洋中部出现历史性暴雪，佛罗里达南部创低温纪录。', 'In the negative phase frigid air pushes deep into mid North America and the eastern United States; February 2010 brought historic snowstorms to the Mid-Atlantic and record cold to South Florida.', 'B1-S037', 'wao'),
 ('AO', 'neg', 'Western and northern Europe', '西欧和北欧', (-10, 30, 42, 70), 'DJF', 'cold', 'strong', 'high',
  '北极涛动负位相时北极冷空气南下进入欧洲，2010年12月西欧出现暴雪和严寒。', 'In the negative phase Arctic air slides south into Europe; December 2010 brought snowstorms and frigid temperatures to western Europe.', 'B1-S037', 'wao'),
 # ---- PNA
 ('PNA', 'pos', 'Western Canada and far western United States', '加拿大西部和美国最西部', (-135, -110, 35, 60), 'DJF', 'heat', 'strong', 'high',
  '太平洋北美型正位相时加拿大西部和美国最西部气温偏高。', 'The positive phase brings above-average temperatures to western Canada and the extreme western United States.', 'B1-S026', 'pna'),
 ('PNA', 'pos', 'South-central and south-eastern United States', '美国中南部和东南部', (-100, -78, 28, 37), 'DJF', 'cold', 'strong', 'high',
  '太平洋北美型正位相时美国中南部和东南部气温偏低。', 'The positive phase brings below-average temperatures across the south-central and south-eastern United States.', 'B1-S026', 'pna'),
 ('PNA', 'pos', 'Gulf of Alaska to the Pacific Northwest', '阿拉斯加湾至美国太平洋西北地区', (-150, -120, 45, 60), 'DJF', 'wet', 'moderate', 'high',
  '太平洋北美型正位相时阿拉斯加湾至美国太平洋西北地区降水偏多。', 'The positive phase brings above-average precipitation from the Gulf of Alaska into the Pacific Northwest.', 'B1-S026', 'pna'),
 ('PNA', 'pos', 'Upper Midwest of the United States', '美国上中西部', (-98, -85, 41, 49), 'DJF', 'drought', 'moderate', 'high',
  '太平洋北美型正位相时美国上中西部降水偏少。', 'The positive phase brings below-average precipitation to the upper Midwestern United States.', 'B1-S026', 'pna'),
 # ---- EA
 ('EA', 'pos', 'Europe', '欧洲', (-10, 30, 36, 60), 'ANN', 'heat', 'moderate', 'high',
  '东大西洋型正位相时欧洲各月地面气温偏高。', 'The positive phase goes with above-average surface temperatures in Europe in all months.', 'B1-S026', 'ea'),
 ('EA', 'pos', 'Northern Europe and Scandinavia', '北欧和斯堪的纳维亚', (-10, 30, 50, 70), 'ANN', 'wet', 'moderate', 'high',
  '东大西洋型正位相时北欧和斯堪的纳维亚降水偏多。', 'The positive phase goes with above-average precipitation over northern Europe and Scandinavia.', 'B1-S026', 'ea'),
 ('EA', 'pos', 'Southern Europe', '南欧', (-10, 28, 36, 45), 'ANN', 'drought', 'moderate', 'high',
  '东大西洋型正位相时南欧降水偏少。', 'The positive phase goes with below-average precipitation across southern Europe.', 'B1-S026', 'ea'),
 ('EA', 'pos', 'Southern United States', '美国南部', (-105, -78, 28, 37), 'MAM', 'cold', 'weak', 'medium',
  '东大西洋型正位相时1至5月美国南部气温偏低。', 'The positive phase goes with below-average temperatures over the southern United States in January to May.', 'B1-S026', 'ea'),
 # ---- WP
 ('WP', 'pos', 'Eastern Siberia', '西伯利亚东部', (120, 170, 55, 70), 'ANN', 'cold', 'moderate', 'high',
  '西太平洋型正位相时西伯利亚东部全年各季气温偏低。', 'The positive phase goes with below-average temperatures over eastern Siberia in all seasons.', 'B1-S026', 'wp'),
 ('WP', 'pos', 'Lower latitudes of the western North Pacific', '西北太平洋低纬地区', (120, 150, 15, 35), 'DJF', 'heat', 'moderate', 'high',
  '西太平洋型正位相时冬春季西北太平洋低纬地区气温偏高。', 'The positive phase goes with above-average temperatures over the lower latitudes of the western North Pacific in winter and spring.', 'B1-S026', 'wp'),
 ('WP', 'pos', 'Central North Pacific', '北太平洋中部', (170, -150, 25, 40), 'DJF', 'drought', 'moderate', 'medium',
  '西太平洋型正位相时北太平洋中部降水偏少，冬春季最明显。', 'The positive phase goes with below-average precipitation across the central North Pacific, mostly in winter and spring.', 'B1-S026', 'wp'),
 # ---- EP/NP
 ('EPNP', 'pos', 'Eastern North America', '北美洲东部', (-95, -65, 35, 55), 'MAM', 'cold', 'moderate', 'high',
  '东太平洋北太平洋型正位相时北美东部地面气温偏低。该型出现在春夏秋三季。', 'The positive phase goes with below-average surface temperatures over eastern North America. The pattern exists in spring, summer and autumn.', 'B1-S026', 'ep'),
 ('EPNP', 'pos', 'South-western Canada', '加拿大西南部', (-130, -110, 49, 56), 'MAM', 'drought', 'moderate', 'high',
  '东太平洋北太平洋型正位相时加拿大西南部降水偏少。', 'The positive phase goes with below-average precipitation over south-western Canada.', 'B1-S026', 'ep'),
 ('EPNP', 'pos', 'Eastern North Pacific', '东北太平洋', (-150, -125, 30, 55), 'MAM', 'heat', 'moderate', 'high',
  '东太平洋北太平洋型正位相时东北太平洋地面气温偏高。', 'The positive phase goes with above-average surface temperatures over the eastern North Pacific.', 'B1-S026', 'ep'),
 # ---- EA/WR
 ('EAWR', 'pos', 'Western Russia', '俄罗斯西部', (30, 60, 50, 65), 'ANN', 'cold', 'moderate', 'high',
  '东大西洋西俄罗斯型正位相时俄罗斯西部大片地区气温偏低。', 'The positive phase goes with below-average temperatures over large parts of western Russia.', 'B1-S026', 'eawr'),
 ('EAWR', 'pos', 'Eastern China', '中国东部', (105, 122, 22, 40), 'ANN', 'wet', 'moderate', 'high',
  '东大西洋西俄罗斯型正位相时中国东部降水总体偏多。', 'The positive phase goes with generally above-average precipitation in eastern China.', 'B1-S026', 'eawr'),
 ('EAWR', 'pos', 'Central Europe', '中欧', (5, 25, 45, 54), 'ANN', 'drought', 'moderate', 'high',
  '东大西洋西俄罗斯型正位相时中欧降水偏少。', 'The positive phase goes with below-average precipitation across central Europe.', 'B1-S026', 'eawr'),
 ('EAWR', 'pos', 'Eastern Asia', '东亚', (100, 135, 30, 50), 'ANN', 'heat', 'moderate', 'high',
  '东大西洋西俄罗斯型正位相时东亚气温偏高。', 'The positive phase goes with above-average temperatures over eastern Asia.', 'B1-S026', 'eawr'),
 # ---- Scandinavia
 ('SCA', 'pos', 'Western Europe', '西欧', (-10, 15, 42, 58), 'ANN', 'cold', 'moderate', 'high',
  '斯堪的纳维亚型正位相时西欧和俄罗斯中部气温偏低。', 'The positive phase goes with below-average temperatures over western Europe and central Russia.', 'B1-S026', 'scand'),
 ('SCA', 'pos', 'Central and southern Europe', '中欧和南欧', (-5, 25, 36, 50), 'ANN', 'wet', 'moderate', 'high',
  '斯堪的纳维亚型正位相时中欧和南欧降水偏多。', 'The positive phase goes with above-average precipitation across central and southern Europe.', 'B1-S026', 'scand'),
 ('SCA', 'pos', 'Scandinavia', '斯堪的纳维亚', (5, 30, 55, 70), 'ANN', 'drought', 'moderate', 'high',
  '斯堪的纳维亚型正位相时斯堪的纳维亚降水偏少。', 'The positive phase goes with below-average precipitation across Scandinavia.', 'B1-S026', 'scand'),
 # ---- PDO
 ('PDO', 'pos', 'Pacific Northwest, British Columbia and Alaska', '美国太平洋西北地区、不列颠哥伦比亚和阿拉斯加', (-165, -115, 42, 65), 'DJF', 'heat', 'moderate', 'medium',
  '太平洋年代际涛动正位相时冬季阿留申低压加深南移，美国太平洋西北地区、不列颠哥伦比亚和阿拉斯加气温偏高。', 'In the positive phase the winter Aleutian low deepens and shifts south, and temperatures run above average from the Pacific Northwest through British Columbia to Alaska.', 'B1-S034', 'wpdo'),
 ('PDO', 'pos', 'Mexico to the south-eastern United States', '墨西哥至美国东南部', (-110, -80, 22, 35), 'DJF', 'cold', 'moderate', 'medium',
  '太平洋年代际涛动正位相时墨西哥至美国东南部气温偏低。', 'In the positive phase temperatures run below average from Mexico to the south-eastern United States.', 'B1-S034', 'wpdo'),
 ('PDO', 'pos', 'Mexico to the south-western United States', '墨西哥至美国西南部', (-118, -100, 22, 37), 'DJF', 'wet', 'moderate', 'medium',
  '太平洋年代际涛动正位相时墨西哥至美国西南部冬季降水偏多。', 'In the positive phase winter precipitation is above average from Mexico to the south-western United States.', 'B1-S034', 'wpdo'),
 ('PDO', 'neg', 'Mexico to the south-western United States', '墨西哥至美国西南部', (-118, -100, 22, 37), 'DJF', 'drought', 'moderate', 'medium',
  '太平洋年代际涛动负位相时墨西哥至美国西南部降水偏少。', 'In the negative phase precipitation is below average from Mexico to the south-western United States.', 'B1-S034', 'wpdo'),
 ('PDO', 'pos', 'India', '印度', INDIA, 'JJA', 'drought', 'weak', 'medium',
  '太平洋年代际涛动正位相时印度夏季风降雨低于平均。', 'In the positive phase the Indian summer monsoon is below average.', 'B1-S034', 'wpdo'),
 ('PDO', 'neg', 'India', '印度', INDIA, 'JJA', 'wet', 'weak', 'medium',
  '太平洋年代际涛动负位相时印度次大陆降雨增加、夏季气温降低，季风降雨高于平均。', 'In the negative phase rainfall increases and summer temperature falls over the Indian subcontinent, with above-average monsoon rain.', 'B1-S034', 'wpdo'),
 ('PDO', 'pos', 'Australia', '澳大利亚', (113, 154, -39, -11), 'ANN', 'drought', 'weak', 'low',
  '太平洋年代际涛动正位相时澳大利亚降水低于平均，负位相时高于平均。', 'In the positive phase precipitation is below average in Australia, and above average in the negative phase.', 'B1-S034', 'wpdo'),
 ('PDO', 'pos', 'Northern California Current', '加利福尼亚海流北段', (-128, -122, 40, 48), 'ANN', 'sst_warm', 'strong', 'high',
  '太平洋年代际涛动暖位相时盛行西南风把副热带海水输向岸边，加利福尼亚海流北段偏暖。该指数与阿拉斯加、华盛顿、俄勒冈和加利福尼亚的商业鲑鱼上岸量相关。', 'In the warm phase south-westerly winds carry subtropical water onshore and the northern California Current is warmer; the index correlates with commercial salmon landings from Alaska to California.', 'B1-S039', 'nwfsc'),
 ('PDO', 'neg', 'Northern California Current', '加利福尼亚海流北段', (-128, -122, 40, 48), 'ANN', 'upwelling_strong', 'strong', 'high',
  '太平洋年代际涛动冷位相时盛行北风引发上升流，加利福尼亚海流北段偏冷。', 'In the cold phase northerly winds drive upwelling and the northern California Current is cooler.', 'B1-S039', 'nwfsc'),
 ('PDO', 'pos', 'Gulf of Alaska and Bering Sea salmon grounds', '阿拉斯加湾和白令海鲑鱼渔场', (-170, -130, 52, 62), 'ANN', 'other', 'strong', 'high',
  '过去70年阿拉斯加鲑鱼渔获量与美国西海岸呈反向变化。1977年至1990年代初的暖位相有利于阿拉斯加种群。效应类型为鲑鱼产量偏高。', 'Over 70 years Alaskan salmon catches moved inversely to West Coast catches; the warm regime from 1977 to the early 1990s favoured Alaska stocks. Effect type: higher salmon production.', 'B1-S043', 'hare'),
 ('PDO', 'pos', 'United States West Coast salmon grounds', '美国西海岸鲑鱼渔场', (-128, -120, 38, 49), 'ANN', 'other', 'strong', 'high',
  '1977年至1990年代初的暖位相不利于美国西海岸鲑鱼种群，物理和生物变化以20至30年的位相交替出现。效应类型为鲑鱼产量偏低。', 'The warm regime from 1977 to the early 1990s disfavoured West Coast salmon stocks; physical and biological conditions alternate in regimes of 20 to 30 years. Effect type: lower salmon production.', 'B1-S043', 'hare'),
 ('PDO', 'pos', 'North Pacific salmon region', '北太平洋鲑鱼产区', (160, -120, 40, 62), 'ANN', 'other', 'moderate', 'high',
  '太平洋年代际涛动的极性在1925年、1947年和1977年前后发生反转，后两次反转与北太平洋鲑鱼产量格局的剧烈转变相对应。效应类型为渔业格局转换。', 'The polarity of the oscillation reversed around 1925, 1947 and 1977, and the last two reversals match dramatic shifts in North Pacific salmon production regimes. Effect type: fishery regime shift.', 'B1-S044', 'mantua'),
 ('PDO', 'pos', 'California Current sardine and anchovy grounds', '加利福尼亚海流沙丁鱼和鳀鱼渔场', (-127, -115, 25, 45), 'ANN', 'other', 'moderate', 'medium',
  '太平洋约50年周期的变化中，1970年代中期由偏冷的鳀鱼期转为偏暖的沙丁鱼期。来源摘要未点名该指数；维基百科该指数条目把1997至98年后的转变称为回到偏冷的鳀鱼位相，据此把暖期归入正位相。效应类型为沙丁鱼占优。', 'Within a roughly 50-year Pacific cycle the mid-1970s saw a change from a cool anchovy regime to a warm sardine regime. The abstract does not name this index; the Wikipedia article on it calls the post-1997-98 state a cool anchovy phase, so the warm regime is filed under the positive phase. Effect type: sardine dominance.', 'B1-S045', 'chavez'),
 ('PDO', 'neg', 'Humboldt Current anchovy and sardine grounds', '洪堡海流鳀鱼和沙丁鱼渔场', (-82, -70, -40, -5), 'ANN', 'other', 'moderate', 'medium',
  '1990年代中后期太平洋由偏暖的沙丁鱼期回到偏冷的鳀鱼期。来源摘要未点名该指数；维基百科该指数条目把这一状态称为偏冷的鳀鱼位相，据此归入负位相。效应类型为鳀鱼占优。', 'In the middle to late 1990s the Pacific shifted back from the warm sardine regime to a cool anchovy regime. The abstract does not name this index; the Wikipedia article on it calls this state a cool anchovy phase, so it is filed under the negative phase. Effect type: anchovy dominance.', 'B1-S045', 'chavez'),
 # ---- AMO
 ('AMO', 'pos', 'United States Midwest', '美国中西部', (-100, -85, 37, 47), 'ANN', 'drought', 'moderate', 'medium',
  '大西洋多年代际涛动暖位相时美国中西部的大旱更频繁或更严重，1930年代沙尘暴和1950年代大旱都发生在暖位相。', 'In the warm phase major droughts in the United States Midwest tend to be more frequent or severe; the 1930s Dust Bowl and the 1950s drought both fell in a warm phase.', 'B1-S038', 'aoml'),
 ('AMO', 'pos', 'United States Southwest', '美国西南部', (-115, -103, 31, 38), 'ANN', 'drought', 'moderate', 'medium',
  '大西洋多年代际涛动暖位相时美国西南部的大旱更频繁或更严重。', 'In the warm phase major droughts in the United States Southwest tend to be more frequent or severe.', 'B1-S038', 'aoml'),
 ('AMO', 'pos', 'Central and south Florida', '佛罗里达中部和南部', (-83, -80, 25, 29), 'ANN', 'wet', 'moderate', 'medium',
  '大西洋多年代际涛动暖位相时佛罗里达中部和南部降雨更充沛。奥基乔比湖入流量在两个极端位相之间相差40%。', 'In the warm phase rainfall is more plentiful in central and south Florida; inflow to Lake Okeechobee changes by 40 percent between the extremes.', 'B1-S038', 'aoml'),
 ('AMO', 'neg', 'Central and south Florida', '佛罗里达中部和南部', (-83, -80, 25, 29), 'ANN', 'fire_more', 'moderate', 'medium',
  '大西洋多年代际涛动冷位相时佛罗里达中部和南部的干旱和野火更频繁。', 'In the cool phase droughts and wildfires become more frequent in central and south Florida.', 'B1-S038', 'aoml'),
 ('AMO', 'pos', 'Pacific Northwest of the United States', '美国太平洋西北地区', (-125, -116, 42, 49), 'ANN', 'wet', 'weak', 'low',
  '大西洋多年代际涛动暖位相时美国太平洋西北地区降雨偏多。', 'In the warm phase the Pacific Northwest tends to get more rainfall.', 'B1-S038', 'aoml'),
 ('AMO', 'pos', 'Tropical North Atlantic hurricane region', '热带北大西洋飓风区', ATL_MDR, 'SON', 'cyclone_more', 'strong', 'high',
  '大西洋多年代际涛动暖位相时发展成强飓风的热带风暴数量至少是冷位相的两倍。季节按飓风季标注。', 'In the warm phase at least twice as many tropical storms mature into severe hurricanes as in the cool phase. Season set to the hurricane season.', 'B1-S038', 'aoml'),
 ('AMO', 'pos', 'Sahel', '萨赫勒', (-17, 35, 10, 18), 'JJA', 'wet', 'strong', 'medium',
  '气候模式表明大西洋多年代际涛动暖位相增强萨赫勒夏季降雨，古气候研究证实近三千年暖位相多雨、冷位相少雨。', 'Climate models suggest the warm phase strengthens Sahel summer rainfall, and palaeoclimate studies confirm more rain in warm phases and less in cold phases over 3,000 years.', 'B1-S036', 'wamo'),
 ('AMO', 'neg', 'Sahel', '萨赫勒', (-17, 35, 10, 18), 'JJA', 'drought', 'strong', 'medium',
  '大西洋多年代际涛动冷位相时萨赫勒降雨减少。', 'In the cold phase Sahel rainfall decreases.', 'B1-S036', 'wamo'),
 ('AMO', 'pos', 'India', '印度', INDIA, 'JJA', 'wet', 'weak', 'low',
  '气候模式表明大西洋多年代际涛动暖位相增强印度夏季降雨。', 'Climate models suggest the warm phase strengthens summer rainfall over India.', 'B1-S036', 'wamo'),
 # ---- NPGO
 ('NPGO', '', 'California Current (CalCOFI region)', '加利福尼亚海流（CalCOFI观测区）', (-126, -116, 29, 38), 'ANN', 'other', 'moderate', 'medium',
  '北太平洋环流振荡与加利福尼亚海流长期观测中的盐度、营养盐和叶绿素波动显著相关，由风生上升流和水平输送的变化驱动。所读页面未写明正负位相对应的方向，位相列留空。效应类型为营养盐和叶绿素协变。', 'The index is significantly correlated with salinity, nutrient and chlorophyll fluctuations in long California Current records, driven by changes in wind-driven upwelling and horizontal advection. The page read does not state the sign per phase, so the phase column is left empty. Effect type: nutrient and chlorophyll co-variation.', 'B1-S014', 'npgo'),
 ('NPGO', '', 'Gulf of Alaska (Line P)', '阿拉斯加湾（P线观测区）', (-145, -125, 48, 52), 'ANN', 'other', 'moderate', 'medium',
  '北太平洋环流振荡与阿拉斯加湾P线长期观测中的盐度、营养盐和叶绿素波动显著相关。所读页面未写明正负位相对应的方向，位相列留空。效应类型为营养盐和叶绿素协变。', 'The index is significantly correlated with salinity, nutrient and chlorophyll fluctuations along Line P in the Gulf of Alaska. The page read does not state the sign per phase, so the phase column is left empty. Effect type: nutrient and chlorophyll co-variation.', 'B1-S014', 'npgo'),
]

rows = []
n = 0
for phase, season, ren, rzh, box, effs, strength in MAP_ROWS:
    fn, pen, pzh, sen, szh = MAPS[(phase, season)]
    b = px(*box)
    for e in effs:
        n += 1
        rows.append(['B1-TC%03d' % n, 'ONI', phase, ren, rzh, b[0], b[1], b[2], b[3], season, e, strength, 'medium',
                     'NOAA Climate.gov的%s典型影响图显示，%s%s%s。范围框由地图像素估算。' % (pzh, szh, rzh, EFF_ZH[e]),
                     'The NOAA Climate.gov map of typical %s patterns marks %s as %s in %s. Box estimated from map pixels.' % (pen, ren, EFF_EN[e], sen),
                     'B1-S023', CG + fn, 'yes'])
for idx, phase, ren, rzh, box, season, eff, strength, conf, zh, en, sid, uk in T:
    n += 1
    rows.append(['B1-TC%03d' % n, idx, phase, ren, rzh, box[0], box[1], box[2], box[3], season, eff, strength, conf, zh, en, sid, U[uk],
                 'no' if phase == '' else 'yes'])

EFFECTS = {'heat', 'cold', 'drought', 'wet', 'sst_warm', 'sst_cold', 'cyclone_more', 'cyclone_fewer', 'fire_more', 'upwelling_weak', 'upwelling_strong', 'other'}
for r in rows:
    assert r[10] in EFFECTS and r[2] in ('pos', 'neg', ''), r
    assert r[9] in ('ANN', 'DJF', 'MAM', 'JJA', 'SON'), r
    assert -180 <= r[5] <= 180 and -180 <= r[6] <= 180 and -90 <= r[7] < r[8] <= 90, r
    assert '——' not in r[13] and r[11] in ('strong', 'moderate', 'weak') and r[12] in ('high', 'medium', 'low'), r
with open(os.path.join(OUT, 'teleconnections.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['tc_id', 'index_id', 'phase', 'region_name_en', 'region_name_zh', 'lon_min', 'lon_max', 'lat_min', 'lat_max', 'season',
                'effect', 'strength', 'confidence', 'summary_zh', 'summary_en', 'source_id', 'url', 'verified'])
    w.writerows(rows)

# ------------------------------------------------------------------ sources
NOAA_PD = ('US government work, public domain unless noted', 'https://www.weather.gov/disclaimer', 'open')
PSL_PD = ('US government work, public domain unless noted', 'https://psl.noaa.gov/disclaimer/', 'open')
WIKI = ('CC BY-SA 4.0', 'https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use', 'open')
PUB = ('publisher copyright; cited as a reference only, no text reused', '', 'restricted')
S = [
 # id, title, organisation, url, (licence, licence_url, tier), access, spatial, temporal, format, size_mb, used_for, notes
 ('B1-S001', 'Oceanic Niño Index (oni.ascii.txt)', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt', NOAA_PD, 'direct', 'index (Niño 3.4 box)', '1950-01 to 2026-10', 'ascii', 0.02, 'modes_monthly; mode_year; enso_years', 'CPC index page describes it as seasonal ERSSTv6 with centred base periods.'),
 ('B1-S002', 'Niño 1+2, 3, 4 and 3.4 monthly anomalies (ERSST V6)', 'NOAA Physical Sciences Laboratory', 'https://psl.noaa.gov/data/climateindices/list/', PSL_PD, 'direct', 'index (Niño boxes)', '1948-01 to 2026-11', 'ascii', 0.03, 'modes_monthly; mode_year', 'Four files nina1/nina3/nina4/nina34.anom.data; anomalies from 1981-2010 per file footer. The CPC ERSSTv5 file ersst5.nino.mth.91-20.ascii is kept in raw but ends 2026-06.'),
 ('B1-S003', 'Southern Oscillation Index, standardised (Tahiti minus Darwin)', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/data/indices/soi', NOAA_PD, 'direct', 'index (two stations)', '1951-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'Standardised data section of the file used.'),
 ('B1-S004', 'Multivariate ENSO Index version 2 (MEI.v2)', 'NOAA Physical Sciences Laboratory', 'https://psl.noaa.gov/enso/mei/data/meiv2.data', PSL_PD, 'direct', 'index (tropical Pacific)', '1979-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'Bi-monthly values stored at the second month of each pair. Description page https://psl.noaa.gov/enso/mei/.'),
 ('B1-S005', 'Dipole Mode Index from HadISST1.1 (dmi.had.long.data)', 'NOAA Physical Sciences Laboratory (GCOS WGSP)', 'https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data', PSL_PD, 'direct', 'index (two Indian Ocean boxes)', '1870-01 to 2026-05', 'ascii', 0.02, 'modes_monthly; mode_year', 'Marked preliminary in the file. Built from HadISST1.1, whose own terms were not checked. Rows from 1950 kept.'),
 ('B1-S006', 'NAO and PNA monthly index tables', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table', NOAA_PD, 'direct', 'index (Northern Hemisphere)', '1950-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'PNA file: norm.pna.monthly.b5001.current.ascii.table in the same folder.'),
 ('B1-S007', 'AO and AAO monthly index tables', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_ao_index/monthly.ao.index.b50.current.ascii.table', NOAA_PD, 'direct', 'index (hemispheric)', 'AO 1950-01 to 2026-11; AAO 1979-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'AAO file: daily_ao_index/aao/monthly.aao.index.b79.current.ascii.table.'),
 ('B1-S008', 'Pacific Decadal Oscillation index (ERSST v5)', 'NOAA National Centers for Environmental Information', 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat', PSL_PD, 'direct', 'index (North Pacific)', '1854-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'Description page https://www.ncei.noaa.gov/access/monitoring/pdo/. Rows from 1950 kept.'),
 ('B1-S009', 'AMO unsmoothed, detrended, long (Kaplan SST V2)', 'NOAA Physical Sciences Laboratory', 'https://psl.noaa.gov/data/correlation/amon.us.long.data', PSL_PD, 'direct', 'index (North Atlantic 0-70N)', '1856-01 to 2023-01', 'ascii', 0.02, 'modes_monthly; mode_year', 'Product ended January 2023. Description page https://psl.noaa.gov/data/timeseries/AMO/.'),
 ('B1-S010', 'ERSST AMO index file (North Atlantic 0-60N SSTA)', 'NOAA National Centers for Environmental Information', 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.amo.dat', PSL_PD, 'direct', 'index (North Atlantic 0-60N)', '1854-01 to 2026-11', 'ascii', 0.05, 'modes_monthly; mode_year', 'Values rise with the long-term trend, so the series is not detrended; no documentation page was opened for it.'),
 ('B1-S011', 'Tropical North Atlantic and Tropical South Atlantic indices', 'NOAA Physical Sciences Laboratory', 'https://psl.noaa.gov/data/correlation/tna.data', PSL_PD, 'direct', 'index (tropical Atlantic boxes)', '1948-01 to 2026-10', 'ascii', 0.02, 'modes_monthly; mode_year', 'TSA file: https://psl.noaa.gov/data/correlation/tsa.data. TNA footer names HadISST1.1 with 1991-2020 climatology.'),
 ('B1-S012', 'QBO 30 mb zonal wind at the equator (qbo.data)', 'NOAA Physical Sciences Laboratory', 'https://psl.noaa.gov/data/correlation/qbo.data', PSL_PD, 'direct', 'index (equatorial stratosphere)', '1948-01 to 2026-02', 'ascii', 0.01, 'modes_monthly; mode_year', ''),
 ('B1-S013', 'QBO U30 and U50 zonal wind indices', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index', NOAA_PD, 'direct', 'index (equatorial stratosphere)', '1979-01 to 2026-11', 'ascii', 0.03, 'modes_monthly; mode_year', 'Original data section of the 30 hPa file used; the 50 hPa file is in raw only.'),
 ('B1-S014', 'North Pacific Gyre Oscillation index and description page', 'E. Di Lorenzo (o3d.org)', 'http://www.o3d.org/npgo/', ('free to use with citation of Di Lorenzo et al. 2008 (statement on the page)', 'http://www.o3d.org/npgo/', 'attribution'), 'direct', 'index (north-east Pacific)', '1950-01 to 2026-09', 'ascii', 0.05, 'modes_monthly; mode_year; teleconnections', 'Data file http://www.o3d.org/npgo/data/NPGO.txt.'),
 ('B1-S015', 'Observation-based Southern Annular Mode index (Marshall)', 'British Antarctic Survey', 'http://www.nerc-bas.ac.uk/public/icd/gjma/newsam.1957.2007.txt', ('no licence statement found on the page; cite Marshall 2003', 'http://www.nerc-bas.ac.uk/icd/gjma/sam.html', 'unknown'), 'direct', 'index (12 stations, 40S and 65S)', '1957-01 to 2026-11', 'ascii', 0.01, 'modes_monthly; mode_year', 'Licence needs confirmation before public display; the CPC AAO index (B1-S007) is the open alternative.'),
 ('B1-S016', 'Standardised Northern Hemisphere teleconnection indices (tele_index.nh)', 'NOAA Climate Prediction Center', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', NOAA_PD, 'direct', 'index (Northern Hemisphere)', '1950-01 to 2026-11', 'ascii', 0.07, 'modes_monthly; mode_year', 'EA, WP, EP/NP, EA/WR and SCA columns used; -99.9 marks months when a pattern is not a leading mode.'),
 ('B1-S017', 'Atlantic Meridional Mode sea surface temperature index', 'NOAA Physical Sciences Laboratory (original: University of Wisconsin)', 'https://psl.noaa.gov/data/timeseries/monthly/AMM/ammsst.data', PSL_PD, 'direct', 'index (tropical Atlantic)', '1948-01 to 2024-08', 'ascii', 0.01, 'modes_monthly; mode_year', 'Ends August 2024.'),
 ('B1-S018', 'North Pacific index (Trenberth and Hurrell), monthly', 'NOAA Physical Sciences Laboratory (original: NCAR)', 'https://psl.noaa.gov/data/correlation/np.data', PSL_PD, 'direct', 'index (North Pacific)', '1948-01 to 2024-10', 'ascii', 0.01, 'modes_monthly; mode_year', 'Ends October 2024.'),
 ('B1-S019', 'Mauna Loa CO2 annual mean', 'NOAA Global Monitoring Laboratory', 'https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.txt', ('freely available; citation requested (file header)', 'https://gml.noaa.gov/about/disclaimer.html', 'open'), 'direct', 'single station', '1959 to 2025', 'ascii', 0.004, 'atmosphere_annual', 'Data before May 1974 are from Scripps per the file header.'),
 ('B1-S020', 'Globally averaged marine surface CH4 annual mean', 'NOAA Global Monitoring Laboratory', 'https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_annmean_gl.txt', ('freely available; citation requested (file header)', 'https://gml.noaa.gov/about/disclaimer.html', 'open'), 'direct', 'global mean', '1984 to 2025', 'ascii', 0.003, 'atmosphere_annual', ''),
 ('B1-S021', 'GISS Surface Temperature Analysis v4, global land-ocean annual means', 'NASA Goddard Institute for Space Studies', 'https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv', ('citation requested on the dataset page; no licence statement read', 'https://data.giss.nasa.gov/gistemp/', 'attribution'), 'direct', 'global mean', '1880 to 2025', 'csv', 0.013, 'atmosphere_annual', 'J-D column used. The base period of the anomaly was not confirmed. Host resets connections intermittently; retry works.'),
 ('B1-S022', 'Yearly mean total sunspot number V2.0', 'SILSO, Royal Observatory of Belgium', 'https://www.sidc.be/SILSO/DATA/SN_y_tot_V2.0.csv', ('CC BY-NC 4.0', 'https://www.sidc.be/SILSO/infosnytot', 'nc'), 'direct', 'global', '1700 to 2025', 'csv', 0.009, 'atmosphere_annual', 'Non-commercial licence. Rows from 1850 kept.'),
 ('B1-S023', 'Global impacts of El Niño and La Niña (four seasonal maps)', 'NOAA Climate.gov', 'https://www.climate.gov/news-features/featured-images/global-impacts-el-ni%C3%B1o-and-la-ni%C3%B1a', ('free for re-use with credit to NOAA Climate.gov (statement on the page)', 'https://www.climate.gov/news-features/featured-images/global-impacts-el-ni%C3%B1o-and-la-ni%C3%B1a', 'open'), 'direct', 'global map', 'published 2016-02-09', 'jpg', 1.9, 'teleconnections', 'Archived site (frozen June 2025). Images saved in raw/B1/img.'),
 ('B1-S024', 'Warm episodes (El Niño) impact description', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/impacts/warm_impacts.shtml', NOAA_PD, 'direct', 'global', '', 'html', 0.01, 'teleconnections', ''),
 ('B1-S025', 'ENSO frequently asked questions', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ensofaq.shtml', NOAA_PD, 'direct', 'global', '', 'html', 0.05, 'teleconnections', ''),
 ('B1-S026', 'Northern Hemisphere teleconnection pattern descriptions (NAO, PNA, EA, WP, EP-NP, EA/WR, Scandinavia)', 'NOAA Climate Prediction Center', 'https://www.cpc.ncep.noaa.gov/data/teledoc/telecontents.shtml', NOAA_PD, 'direct', 'Northern Hemisphere', '', 'html', 0.08, 'teleconnections; modes_meta', 'Each row carries the URL of its own pattern page.'),
 ('B1-S027', 'El Niño and La Niña: frequently asked questions', 'NOAA Climate.gov', 'https://www.climate.gov/news-features/understanding-climate/el-ni%C3%B1o-and-la-ni%C3%B1a-frequently-asked-questions', NOAA_PD, 'direct', 'global', '', 'html', 0.1, 'background reading only', 'Read through WebFetch; no rows cite it directly.'),
 ('B1-S028', 'Indian Ocean Dipole climate driver page', 'Australian Bureau of Meteorology', 'http://www.bom.gov.au/climate/iod/', ('Commonwealth of Australia copyright; parts under CC BY as described on the copyright page', 'http://www.bom.gov.au/other/copyright.shtml', 'attribution'), 'direct', 'Indian Ocean and Australia', '', 'html', 0.1, 'teleconnections; modes_meta', 'Read through WebFetch.'),
 ('B1-S029', 'Southern Annular Mode climate driver page', 'Australian Bureau of Meteorology', 'http://www.bom.gov.au/climate/sam/', ('Commonwealth of Australia copyright; parts under CC BY as described on the copyright page', 'http://www.bom.gov.au/other/copyright.shtml', 'attribution'), 'direct', 'Australia', '', 'html', 0.1, 'teleconnections', 'Read through WebFetch.'),
 ('B1-S030', 'El Niño-Southern Oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/El_Ni%C3%B1o%E2%80%93Southern_Oscillation', WIKI, 'direct', 'global', '', 'wikitext', 0.2, 'teleconnections', 'Secondary source; wikitext saved in raw/B1/pages/wiki_enso.txt.'),
 ('B1-S032', 'Indian Ocean Dipole (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/Indian_Ocean_Dipole', WIKI, 'direct', 'Indian Ocean rim', '', 'html', 0.1, 'teleconnections', 'Secondary source, read through WebFetch.'),
 ('B1-S033', 'Antarctic oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/Antarctic_oscillation', WIKI, 'direct', 'Southern Hemisphere', '', 'html', 0.1, 'teleconnections', 'Secondary source, read through WebFetch.'),
 ('B1-S034', 'Pacific decadal oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/Pacific_decadal_oscillation', WIKI, 'direct', 'Pacific rim', '', 'html', 0.1, 'teleconnections', 'Secondary source, read through WebFetch.'),
 ('B1-S035', 'North Atlantic oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/North_Atlantic_oscillation', WIKI, 'direct', 'North Atlantic rim', '', 'html', 0.1, 'teleconnections', 'Secondary source, read through WebFetch.'),
 ('B1-S036', 'Atlantic multidecadal oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/Atlantic_multidecadal_oscillation', WIKI, 'direct', 'Atlantic rim', '', 'wikitext', 0.03, 'teleconnections', 'Secondary source; wikitext saved in raw/B1/pages/wiki_amo.txt.'),
 ('B1-S037', 'Arctic oscillation (Wikipedia article)', 'Wikipedia contributors', 'https://en.wikipedia.org/wiki/Arctic_oscillation', WIKI, 'direct', 'Northern Hemisphere', '', 'html', 0.1, 'teleconnections', 'Secondary source, read through WebFetch.'),
 ('B1-S038', 'Atlantic Multidecadal Oscillation frequently asked questions', 'NOAA Atlantic Oceanographic and Meteorological Laboratory', 'https://www.aoml.noaa.gov/phod/amo_faq.php', PSL_PD, 'direct', 'North Atlantic and United States', '', 'html', 0.05, 'teleconnections', 'Read through WebFetch. Licence row uses the general NOAA terms; AOML has no separate statement that was opened.'),
 ('B1-S039', 'Climate and atmospheric indicators (Pacific Decadal Oscillation section)', 'NOAA Fisheries, Northwest Fisheries Science Center', 'https://www.fisheries.noaa.gov/west-coast/science-data/climate-and-atmospheric-indicators', PSL_PD, 'direct', 'north-east Pacific', '1950 to present', 'html', 0.14, 'teleconnections', 'Licence row uses the general NOAA terms.'),
 ('B1-S041', 'Oceanographic variability (tuna and ENSO)', 'Pacific Community (SPC) Oceanic Fisheries Programme', 'https://oceanfish.spc.int/en/environmental-research/oceanographic-variability', ('not checked; site terms page not reachable', '', 'unknown'), 'direct', 'western and central Pacific', '', 'html', 0.05, 'teleconnections', 'Read through WebFetch.'),
 ('B1-S042', 'The State of World Fisheries and Aquaculture 2024: El Niño impacts on marine fisheries and aquaculture', 'FAO', 'https://openknowledge.fao.org/server/api/core/bitstreams/1273bc36-339b-43d2-8163-af4d805f2ad2/content/sofia/2024/impacts-marine-fisheries-aquaculture.html', ('FAO terms: reuse with citation; commercial use rights need a request to FAO', 'https://www.fao.org/contact-us/terms/en/', 'nc'), 'direct', 'global', '2023 to 2024 event', 'html', 0.1, 'teleconnections', 'Read through WebFetch.'),
 ('B1-S043', 'Hare, Mantua and Francis 1999. Inverse production regimes: Alaskan and West Coast Pacific salmon. Fisheries', 'University of Washington Climate Impacts Group (record page)', 'https://cig.uw.edu/publications/inverse-production-regimes-alaskan-and-west-coast-pacific-salmon/', PUB, 'direct', 'north-east Pacific', '', 'html', 0.05, 'teleconnections', 'Citation as shown on the record page; no DOI shown.'),
 ('B1-S044', 'Mantua, Hare, Zhang, Wallace and Francis 1997. A Pacific interdecadal climate oscillation with impacts on salmon production. Bulletin of the American Meteorological Society', 'American Meteorological Society (record from OpenAlex)', 'https://doi.org/10.1175/1520-0477(1997)078<1069:apicow>2.0.co;2', PUB, 'api', 'North Pacific', '', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
 ('B1-S045', 'Chavez, Ryan, Lluch-Cota and Ñiquen 2003. From anchovies to sardines and back: multidecadal change in the Pacific Ocean. Science', 'AAAS (record from OpenAlex)', 'https://doi.org/10.1126/science.1075880', PUB, 'api', 'Pacific', '', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
 ('B1-S046', 'Cai, Cowan and Raupach 2009. Positive Indian Ocean Dipole events precondition southeast Australia bushfires. Geophysical Research Letters', 'AGU (record from OpenAlex)', 'https://doi.org/10.1029/2009gl039902', PUB, 'api', 'south-east Australia', '1950 to 2009', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
 ('B1-S047', 'Huijnen et al. 2016. Fire carbon emissions over maritime southeast Asia in 2015 largest since 1997. Scientific Reports', 'PubMed Central', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC4886261', ('open access article on PMC; article licence not confirmed', 'https://pmc.ncbi.nlm.nih.gov/about/copyright/', 'attribution'), 'direct', 'maritime Southeast Asia', '2015', 'html', 0.2, 'teleconnections', 'DOI 10.1038/srep26886 as shown on the page. Read through WebFetch.'),
 ('B1-S048', 'PNAS article on the South American Drought Atlas (PMC7382209)', 'PubMed Central', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC7382209', ('article on PMC; licence not confirmed', 'https://pmc.ncbi.nlm.nih.gov/about/copyright/', 'unknown'), 'direct', 'South America', '1400 to 2019', 'html', 0.2, 'teleconnections', 'Full citation was not captured by the page reader.'),
 ('B1-S049', 'Gillett, Kell and Jones 2006. Regional climate impacts of the Southern Annular Mode. Geophysical Research Letters', 'AGU (record from OpenAlex)', 'https://doi.org/10.1029/2006gl027721', PUB, 'api', 'Southern Hemisphere land', '', 'abstract', 0.01, 'teleconnections', 'Only the visible part of the abstract was used.'),
 ('B1-S050', 'Selvaraju 2003. Impact of El Niño-southern oscillation on Indian foodgrain production. International Journal of Climatology', 'Wiley (record from OpenAlex)', 'https://doi.org/10.1002/joc.869', PUB, 'api', 'India', '1950 to 1999', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
 ('B1-S051', 'Podestá, Messina, Grondona and Magrin 1999. Associations between grain crop yields in central-eastern Argentina and El Niño-Southern Oscillation. Journal of Applied Meteorology', 'American Meteorological Society (record from OpenAlex)', 'https://doi.org/10.1175/1520-0450(1999)038<1488:abgcyi>2.0.co;2', PUB, 'api', 'Argentine Pampas', '', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
 ('B1-S052', 'Identification of empirical relationships between indices of ENSO and NAO and agricultural yields in Spain (2002, Inter-Research)', 'Universidad Complutense de Madrid repository (record page)', 'https://docta.ucm.es/handle/20.500.14352/59841', PUB, 'direct', 'Spain', '', 'html', 0.05, 'teleconnections', 'Authors, journal name and DOI were not shown by the page reader; direction of the relationships not stated in the record.'),
 ('B1-S053', 'Wang and Cai 2020. Two-year consecutive concurrences of positive Indian Ocean Dipole and central Pacific El Niño preconditioned the 2019/2020 Australian black summer bushfires. Geoscience Letters', 'SpringerOpen (record from OpenAlex)', 'https://doi.org/10.1186/s40562-020-00168-2', ('open access per the OpenAlex record; licence not confirmed', '', 'unknown'), 'api', 'Australia', '2018 to 2020', 'abstract', 0.01, 'teleconnections', 'Abstract read through the OpenAlex tool.'),
]
used = {r[15] for r in rows}
ids = {s[0] for s in S}
assert used <= ids, used - ids
with open(os.path.join(OUT, 'sources.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['source_id', 'title', 'organisation', 'url', 'licence', 'licence_url', 'licence_tier', 'access', 'spatial_resolution',
                'temporal_coverage', 'format', 'size_mb', 'retrieved_on', 'used_for', 'notes'])
    for s in S:
        w.writerow([s[0], s[1], s[2], s[3], s[4][0], s[4][1], s[4][2], s[5], s[6], s[7], s[8], s[9], TODAY, s[10], s[11]])

from collections import Counter
print('teleconnection rows', len(rows))
print('by index', Counter(r[1] for r in rows))
print('by effect', Counter(r[10] for r in rows))
print('by source', Counter(r[15] for r in rows))
print('sources', len(S), Counter(s[4][2] for s in S))
print('zh summary max length', max(len(r[13]) for r in rows))

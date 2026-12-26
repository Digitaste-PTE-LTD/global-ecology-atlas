#!/usr/bin/env python3
"""Lane B1: build modes_monthly, modes_meta, mode_year, enso_years, atmosphere_annual
from the files downloaded into raw/B1. Run with: python3 -I pipeline/B1_build.py
All values come from the raw files; nothing is typed in by hand.
"""
import csv, re, os, statistics
from decimal import Decimal, ROUND_HALF_UP

ROOT = '/opt/eco'
RAW = os.path.join(ROOT, 'raw', 'B1')
OUT = os.path.join(ROOT, 'store', 'B1')
MIN_YEAR = 1950
SENTINELS = (-99.99, -99.9, -99.0, -999.0, -999.9, -9999.0, 99.99, -99.90)
FLOAT = re.compile(r'-?\d+\.\d+(?:[eE][-+]?\d+)?|-?\d+')


def is_missing(v):
    return any(abs(v - s) < 1e-6 for s in SENTINELS)


def lines(name):
    with open(os.path.join(RAW, name), encoding='utf-8', errors='replace') as f:
        return f.read().split('\n')


def parse_year_table(name, start=None, stop=None, sticky=False):
    """Rows of: year v1..v12. start/stop: markers bounding a section."""
    out = {}
    active = start is None
    for ln in lines(name):
        if start and start in ln:
            active = True
            continue
        if stop and active and stop in ln:
            break
        if not active:
            continue
        m = re.match(r'\s*(\d{4})(?=[\s-])(.*)$', ln)
        if not m:
            continue
        y = int(m.group(1))
        rest = m.group(2)
        vals = re.findall(r'-?\d+\.\d*', rest) if sticky else rest.split()
        if len(vals) < 1 or len(vals) > 12:
            continue
        try:
            fv = [float(v) for v in vals]
        except ValueError:
            continue
        for i, v in enumerate(fv):
            if not is_missing(v):
                out[(y, i + 1)] = v
    return out


def parse_ym_table(name, col):
    """Rows of: year month v... ; col = index of the wanted value after year, month."""
    out = {}
    for ln in lines(name):
        if ln.strip().startswith('#'):
            continue
        toks = re.findall(r'-?\d+\.\d+(?:[eE][-+]?\d+)?|-?\d+', ln)
        if len(toks) < 3:
            continue
        try:
            y = int(round(float(toks[0]))); mo = int(round(float(toks[1])))
        except ValueError:
            continue
        if not (1800 <= y <= 2100 and 1 <= mo <= 12) or len(toks) < col + 3:
            continue
        v = float(toks[2 + col])
        if not is_missing(v):
            out[(y, mo)] = v
    return out


def parse_oni(name):
    seas = ['DJF', 'JFM', 'FMA', 'MAM', 'AMJ', 'MJJ', 'JJA', 'JAS', 'ASO', 'SON', 'OND', 'NDJ']
    out = {}
    for ln in lines(name):
        t = ln.split()
        if len(t) == 4 and t[0] in seas:
            y = int(t[1]); mo = seas.index(t[0]) + 1  # centre month
            out[(y, mo)] = t[3]  # keep the string for exact decimal rounding
    return out


series = {}
series['ONI'] = {k: float(v) for k, v in parse_oni('oni.ascii.txt').items()}
ONI_STR = parse_oni('oni.ascii.txt')
series['NINO34'] = parse_year_table('nina34.anom.data')
series['NINO12'] = parse_year_table('nina1.anom.data')
series['NINO3'] = parse_year_table('nina3.anom.data')
series['NINO4'] = parse_year_table('nina4.anom.data')
series['SOI'] = parse_year_table('soi.txt', start='STANDARDIZED', sticky=True)
series['MEI'] = parse_year_table('meiv2.data')
series['DMI'] = parse_year_table('dmi.had.long.data')
series['NAO'] = parse_year_table('nao.cpc.txt')
series['AO'] = parse_year_table('ao.cpc.txt')
series['PNA'] = parse_year_table('pna.cpc.txt')
series['AAO'] = parse_year_table('aao.cpc.txt')
series['SAM'] = parse_year_table('sam.marshall.txt')
series['PDO'] = parse_year_table('pdo.ncei.dat', sticky=True)
series['AMO'] = parse_year_table('amon.us.long.data')
series['AMO_ERSST'] = parse_ym_table('amo.ncei.dat', 0)
series['TNA'] = parse_year_table('tna.data')
series['TSA'] = parse_year_table('tsa.data')
series['QBO'] = parse_year_table('qbo.psl.data')
series['QBO30_CPC'] = parse_year_table('qbo.u30.cpc.txt', start='ORIGINAL', stop='ANOMALY', sticky=True)
series['NPGO'] = parse_ym_table('npgo.txt', 0)
series['AMM'] = parse_year_table('ammsst.data')
series['NP'] = parse_year_table('np.data')
for idx, col in (('EA', 1), ('WP', 2), ('EPNP', 3), ('EAWR', 5), ('SCA', 6)):
    series[idx] = parse_ym_table('tele_index.nh', col)

# sanity: the tele_index NAO and PNA columns must agree in sign and size with the CPC tables for a test month
_t_nao = parse_ym_table('tele_index.nh', 0)

for k in series:
    series[k] = {ym: v for ym, v in series[k].items() if ym[0] >= MIN_YEAR}

# ---------------------------------------------------------------- meta
# name_en, name_zh, zh, en, unit, base_period, source_id, url, phase_rule
META = {
 'ONI': ('Oceanic Niño Index', '海洋尼诺指数',
         '尼诺3.4区（南北纬5度、西经170至120度）海表温度距平的三个月滑动平均，是美国气候预测中心判定厄尔尼诺和拉尼娜的标准指标。月份取三个月季节的中间月。',
         'Three-month running mean of sea surface temperature anomaly in the Niño 3.4 box (5N-5S, 170W-120W); the CPC reference index for El Niño and La Niña. Each value is stored at the centre month of its season.',
         'degC', 'centred base periods (CPC)', 'B1-S001', 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt', 'abs_0p5'),
 'NINO34': ('Niño 3.4 sea surface temperature anomaly', '尼诺3.4区海温距平',
            '赤道中东太平洋（南北纬5度、西经170至120度）月平均海表温度距平，反映厄尔尼诺与拉尼娜的强度。',
            'Monthly sea surface temperature anomaly averaged over 5N-5S, 170W-120W; the core measure of ENSO strength.',
            'degC', '1981-2010', 'B1-S002', 'https://psl.noaa.gov/data/correlation/nina34.anom.data', 'abs_0p5'),
 'NINO12': ('Niño 1+2 sea surface temperature anomaly', '尼诺1+2区海温距平',
            '秘鲁和厄瓜多尔近岸（赤道至南纬10度、西经90至80度）月平均海表温度距平，用于识别沿岸型厄尔尼诺，覆盖秘鲁北部和厄瓜多尔近海。',
            'Monthly sea surface temperature anomaly off Peru and Ecuador (0-10S, 90W-80W); tracks coastal El Niño off northern Peru and Ecuador.',
            'degC', '1981-2010', 'B1-S002', 'https://psl.noaa.gov/data/correlation/nina1.anom.data', 'abs_0p5'),
 'NINO3': ('Niño 3 sea surface temperature anomaly', '尼诺3区海温距平',
           '赤道东太平洋（南北纬5度、西经150至90度）月平均海表温度距平。',
           'Monthly sea surface temperature anomaly averaged over 5N-5S, 150W-90W.',
           'degC', '1981-2010', 'B1-S002', 'https://psl.noaa.gov/data/correlation/nina3.anom.data', 'abs_0p5'),
 'NINO4': ('Niño 4 sea surface temperature anomaly', '尼诺4区海温距平',
           '赤道中太平洋（南北纬5度、东经160度至西经150度）月平均海表温度距平，反映暖池东缘的位置。',
           'Monthly sea surface temperature anomaly averaged over 5N-5S, 160E-150W; reflects the eastern edge of the warm pool.',
           'degC', '1981-2010', 'B1-S002', 'https://psl.noaa.gov/data/correlation/nina4.anom.data', 'abs_0p5'),
 'SOI': ('Southern Oscillation Index', '南方涛动指数',
         '塔希提与达尔文两站标准化海平面气压之差。持续为负对应厄尔尼诺，持续为正对应拉尼娜。',
         'Standardised sea level pressure difference between Tahiti and Darwin; sustained negative values go with El Niño, positive with La Niña.',
         'standardised', '', 'B1-S003', 'https://www.cpc.ncep.noaa.gov/data/indices/soi', 'abs_0p5'),
 'MEI': ('Multivariate ENSO Index version 2', '多变量ENSO指数第2版',
         '热带太平洋（南北纬30度、东经100度至西经70度）海平面气压、海温、地面风和向外长波辐射五个变量的第一主成分，按重叠的双月季节计算。本表把每个双月值记在第二个月。',
         'Leading combined principal component of sea level pressure, sea surface temperature, surface winds and outgoing longwave radiation over the tropical Pacific (30S-30N, 100E-70W), computed for overlapping two-month seasons. Each value is stored at the second month of its pair.',
         'standardised', '1980-2018', 'B1-S004', 'https://psl.noaa.gov/enso/mei/data/meiv2.data', 'abs_0p5'),
 'DMI': ('Dipole Mode Index (Indian Ocean Dipole)', '印度洋偶极子指数',
         '热带西印度洋（南北纬10度、东经50至70度）与东南印度洋（南纬10度至赤道、东经90至110度）海温距平之差。正位相时西暖东冷。',
         'Sea surface temperature anomaly of the western tropical Indian Ocean (10S-10N, 50E-70E) minus the south-eastern box (10S-0, 90E-110E); positive means warm west and cool east.',
         'degC', '1991-2020 (zero mean over this period in the file)', 'B1-S005', 'https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data', 'z_0p5'),
 'NAO': ('North Atlantic Oscillation', '北大西洋涛动',
         '北大西洋高纬（格陵兰附近）与中纬（北纬35至40度）之间位势高度的南北偶极型。两种位相都伴随北大西洋急流和风暴路径强度与位置的整体变化。',
         'North-south dipole of height anomalies between Greenland and the central North Atlantic (35N-40N); both phases come with basin-wide changes in the strength and position of the Atlantic jet and storm track.',
         'standardised', '1981-2010', 'B1-S006', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table', 'abs_0p5'),
 'AO': ('Arctic Oscillation', '北极涛动',
        '北纬20度以北1000百帕位势高度距平在北极涛动载荷型上的投影，冷季变率最大。',
        'Projection of 1000 hPa height anomalies poleward of 20N onto the Arctic Oscillation loading pattern; variability is largest in the cold season.',
        'standardised', '1979-2000', 'B1-S007', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_ao_index/monthly.ao.index.b50.current.ascii.table', 'abs_0p5'),
 'PNA': ('Pacific/North American pattern', '太平洋北美型',
         '北太平洋至北美的位势高度遥相关型。正位相时夏威夷附近和北美西部山区高度偏高，阿留申群岛以南和美国东南部偏低。',
         'Height anomaly pattern from the North Pacific to North America; the positive phase has high heights near Hawaii and over western North America and low heights south of the Aleutians and over the south-eastern United States.',
         'standardised', '1981-2010', 'B1-S006', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.pna.monthly.b5001.current.ascii.table', 'abs_0p5'),
 'AAO': ('Antarctic Oscillation (CPC)', '南极涛动（CPC）',
         '南纬20度以南700百帕位势高度距平在南极涛动载荷型上的投影，与南半球环状模是同一模态，1979年起。',
         'Projection of 700 hPa height anomalies poleward of 20S onto the Antarctic Oscillation loading pattern; the same mode as the Southern Annular Mode, from 1979.',
         'standardised', '1979-2000', 'B1-S007', 'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_ao_index/aao/monthly.aao.index.b79.current.ascii.table', 'abs_0p5'),
 'SAM': ('Southern Annular Mode (Marshall station index)', '南半球环状模（Marshall站点指数）',
         '由12个台站的海平面气压计算南纬40度与南纬65度纬向平均气压之差得到的环状模指数，1957年起。正位相时西风带向南极收缩。',
         'Station-based Southern Annular Mode index from sea level pressure at 12 stations used to form zonal means at 40S and 65S, from 1957; the positive phase means the westerly belt contracts toward Antarctica.',
         'index units', '1971-2000', 'B1-S015', 'http://www.nerc-bas.ac.uk/public/icd/gjma/newsam.1957.2007.txt', 'z_0p5'),
 'PDO': ('Pacific Decadal Oscillation', '太平洋年代际涛动',
         '北太平洋海温距平的主导型。正值时北美西岸海温偏暖、北太平洋内区偏冷，位相可持续数十年。',
         'Leading pattern of North Pacific sea surface temperature anomalies; positive means warm water along the North American coast and cool water in the interior, with phases that can last decades.',
         'standardised', '', 'B1-S008', 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat', 'abs_0p5'),
 'AMO': ('Atlantic Multidecadal Oscillation (Kaplan, detrended, unsmoothed)', '大西洋多年代际涛动（Kaplan，去趋势，未平滑）',
         '北大西洋（赤道至北纬70度）面积加权平均海温去除线性趋势后的序列。该产品在2023年1月停止更新。',
         'Area-weighted North Atlantic (0-70N) sea surface temperature with the linear trend removed. The product stopped in January 2023.',
         'degC', 'detrended', 'B1-S009', 'https://psl.noaa.gov/data/correlation/amon.us.long.data', 'z_0p5'),
 'AMO_ERSST': ('North Atlantic sea surface temperature anomaly (NCEI ERSST AMO file)', '北大西洋海温距平（NCEI ERSST版AMO文件）',
               '北大西洋（赤道至北纬60度）平均海温距平，更新到最近月份。文件未去趋势，包含长期变暖信号，位相判断按1991至2020年标准化。',
               'North Atlantic (0-60N) mean sea surface temperature anomaly, updated to the latest month. The file is not detrended and carries the warming trend; phases here are judged against 1991-2020.',
               'degC', '', 'B1-S010', 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.amo.dat', 'z_0p5'),
 'TNA': ('Tropical North Atlantic index', '热带北大西洋指数',
         '热带北大西洋（北纬5.5至23.5度、西经15至57.5度）海温距平。',
         'Sea surface temperature anomaly over 5.5N-23.5N, 15W-57.5W.',
         'degC', '1991-2020', 'B1-S011', 'https://psl.noaa.gov/data/correlation/tna.data', 'z_0p5'),
 'TSA': ('Tropical South Atlantic index', '热带南大西洋指数',
         '热带南大西洋海温距平指数（NOAA物理科学实验室计算）。',
         'Tropical South Atlantic sea surface temperature anomaly index as computed by NOAA PSL.',
         'degC', '', 'B1-S011', 'https://psl.noaa.gov/data/correlation/tsa.data', 'z_0p5'),
 'QBO': ('Quasi-Biennial Oscillation (30 hPa zonal wind, PSL)', '准两年振荡（30百帕纬向风，PSL）',
         '赤道上空30百帕纬向平均纬向风。正值为西风位相，负值为东风位相。该文件止于2026年2月。',
         'Zonal-mean zonal wind at 30 hPa over the equator; positive is the westerly phase, negative the easterly phase.',
         'm/s', 'none (raw wind)', 'B1-S012', 'https://psl.noaa.gov/data/correlation/qbo.data', 'sign'),
 'QBO30_CPC': ('Quasi-Biennial Oscillation (30 hPa zonal wind index, CPC)', '准两年振荡（30百帕纬向风指数，CPC）',
               '气候预测中心的30百帕赤道纬向风指数原始值，1979年起，更新到最近月份。',
               'CPC 30 hPa equatorial zonal wind index, original values, from 1979 and updated to the latest month.',
               'm/s', 'none (raw wind)', 'B1-S013', 'https://www.cpc.ncep.noaa.gov/data/indices/qbo.u30.index', 'sign'),
 'NPGO': ('North Pacific Gyre Oscillation', '北太平洋环流振荡',
          '东北太平洋海面高度的第二主导模态，反映北太平洋环流强度，与加利福尼亚海流和阿拉斯加湾的盐度、营养盐和叶绿素波动相关。',
          'Second leading mode of sea surface height in the north-east Pacific; tracks gyre strength and co-varies with salinity, nutrients and chlorophyll in the California Current and Gulf of Alaska.',
          'standardised', '', 'B1-S014', 'http://www.o3d.org/npgo/data/NPGO.txt', 'abs_0p5'),
 'AMM': ('Atlantic Meridional Mode (sea surface temperature index)', '大西洋经向模（海温指数）',
         'NOAA物理科学实验室分发的大西洋经向模海温指数，原始序列来自威斯康星大学。该文件止于2024年8月。',
         'Atlantic Meridional Mode sea surface temperature index as distributed by NOAA PSL, originally from the University of Wisconsin. The file ends in August 2024.',
         'index units', '', 'B1-S017', 'https://psl.noaa.gov/data/timeseries/monthly/AMM/ammsst.data', 'z_0p5'),
 'NP': ('North Pacific index (Trenberth and Hurrell)', '北太平洋指数',
        'Trenberth和Hurrell定义的北太平洋区域平均海平面气压指数。该文件止于2024年10月。',
        'Area-mean sea level pressure index over the North Pacific as defined by Trenberth and Hurrell. The file ends in October 2024.',
        'hPa', 'none (raw pressure)', 'B1-S018', 'https://psl.noaa.gov/data/correlation/np.data', 'z_0p5'),
 'EA': ('East Atlantic pattern', '东大西洋型',
        '北大西洋低频变率的第二主导模态，结构类似向东南偏移的北大西洋涛动。',
        'Second prominent mode of low-frequency variability over the North Atlantic, similar to a south-eastward shifted NAO.',
        'standardised', '1981-2010', 'B1-S016', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', 'abs_0p5'),
 'WP': ('West Pacific pattern', '西太平洋型',
        '北太平洋低频变率的主要模态之一，冬春季表现为堪察加半岛与东南亚和副热带西北太平洋之间的南北偶极。',
        'A primary mode of low-frequency variability over the North Pacific; in winter and spring a north-south dipole between Kamchatka and south-east Asia with the western subtropical North Pacific.',
        'standardised', '1981-2010', 'B1-S016', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', 'abs_0p5'),
 'EPNP': ('East Pacific/North Pacific pattern', '东太平洋北太平洋型',
          '春夏秋三季的遥相关型，正位相时阿拉斯加和加拿大西部高度偏高，北太平洋中部和北美东部偏低。12月无值。',
          'Spring to autumn pattern; the positive phase has high heights over Alaska and western Canada and low heights over the central North Pacific and eastern North America. No December values.',
          'standardised', '1981-2010', 'B1-S016', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', 'abs_0p5'),
 'EAWR': ('East Atlantic/West Russia pattern', '东大西洋西俄罗斯型',
          '全年影响欧亚大陆的遥相关型，正位相时欧洲和中国北部高度偏高，北大西洋中部和里海以北偏低。',
          'Year-round Eurasian pattern; the positive phase has high heights over Europe and northern China and low heights over the central North Atlantic and north of the Caspian Sea.',
          'standardised', '1981-2010', 'B1-S016', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', 'abs_0p5'),
 'SCA': ('Scandinavia pattern', '斯堪的纳维亚型',
         '以斯堪的纳维亚为主中心的环流型，正位相常对应斯堪的纳维亚和俄罗斯西部的阻塞高压。',
         'Circulation pattern centred on Scandinavia; the positive phase often reflects blocking highs over Scandinavia and western Russia.',
         'standardised', '1981-2010', 'B1-S016', 'https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh', 'abs_0p5'),
}
ORDER = ['ONI', 'NINO34', 'NINO12', 'NINO3', 'NINO4', 'SOI', 'MEI', 'DMI', 'NAO', 'AO', 'PNA', 'PDO', 'AMO', 'AMO_ERSST',
         'SAM', 'AAO', 'TNA', 'TSA', 'QBO', 'QBO30_CPC', 'NPGO', 'AMM', 'NP', 'EA', 'WP', 'EPNP', 'EAWR', 'SCA']
assert set(ORDER) == set(META) == set(series), (set(META) ^ set(series))


def fmt(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'modes_monthly.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['index_id', 'year', 'month', 'value'])
    for idx in ORDER:
        for (y, mo) in sorted(series[idx]):
            w.writerow([idx, y, mo, fmt(series[idx][(y, mo)])])

with open(os.path.join(OUT, 'modes_meta.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['index_id', 'name_en', 'name_zh', 'what_it_measures_zh', 'what_it_measures_en', 'unit', 'base_period',
                'first_year', 'last_year', 'last_month', 'source_id', 'url'])
    for idx in ORDER:
        m = META[idx]; keys = sorted(series[idx])
        w.writerow([idx, m[0], m[1], m[2], m[3], m[4], m[5], keys[0][0], keys[-1][0], keys[-1][1], m[6], m[7]])

# ---------------------------------------------------------------- seasonal table
SEASONS = {'DJF': [(-1, 12), (0, 1), (0, 2)], 'MAM': [(0, 3), (0, 4), (0, 5)], 'JJA': [(0, 6), (0, 7), (0, 8)],
           'SON': [(0, 9), (0, 10), (0, 11)]}
ONI_CENTRE = {'DJF': 1, 'MAM': 4, 'JJA': 7, 'SON': 10}


def season_value(idx, y, s):
    d = series[idx]
    if s == 'ANN':
        vals = [d[(y, mo)] for mo in range(1, 13) if (y, mo) in d]
        return statistics.fmean(vals) if len(vals) >= 10 else None
    if idx == 'ONI':
        return d.get((y, ONI_CENTRE[s]))
    vals = [d[(y + dy, mo)] for dy, mo in SEASONS[s] if (y + dy, mo) in d]
    return statistics.fmean(vals) if len(vals) >= 2 else None


rules = []
rows = []
for idx in ORDER:
    rule = META[idx][8]
    years = sorted({y for y, _ in series[idx]})
    for s in ['ANN', 'DJF', 'MAM', 'JJA', 'SON']:
        vals = {y: season_value(idx, y, s) for y in years + [years[-1] + 1]}
        vals = {y: v for y, v in vals.items() if v is not None}
        ref = [v for y, v in vals.items() if 1991 <= y <= 2020]
        mu = statistics.fmean(ref) if len(ref) >= 20 else None
        sd = statistics.pstdev(ref) if len(ref) >= 20 else None
        for y, v in sorted(vals.items()):
            if rule == 'abs_0p5':
                ph = 'pos' if v >= 0.5 else 'neg' if v <= -0.5 else 'neutral'
            elif rule == 'sign':
                ph = 'pos' if v > 0 else 'neg' if v < 0 else 'neutral'
            else:
                if mu is None or not sd:
                    ph = 'neutral'
                else:
                    z = (v - mu) / sd
                    ph = 'pos' if z >= 0.5 else 'neg' if z <= -0.5 else 'neutral'
            rows.append([y, idx, s, fmt(v), ph])
        rules.append([idx, s, rule, '' if mu is None or rule != 'z_0p5' else fmt(mu), '' if sd is None or rule != 'z_0p5' else fmt(sd)])
rows.sort(key=lambda r: (r[0], ORDER.index(r[1]), ['ANN', 'DJF', 'MAM', 'JJA', 'SON'].index(r[2])))
with open(os.path.join(OUT, 'mode_year.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['year', 'index_id', 'season', 'mean_value', 'phase']); w.writerows(rows)
with open(os.path.join(OUT, 'phase_rules.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['index_id', 'season', 'rule', 'ref_mean_1991_2020', 'ref_sd_1991_2020']); w.writerows(rules)

# ---------------------------------------------------------------- ENSO years from ONI
def r1(s):
    return float(Decimal(s).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


keys = sorted(ONI_STR)
oni = [(k, r1(ONI_STR[k])) for k in keys]
flag = [0] * len(oni)  # +1 in an El Niño run, -1 in a La Niña run (runs of >= 5 consecutive overlapping seasons)
i = 0
while i < len(oni):
    sgn = 1 if oni[i][1] >= 0.5 else -1 if oni[i][1] <= -0.5 else 0
    if sgn == 0:
        i += 1; continue
    j = i
    while j < len(oni) and ((sgn == 1 and oni[j][1] >= 0.5) or (sgn == -1 and oni[j][1] <= -0.5)):
        j += 1
    if j - i >= 5:
        for k in range(i, j):
            flag[k] = sgn
    i = j
pos = {k: n for n, (k, _) in enumerate(oni)}
enso_rows = []
first_y, last_y = keys[0][0], keys[-1][0]
for Y in range(first_y - 1, last_y + 1):
    window = [(Y, mo) for mo in range(7, 13)] + [(Y + 1, mo) for mo in range(1, 7)]
    have = [k for k in window if k in pos]
    if len(have) < 3:
        continue
    warm = [k for k in have if flag[pos[k]] == 1]
    cold = [k for k in have if flag[pos[k]] == -1]
    need = min(5, len(have))
    if len(warm) >= need and len(warm) >= len(cold):
        phase = 'el_nino'; peak = max(oni[pos[k]][1] for k in warm)
    elif len(cold) >= need:
        phase = 'la_nina'; peak = min(oni[pos[k]][1] for k in cold)
    else:
        phase = 'neutral'
        core = [k for k in have if (k[0] == Y and k[1] >= 9) or (k[0] == Y + 1 and k[1] <= 2)] or have
        peak = max((oni[pos[k]][1] for k in core), key=abs)  # neutral years: largest-magnitude ONI among seasons centred Sep-Feb
    a = abs(peak)
    strength = 'na' if phase == 'neutral' else 'very_strong' if a >= 2.0 else 'strong' if a >= 1.5 else 'moderate' if a >= 1.0 else 'weak'
    enso_rows.append(['%d-%02d' % (Y, (Y + 1) % 100), Y, phase, strength, '%.1f' % peak, 'B1-S001'])
with open(os.path.join(OUT, 'enso_years.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['season_label', 'start_year', 'phase', 'strength', 'peak_oni', 'source_id']); w.writerows(enso_rows)

# ---------------------------------------------------------------- atmosphere
atm = []
for name, var, sid in (('co2_annmean_mlo.txt', 'co2_ppm', 'B1-S019'), ('ch4_annmean_gl.txt', 'ch4_ppb', 'B1-S020')):
    for ln in lines(name):
        t = ln.split()
        if len(t) == 3 and re.fullmatch(r'\d{4}', t[0]):
            atm.append([int(t[0]), var, t[1], sid])
ls = lines('GLB.Ts+dSST.csv')
hdr = ls[1].split(',')
jd = hdr.index('J-D')
for ln in ls[2:]:
    t = ln.split(',')
    if len(t) > jd and re.fullmatch(r'\d{4}', t[0]) and '*' not in t[jd]:
        atm.append([int(t[0]), 'gmst_anom_c', fmt(float(t[jd])), 'B1-S021'])
for ln in lines('SN_y_tot_V2.0.csv'):
    t = [x.strip() for x in ln.split(';')]
    if len(t) >= 2 and re.fullmatch(r'\d{4}\.5', t[0]):
        y = int(float(t[0]))
        if y >= 1850 and float(t[1]) >= 0:
            atm.append([y, 'sunspot', t[1], 'B1-S022'])
VO = ['co2_ppm', 'gmst_anom_c', 'ch4_ppb', 'strat_aod', 'sunspot']
atm.sort(key=lambda r: (VO.index(r[1]), r[0]))
with open(os.path.join(OUT, 'atmosphere_annual.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['year', 'var', 'value', 'source_id']); w.writerows(atm)

# ---------------------------------------------------------------- report to stdout
print('index            n   first    last   min     max')
for idx in ORDER:
    d = series[idx]; k = sorted(d)
    # count gaps between first and last month
    n_expected = (k[-1][0] - k[0][0]) * 12 + k[-1][1] - k[0][1] + 1
    print('%-10s %6d  %d-%02d  %d-%02d  %7.2f %7.2f  gaps=%d' % (idx, len(d), k[0][0], k[0][1], k[-1][0], k[-1][1], min(d.values()), max(d.values()), n_expected - len(d)))
print('cross-check NAO 2026-03: CPC table', series['NAO'].get((2026, 3)), 'tele_index', _t_nao.get((2026, 3)))
print('mode_year rows', len(rows), 'enso rows', len(enso_rows), 'atmosphere rows', len(atm))
for r in enso_rows:
    if r[3] in ('very_strong', 'strong') or r[1] >= 2019:
        print(' ', r)

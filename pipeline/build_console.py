#!/usr/bin/env python3
"""Phase 2: integrate the lane tables into the console data package (map/data/).
Run: python3 -I pipeline/build_console.py      (needs geopandas, shapely, numpy)
Every lane is optional; a missing table leaves that layer empty and is reported."""
import csv, json, os, re, sys, math, datetime, collections, shutil
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = os.path.join(ROOT, "store"); OUT = os.path.join(ROOT, "map", "data"); os.makedirs(OUT, exist_ok=True)
csv.field_size_limit(10**9)
LOG = []
def log(*a):
    s = " ".join(str(x) for x in a); LOG.append(s); print(s)
def rd(lane, fn):
    p = os.path.join(ST, lane, fn)
    if not os.path.exists(p): log(f"[missing] {lane}/{fn}"); return []
    with open(p, encoding="utf8", newline="") as f: return list(csv.DictReader(f))
def num(v, d=None):
    try:
        x = float(v)
        return d if (math.isnan(x) or math.isinf(x)) else x
    except Exception: return d
def clean(s): return (s or "").replace("——", "，").strip()
V = json.load(open(os.path.join(ROOT, "spec", "vocab.json"), encoding="utf8"))
OV = json.load(open(os.path.join(ROOT, "spec", "overrides.json"), encoding="utf8")) if os.path.exists(os.path.join(ROOT, "spec", "overrides.json")) else {}

# ---------------- units ----------------
units = rd("A", "units.csv")
units = [u for u in units if u["unit_id"]]
UID = [u["unit_id"] for u in units]; UIX = {u: i for i, u in enumerate(UID)}; N = len(UID)
BIOME_COL = {1: "#3F8F6A", 2: "#A9BE6E", 3: "#76B39D", 4: "#8CC084", 5: "#2F6E63", 6: "#6C8FA3", 7: "#E3C567", 8: "#EAD9A0",
             9: "#7CC2CF", 10: "#B79AC8", 11: "#BFD3DC", 12: "#D98E73", 13: "#EBC9A8", 14: "#C76B98"}
biomes = {}
for u in units:
    if u["realm_type"] == "T" and u.get("biome_id"):
        b = str(u["biome_id"]).split(".")[0]
        if b not in biomes:
            bi = int(b) if b.lstrip("-").isdigit() else 0
            biomes[b] = {"en": u.get("biome_name_en", ""), "zh": clean(u.get("biome_name_zh", "")), "color": BIOME_COL.get(bi, "#EEF0F2")}
biomes = dict(sorted(biomes.items(), key=lambda kv: (int(kv[0]) if kv[0].lstrip("-").isdigit() and int(kv[0]) > 0 else 99)))
U = []
for u in units:
    U.append({"id": u["unit_id"], "t": u["realm_type"], "en": u.get("name_en", ""), "zh": clean(u.get("name_zh", "")),
              "biome": str(u.get("biome_id", "")).split(".")[0], "realm_en": u.get("realm_en", ""), "realm_zh": clean(u.get("realm_zh", "")),
              "prov": u.get("province_en", ""), "area": num(u.get("area_km2")), "lon": num(u.get("centroid_lon")), "lat": num(u.get("centroid_lat")),
              "base": {}, "clim": {}})
log(f"units {N}: T {sum(1 for u in U if u['t']=='T')}, M {sum(1 for u in U if u['t']=='M')}, biomes {len(biomes)}")

# ---------------- baseline ----------------
BV = V["baseline_var"]
for lane in ("B2", "D"):
    for r in rd(lane, "baseline_unit.csv"):
        i = UIX.get(r["unit_id"]); var = r["var"]
        if i is None or var not in BV: continue
        if var == "koppen_dominant": U[i]["base"][var] = r["value"]
        else:
            v = num(r["value"])
            if v is not None: U[i]["base"][var] = round(v, 3)
for r in rd("B2", "clim_unit_month.csv") + rd("M2", "clim_microbe_month.csv") + rd("M2", "clim_microbe_month_land.csv") + rd("M2", "clim_microbe_month_marine.csv"):
    i = UIX.get(r["unit_id"]); v = num(r["value"])
    if i is None or v is None: continue
    U[i]["clim"].setdefault(r["var"], [None] * 12)[int(float(r["month"])) - 1] = round(v, 3)
EVC = {"direct": "d", "inferred": "i", "modelled": "m"}
for lane in ("M1", "M2"):
    for fn in ("baseline_microbe.csv", "baseline_microbe_land.csv", "baseline_microbe_marine.csv"):
        for r in rd(lane, fn):
            i = UIX.get(r["unit_id"]); var = r["var"]
            if i is None or var not in BV: continue
            if var in ("mycorrhiza_dominant", "bloom_month"): U[i]["base"][var] = r["value"]
            else:
                v = num(r["value"])
                if v is None: continue
                U[i]["base"][var] = round(v, 4)
            ev = EVC.get((r.get("evidence") or "").strip())
            if ev: U[i].setdefault("micev", {})[var] = ev
cov = collections.Counter(k for u in U for k in u["base"])
log("baseline coverage:", dict(cov.most_common()))
nbad = 0
for r in rd("M2", "chl_bloom_flags.csv"):
    if (r.get("winter_max_suspect") or "").strip().lower() in ("yes", "true", "1"):
        i = UIX.get(r["unit_id"])
        if i is not None and "bloom_month" in U[i].get("base", {}): U[i]["base"].pop("bloom_month"); U[i].get("micev", {}).pop("bloom_month", None); nbad += 1
log(f"bloom_month withheld in {nbad} turbid shelf units (satellite artefact)")
MICV = [k for k in BV if k.startswith(("mic_", "fung", "mycor", "n_fix", "soil_resp", "chl_seas", "bloom"))]
log("microbial baseline vars:", {k: cov[k] for k in MICV if k in cov})
log("microbial evidence mix:", dict(collections.Counter(v for u in U for k, v in u.get("micev", {}).items() if k in MICV)))

# ---------------- yearly state ----------------
SEAS = ["ANN", "DJF", "MAM", "JJA", "SON"]; SIX = {s: i for i, s in enumerate(SEAS)}
state = rd("B2", "state_unit_season.csv")
ys = sorted({int(float(r["year"])) for r in state}) if state else list(range(1982, 2026))
Y0, Y1 = max(1982, ys[0]), ys[-1]; YEARS = list(range(Y0, Y1 + 1)); Y = len(YEARS)
z1 = np.full((N, Y, 5), -128, np.int8); z2 = np.full((N, Y, 5), -128, np.int8); z3 = np.full((N, Y, 5), -128, np.int8)
a1 = np.full((N, Y, 5), -32768, np.int16); a2 = np.full((N, Y, 5), -32768, np.int16); a3 = np.full((N, Y, 5), -32768, np.int16)
nst = 0
for r in state:
    i = UIX.get(r["unit_id"]); y = int(float(r["year"])); s = SIX.get(r["season"]); var = r["var"]
    if i is None or s is None or not (Y0 <= y <= Y1): continue
    z = num(r["z"]); a = num(r["anom"]); yi = y - Y0
    prim = (var == "t" and U[i]["t"] == "T") or (var == "sst" and U[i]["t"] == "M")
    if prim:
        if z is not None: z1[i, yi, s] = int(max(-127, min(127, round(z * 10))))
        if a is not None: a1[i, yi, s] = int(max(-32767, min(32767, round(a * 100))))
        nst += 1
    elif var == "p" and U[i]["t"] == "T":
        if z is not None: z2[i, yi, s] = int(max(-127, min(127, round(z * 10))))
        if a is not None: a2[i, yi, s] = int(max(-32767, min(32767, round(a))))
        nst += 1
import base64
nmic = 0
z3r = np.full((N, Y, 5), -128, np.int16)   # rounded copy, only for the wet-limb correlation
for r in rd("M2", "state_microbe_season.csv") + rd("M2", "state_microbe_season_land.csv") + rd("M2", "state_microbe_season_marine.csv"):
    i = UIX.get(r["unit_id"]); s_ = SIX.get(r["season"]); var = r["var"]
    if i is None or s_ is None: continue
    try: y = int(float(r["year"]))
    except Exception: continue
    if not (Y0 <= y <= Y1): continue
    prim = (var == "mica" and U[i]["t"] == "T") or (var == "chl" and U[i]["t"] == "M")
    if not prim: continue
    zz = num(r.get("z")); aa = num(r.get("anom")); yi = y - Y0
    if zz is not None: z3[i, yi, s_] = int(max(-127, min(127, math.trunc(zz * 10 + math.copysign(1e-9, zz)))))   # truncated so the 1.0 and 2.0 s.d. lines are exact
    if zz is not None: z3r[i, yi, s_] = int(max(-127, min(127, round(zz * 10))))
    if aa is not None: a3[i, yi, s_] = int(max(-32767, min(32767, round(aa * 100))))
    nmic += 1
log(f"microbial state rows used {nmic}; units with a microbial z {(z3[:, :, 0] != -128).any(axis=1).sum()}")
wet = 0
for i, u in enumerate(U):
    if u["t"] != "T": continue
    m = (z3r[i] != -128) & (z2[i] != -128)
    if m.sum() < 30: continue
    x = z3r[i][m].astype(float); y = z2[i][m].astype(float)
    if x.std() < 1e-6 or y.std() < 1e-6: continue
    r_ = float(np.corrcoef(x, y)[0, 1])
    u["micr"] = round(r_, 2)
    if r_ <= -0.15: u["wetlimb"] = 1; wet += 1
for r in rd("M2", "mica_floor_flags.csv"):   # seasons normally too dry or frozen for activity: deviations there look large
    i = UIX.get(r["unit_id"]); s_ = SIX.get(r["season"])
    if i is not None and s_ and U[i]["t"] == "T" and (num(r["share_zero_mica_spec"]) or 0) >= 1 / 3: U[i].setdefault("lowb", []).append(s_)
log(f"units with a normally inactive season: {sum(1 for u in U if u.get('lowb'))}")
log(f"wet-limb units (drier means higher microbial activity): {wet}")
blob = z1.tobytes() + z2.tobytes() + z3.tobytes() + a1.astype("<i2").tobytes() + a2.astype("<i2").tobytes() + a3.astype("<i2").tobytes()
with open(os.path.join(OUT, "state.json"), "w") as f:   # int8 z-scores x10 and int16 anomalies, base64, unit x year x season
    json.dump({"layout": "z1 int8, z2 int8, z3 int8, a1 int16le, a2 int16le, a3 int16le; each units x years x 5 seasons", "n": int(z1.size), "b64": base64.b64encode(blob).decode()}, f)
log(f"state rows used {nst}, years {Y0}-{Y1}, units with primary z {(z1[:, :, 0] != -128).any(axis=1).sum()}")

# ---------------- modes ----------------
meta = rd("B1", "modes_meta.csv"); monthly = rd("B1", "modes_monthly.csv")
ser = collections.defaultdict(dict)
for r in monthly:
    v = num(r["value"])
    if v is not None and abs(v) < 900: ser[r["index_id"]][(int(float(r["year"])), int(float(r["month"])))] = v
def find(*names):
    low = {k.lower().replace(".", "").replace("_", "").replace(" ", "").replace("-", ""): k for k in ser}
    for n in names:
        k = low.get(n.lower().replace(".", "").replace("_", "").replace(" ", "").replace("-", ""))
        if k: return k
    return None
ONI = find("ONI"); DMI = find("DMI", "IOD")
WANT = [("ONI",), ("NINO12", "NINO1+2", "NINO1.2", "NINO12SST"), ("SOI",), ("DMI", "IOD"), ("NAO",), ("AO",), ("PDO",), ("AMO_ERSST", "AMO", "AMV"), ("SAM", "AAO"), ("PNA",), ("TNA",), ("NPGO",)]
order_ids = [k for k in (find(*w) for w in WANT) if k]
def smean(idx, y, s):
    mm = {"ANN": [(y, m) for m in range(1, 13)], "DJF": [(y - 1, 12), (y, 1), (y, 2)], "MAM": [(y, 3), (y, 4), (y, 5)], "JJA": [(y, 6), (y, 7), (y, 8)], "SON": [(y, 9), (y, 10), (y, 11)]}[s]
    vals = [ser[idx][k] for k in mm if k in ser[idx]]
    return round(sum(vals) / len(vals), 3) if len(vals) >= (9 if s == "ANN" else 2) else None
metab = {m["index_id"]: m for m in meta}
M_meta, M_year, sd_of = [], {}, {}
for k in order_ids:
    vals = [v for (y, m), v in ser[k].items() if 1991 <= y <= 2020]
    sd = float(np.std(vals)) if len(vals) > 24 else 1.0
    sd_of[k] = sd; m = metab.get(k, {})
    M_meta.append({"id": k, "label": k.split("_")[0], "en": m.get("name_en", k), "zh": clean(m.get("name_zh", k)), "desc_zh": clean(m.get("what_it_measures_zh", "")), "desc_en": m.get("what_it_measures_en", ""), "sd": round(sd, 3), "url": m.get("url", "")})
    M_year[k] = {s: [smean(k, y, s) for y in YEARS] for s in SEAS}
M_monthly = {}
if ONI:
    ks = sorted(k for k in ser[ONI] if k[0] >= Y0)
    if ks:
        y0, m0 = ks[0]; arr = []
        y, m = y0, m0
        while (y, m) <= ks[-1]:
            arr.append(ser[ONI].get((y, m))); m += 1
            if m > 12: y, m = y + 1, 1
        M_monthly["ONI"] = {"y0": y0, "m0": m0, "v": arr}
enso = []
for r in rd("B1", "enso_years.csv"):
    sy = int(float(r["start_year"])); ph = r["phase"].strip().lower()
    enso.append({"label": r["season_label"], "start": sy, "prov": sy >= datetime.date.today().year, "phase": ph, "strength": r.get("strength", "").strip().lower() or "na", "peak": num(r.get("peak_oni"))})
flags = {k: [0] * Y for k in ("el_nino", "la_nina", "iod_pos", "iod_neg")}
# bit 1 = early part of the year (the ENSO season that began the year before: DJF, MAM); bit 2 = late part (JJA, SON)
for e in enso:
    if e["phase"] in ("el_nino", "la_nina"):
        if Y0 <= e["start"] <= Y1: flags[e["phase"]][e["start"] - Y0] |= 2
        if Y0 <= e["start"] + 1 <= Y1: flags[e["phase"]][e["start"] + 1 - Y0] |= 1
EARLY = {"DJF", "JFM", "FMA", "MAM", "AMJ"}; LATE = {"MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"}
def half_mask(season):
    toks = set(re.findall(r"[A-Z]{3}", (season or "").upper())); m = (1 if toks & EARLY else 0) | (2 if toks & LATE else 0)
    return m or 3
if DMI:
    for yi, y in enumerate(YEARS):
        v = smean(DMI, y, "SON")
        if v is not None:
            if v >= 0.4: flags["iod_pos"][yi] = 1
            if v <= -0.4: flags["iod_neg"][yi] = 1
atmo = collections.defaultdict(dict)
for r in rd("B1", "atmosphere_annual.csv"):
    v = num(r["value"])
    if v is not None: atmo[r["var"]][int(float(r["year"]))] = v
tele = []
PH_POS = {"pos", "positive", "+", "warm", "el_nino", "elnino", "el nino"}; PH_NEG = {"neg", "negative", "-", "cold", "cool", "la_nina", "lanina", "la nina"}
for r in rd("B1", "teleconnections.csv"):
    if r.get("verified", "yes").strip().lower() == "no" or r["tc_id"] in OV.get("drop_tele", []): continue
    r.update({k: v for k, v in OV.get("tele", {}).get(r["tc_id"], {}).items() if not k.startswith("_")})
    ph = r["phase"].strip().lower(); sign = 1 if ph in PH_POS else -1 if ph in PH_NEG else 0
    idx = r["index_id"]; key = find(idx) or idx; up = idx.upper()
    act = [0] * Y
    if sign:
        if up in ("ONI", "ENSO", "SOI") or up.startswith("NINO") or up.startswith("MEI"):
            hm = half_mask(r.get("season", "")); act = [1 if (b & hm) else 0 for b in flags["el_nino" if sign > 0 else "la_nina"]]
        elif up in ("DMI", "IOD"):
            act = flags["iod_pos" if sign > 0 else "iod_neg"][:]
        elif key in ser:
            s = r.get("season", "").strip().upper(); s = s if s in SIX else "ANN"
            for yi, y in enumerate(YEARS):
                v = smean(key, y, s)
                if v is not None and v * sign >= 0.5 * sd_of.get(key, 1.0): act[yi] = 1
    b = [num(r.get(k)) for k in ("lon_min", "lat_min", "lon_max", "lat_max")]
    tele.append({"id": r["tc_id"], "index": idx, "phase": ph, "en": r.get("region_name_en", ""), "zh": clean(r.get("region_name_zh", "")),
                 "bbox": b if all(x is not None for x in b) and b[0] < b[2] and b[1] < b[3] else None, "season": r.get("season", ""), "effect": r.get("effect", "other"),
                 "strength": r.get("strength", ""), "conf": r.get("confidence", ""), "sum_zh": clean(r.get("summary_zh", "")), "sum_en": r.get("summary_en", ""), "url": r.get("url", ""), "act": act})
log(f"modes {len(M_meta)} ({', '.join(order_ids)}), enso seasons {len(enso)}, tele {len(tele)}, tele active somewhere {sum(1 for x in tele if any(x['act']))}")

# ---------------- geometry helpers ----------------
import geopandas as gpd
from shapely.geometry import Point, box
from shapely.strtree import STRtree
gT = gpd.read_file(os.path.join(ST, "A", "units_terrestrial.gpkg")); gM = gpd.read_file(os.path.join(ST, "A", "units_marine.gpkg"))
idcol = lambda g: "unit_id" if "unit_id" in g.columns else [c for c in g.columns if c.lower() == "unit_id"][0]
geomT, idT = list(gT.geometry), list(gT[idcol(gT)]); geomM, idM = list(gM.geometry), list(gM[idcol(gM)])
treeT, treeM = STRtree(geomT), STRtree(geomM)
def locate(lon, lat, realm, maxdeg=3.0):
    if lon is None or lat is None: return None
    p = Point(lon, lat)
    for geoms, ids, tree in ([(geomT, idT, treeT), (geomM, idM, treeM)] if realm != "M" else [(geomM, idM, treeM), (geomT, idT, treeT)]):
        for k in tree.query(p):
            if geoms[k].covers(p): return ids[k]
        if realm in ("T", "M"):
            k = tree.nearest(p)
            if k is not None and geoms[k].distance(p) <= maxdeg: return ids[k]
    return None
cenT = [(U[UIX[i]]["lon"], U[UIX[i]]["lat"], i) for i in idT if i in UIX]; cenM = [(U[UIX[i]]["lon"], U[UIX[i]]["lat"], i) for i in idM if i in UIX]

# ---------------- events ----------------
MAR_EV = {"marine_heatwave", "coral_bleaching", "harmful_algal_bloom", "hypoxia_dead_zone", "sea_ice_extreme", "fishery_collapse_closure", "oil_chemical_spill"}
def yr_of(s, d=None):
    m = re.match(r"\s*(\d{4})", s or ""); return int(m.group(1)) if m else d
events = []
for r in rd("C", "events.csv"):
    y = yr_of(r.get("year")) or yr_of(r.get("start_date"))
    if y is None or r["event_id"] in OV.get("drop_events", {}): continue
    eo = OV.get("events", {}).get(r["event_id"], {})
    if "lon" in eo: r["lon"], r["lat"] = eo["lon"], eo["lat"]
    if "type" in eo: r["type"] = eo["type"]
    y0 = yr_of(r.get("start_date"), y); y1 = max(y0, yr_of(r.get("end_date"), y0)); y1 = min(y1, y0 + 12)
    if y1 < Y0 or y0 > Y1: continue
    lon, lat = num(r.get("lon")), num(r.get("lat")); ty = r["type"]; mar = ty in MAR_EV
    us = []
    u = locate(lon, lat, "M" if mar else "T", 2.0)
    if u: us.append(u)
    b = [num(r.get(k)) for k in ("lon_min", "lat_min", "lon_max", "lat_max")]
    if all(x is not None for x in b) and b[0] < b[2] and b[1] < b[3] and (b[2] - b[0]) * (b[3] - b[1]) <= 60 * 40:
        cands = (cenM if mar else cenT) + ((cenT if ty in ("tropical_cyclone", "oil_chemical_spill", "harmful_algal_bloom") else []) if mar else (cenM if ty in ("tropical_cyclone", "volcanic_eruption", "earthquake_tsunami", "nuclear_accident") else []))
        for (cx, cy, uid) in cands:
            if cx is not None and b[0] <= cx <= b[2] and b[1] <= cy <= b[3] and uid not in us: us.append(uid)
    mag = (r.get("magnitude_value", "").strip() + " " + r.get("magnitude_unit", "").strip()).strip()
    events.append({"id": r["event_id"], "type": ty, "cause": r.get("cause", "unknown"), "en": r.get("name_en", ""), "zh": clean(r.get("name_zh", "")), "start": r.get("start_date", ""), "end": r.get("end_date", ""),
                   "y0": y0, "y1": y1, "lon": lon, "lat": lat, "mag": mag, "food_zh": clean(r.get("food_relevance_zh", "")), "sum_zh": clean(r.get("summary_zh", "")), "sum_en": r.get("summary_en", ""),
                   "url": r.get("url", ""), "units": us[:80]})
    for k2, v2 in eo.items():
        if k2 in ("mag", "sum_en", "sum_zh", "en", "zh"): events[-1][k2] = v2
MIC_EV_FIELDS = ("microbe_group", "organism", "evidence", "commodity_affected")
nme = 0
for r in rd("M3", "microbe_events.csv"):
    y = yr_of(r.get("year")) or yr_of(r.get("start_date"))
    if y is None: continue
    y0 = yr_of(r.get("start_date"), y); y1 = max(y0, yr_of(r.get("end_date"), y0)); y1 = min(y1, y0 + 12)
    if y1 < Y0 or y0 > Y1: continue
    lon, lat = num(r.get("lon")), num(r.get("lat")); ty = r.get("type", "microbial_outbreak")
    if ty not in V["event_type"]: ty = "microbial_outbreak"
    mar = ty in MAR_EV or (r.get("microbe_group", "") in ("phytoplankton", "harmful_algae", "marine_bacteria_vibrio", "shellfish_microbiota", "aquaculture_pathogens", "seaweed_epibionts"))
    us = []
    u = locate(lon, lat, "M" if mar else "T", 2.5)
    if u: us.append(u)
    b = [num(r.get(k)) for k in ("lon_min", "lat_min", "lon_max", "lat_max")]
    if all(x is not None for x in b) and b[0] < b[2] and b[1] < b[3] and (b[2] - b[0]) * (b[3] - b[1]) <= 60 * 40:
        for (cx, cy, uid) in (cenM if mar else cenT):
            if cx is not None and b[0] <= cx <= b[2] and b[1] <= cy <= b[3] and uid not in us: us.append(uid)
    mag = (r.get("magnitude_value", "").strip() + " " + r.get("magnitude_unit", "").strip()).strip()
    events.append({"id": r["event_id"], "type": ty, "cause": "natural", "en": r.get("name_en", ""), "zh": clean(r.get("name_zh", "")),
                   "start": r.get("start_date", ""), "end": r.get("end_date", ""), "y0": y0, "y1": y1, "lon": lon, "lat": lat, "mag": mag,
                   "food_zh": clean(r.get("food_relevance_zh", "")), "sum_zh": clean(r.get("summary_zh", "")), "sum_en": r.get("summary_en", ""),
                   "url": r.get("url", ""), "units": us[:80], "mic": 1,
                   "mgroup": r.get("microbe_group", ""), "organism": r.get("organism", ""), "mev": r.get("evidence", "")})
    events[-1].update({k2: v2 for k2, v2 in OV.get("events", {}).get(r["event_id"], {}).items() if k2 in ("mag", "sum_en", "sum_zh", "en", "zh")})
    nme += 1
log(f"microbial events {nme}")
log(f"events {len(events)}; with units {sum(1 for e in events if e['units'])}; types {dict(collections.Counter(e['type'] for e in events).most_common(8))}")
fire = None
fr = rd("C", "fire_unit_year.csv")
if fr:
    fy = sorted({int(float(r["year"])) for r in fr}); by = {}
    for r in fr:
        if r["unit_id"] in UIX:
            v = num(r.get("burned_frac"))
            by.setdefault(r["unit_id"], [None] * len(fy))[fy.index(int(float(r["year"])))] = None if v is None else round(v, 5)
    fire = {"years": fy, "by": by}; log(f"fire by unit: {len(by)} units, {fy[0]}-{fy[-1]}")

# ---------------- commodities and places ----------------
def months(s):
    """Parse month expressions such as '9-10', 'Sep-Oct', 'October to January', '3;4;5' into a set of 1..12."""
    if not s: return set()
    names = {n: i + 1 for i, n in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
    toks = re.findall(r"[A-Za-z]{3,}|\d{1,2}|-|–|to", s.lower()); seq = []
    for tk in toks:
        if tk in ("-", "–", "to"): seq.append("-")
        elif tk.isdigit():
            if 1 <= int(tk) <= 12: seq.append(int(tk))
        elif tk[:3] in names: seq.append(names[tk[:3]])
    out, i = set(), 0
    while i < len(seq):
        if seq[i] == "-": i += 1; continue
        if i + 2 < len(seq) and seq[i + 1] == "-" and seq[i + 2] != "-":
            a, b = seq[i], seq[i + 2]; m = a
            while True:
                out.add(m)
                if m == b: break
                m = m % 12 + 1
            i += 3
        else: out.add(seq[i]); i += 1
    return out
SEASON_OF = {12: 1, 1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 4, 10: 4, 11: 4}
def window(harv):
    hm = months(harv)
    if not hm or len(hm) >= 10: return None
    w = set()
    for m in hm:
        for back in range(0, 5): w.add(SEASON_OF[(m - back - 1) % 12 + 1])
    return sorted(w) if len(w) < 4 else None
AQUA = {"finfish_marine_wild", "finfish_farmed", "crustacean", "mollusc_bivalve", "cephalopod", "echinoderm_other", "seaweed_algae"}
coms = []
for r in rd("E", "commodities.csv"):
    if r.get("category") not in V["commodity_category"]: continue
    coms.append({"id": r["commodity_id"], "en": r.get("name_en", ""), "zh": clean(r.get("name_zh", "")), "latin": r.get("latin_name", ""), "kingdom": r.get("kingdom", ""), "cat": r["category"], "sys": r.get("production_system", ""),
                 "coupling": int(num(r.get("coupling"), 0) or 0), "realm": r.get("realm_type", ""), "win_en": r.get("key_window_en", ""), "win_zh": clean(r.get("key_window_zh", "")), "traits": [x.strip() for x in r.get("quality_traits", "").split(";") if x.strip()], "why_zh": clean(r.get("why_ecology_matters_zh", ""))})
CIX = {c["id"]: c for c in coms}
places = []; unplaced = 0
def e2rows():
    out = []
    for fn in sorted(glob.glob(os.path.join(ST, "E2", "commodity_place_*.csv"))):
        with open(fn, encoding="utf8", newline="") as f: out += list(csv.DictReader(f))
    return out
import glob
for r in rd("E", "commodity_place.csv") + e2rows():
    c = CIX.get(r["commodity_id"]); lon, lat = num(r.get("lon")), num(r.get("lat"))
    if not c or lon is None or lat is None: continue
    if r.get("verified", "yes").strip().lower() == "no": continue
    realm = "M" if (c["realm"] == "M" or (c["cat"] in AQUA and c["realm"] != "F" and r.get("place_kind") == "fishing_ground")) else "T"
    u = locate(lon, lat, realm, 4.0 if realm == "M" else 1.5)
    if not u: unplaced += 1; continue
    places.append({"id": r["cp_id"], "c": c["id"], "en": r.get("place_name_en", ""), "zh": clean(r.get("place_name_zh", "")), "iso": r.get("country_iso3", ""), "lon": round(lon, 3), "lat": round(lat, 3), "kind": r.get("place_kind", ""),
                   "harv": r.get("harvest_or_catch_months", ""), "win": window(r.get("harvest_or_catch_months", "")), "unit": u, "url": r.get("url", "")})
used = {p["c"] for p in places}
log(f"commodities {len(coms)}, places {len(places)} (unplaced {unplaced}), commodities with places {len(used)}, units with foods {len({p['unit'] for p in places})}")

# ---------------- rules ----------------
FLIP = {("heat", "low"): "cold", ("cold", "low"): "heat", ("drought", "low"): "wet", ("wet", "low"): "drought", ("sst_warm", "low"): "sst_cold", ("sst_cold", "low"): "sst_warm"}
DRV2TV = {"heat_stress": "heat", "temp_mean_high": "heat", "temp_mean_low": "cold", "frost_cold_snap": "cold", "drought": "drought", "water_excess": "wet", "smoke_fire": "fire_smoke", "sst_high": "sst_warm", "sst_low": "sst_cold",
          "marine_heatwave": "mhw", "el_nino": "el_nino", "la_nina": "la_nina", "iod_positive": "iod_pos", "iod_negative": "iod_neg", "water_temp_freshwater_high": "heat", "river_flow_low": "drought", "river_flow_high": "wet"}
rules = []
for lane in ("F1", "F2", "F3", "F4", "M4"):
    for r in rd(lane, "rules.csv"):
        if r.get("verified", "").strip().lower() != "yes": continue
        if r.get("trait") not in V["trait"] or r.get("direction") not in V["direction"]: continue
        tv = (r.get("trigger_var") or "none").strip(); td = (r.get("trigger_dir") or "").strip().lower()
        if not (tv == "cold" and r.get("driver") in ("temp_mean_low", "frost_cold_snap")): tv = FLIP.get((tv, td), tv)   # collectors wrote cold + low for low temperature, which is cold, not heat
        if tv in ("", "none") and r.get("driver") in DRV2TV: tv = DRV2TV[r["driver"]]
        if tv not in V["trigger_var"]: tv = "none"
        if r.get("driver") == "season_time_of_year": tv = "none"   # a season contrast is not a weather anomaly
        if r["rule_id"] in OV.get("drop_rules", []): continue
        rules.append({"id": r["rule_id"], "lane": lane, "c_en": r.get("commodity_en", ""), "c_zh": clean(r.get("commodity_zh", "")), "cat": r.get("commodity_category", ""), "latin": r.get("latin_name", ""), "window": r.get("life_stage_window", ""),
                      "driver": r.get("driver", ""), "cond": r.get("driver_condition", ""), "tv": tv, "trait": r["trait"], "detail": r.get("trait_detail", ""), "dir": r["direction"], "eff": r.get("effect_size", ""),
                      "mech_zh": clean(r.get("mechanism_zh", "")), "mech_en": r.get("mechanism_en", ""), "sens_zh": clean(r.get("sensory_implication_zh", "")), "grade": r.get("evidence_grade", ""), "region": r.get("study_region", ""),
                      "cite": r.get("citation", ""), "year": r.get("year", ""), "doi": r.get("doi", ""), "url": r.get("url", "") or (("https://doi.org/" + r["doi"]) if r.get("doi") else ""), "conf": r.get("confidence", ""),
                      "mgroup": r.get("microbe_group", ""), "mev": r.get("microbe_evidence", "")})
nov = 0
for r in rules:
    o = OV.get("rules", {}).get(r["id"])
    if o:
        nov += 1
        for k, v in o.items():
            if not k.startswith("_"): r[k] = v
import glob
POL = {}
for fn in glob.glob(os.path.join(ST, "QA", "polarity_*.csv")):
    for r in csv.DictReader(open(fn, encoding="utf8", newline="")):
        if r.get("correct_direction") in V["direction"]: POL[r["row_id"]] = r["correct_direction"]
npol = 0
for r in rules:
    if r["id"] in POL and r["id"] not in OV.get("rules", {}) or (r["id"] in POL and "dir" not in OV.get("rules", {}).get(r["id"], {})):
        if r["dir"] != POL[r["id"]]: r["dir"] = POL[r["id"]]; npol += 1
log(f"rule overrides applied {nov}; polarity corrections applied {npol} of {len(POL)} listed")
FISH = {"finfish_marine_wild", "finfish_farmed", "finfish_freshwater_wild"}; FRUIT = {"fruit_temperate", "fruit_tropical", "citrus", "berry"}; MEATS = {"beef", "dairy"}
def compat(a, b): return (not a) or (not b) or a == b or any(a in g and b in g for g in (FISH, FRUIT))
STOP = {"field", "forest", "local", "breed", "group", "processing", "outdoor", "access", "strain", "raw", "against", "finishing", "forage", "growing", "fast", "slow", "you", "beijing", "cereal", "legume", "shellfish", "nectar", "flow", "farmed", "fresh", "type", "meat", "and", "the", "of", "for", "with", "free", "range", "grass", "fed", "grain", "finished", "pacific", "atlantic", "european", "american", "asian", "black", "white", "red", "green", "sweet", "common", "general", "other", "crop", "crops", "fruit", "fish", "extensive", "intensive", "pasture", "raised", "based", "products", "product", "species", "marine", "sea", "northern", "southern", "eastern", "western", "japanese", "chinese", "indian", "blue", "yellow", "king", "giant", "true", "table", "high", "low", "quality", "mountain", "alpine", "organic", "feedlot", "grassfed", "montanera", "iberian", "saltmarsh", "bean", "beans", "oil", "leaf", "milk"}
def toks(s):
    out = set()
    for w in re.findall(r"[a-z]+", (s or "").lower()):
        if len(w) < 3 or w in STOP: continue
        if w.endswith("ies") and len(w) > 4: w = w[:-3] + "y"
        elif w.endswith("oes"): w = w[:-2]
        elif w.endswith("s") and not w.endswith("ss") and len(w) > 3: w = w[:-1]
        out.add(w)
    return out
SYN = {"cattle": "beef", "steer": "beef", "bovine": "beef", "cow": "dairy", "sheep": "lamb", "mutton": "lamb", "swine": "pork", "pig": "pork", "broiler": "chicken", "grapevine": "grape", "wine": "grape", "grape": "grape", "anchovy": "anchoveta", "prawn": "shrimp", "cacao": "cocoa", "chile": "chili", "chilli": "chili", "capsicum": "pepper", "corn": "maize", "groundnut": "peanut", "canola": "rapeseed", "hen": "egg", "layer": "egg", "venison": "deer", "nori": "laver", "pyropia": "laver", "porphyra": "laver"}
def norm(ts): return {SYN.get(x, x) for x in ts}
def binom(s):
    p = re.findall(r"[A-Za-z]+", (s or "").lower()); return (p[0], p[1] if len(p) > 1 and p[1] not in ("spp", "sp", "x", "and", "var") else "") if p else ("", "")
def match_rules(name_en, cid, latin, cat):
    ct = norm(toks(name_en) | toks(cid.replace("_", " "))); g, sp = binom(latin); spec, catl = [], []
    for k, r in enumerate(rules):
        rg, rsp = binom(r["latin"]); rt = norm(toks(r["c_en"]))
        hit = bool(g and rg and g == rg and (not sp or not rsp or sp == rsp)) or bool(ct & rt)
        if hit and compat(r["cat"], cat): spec.append(k)
        elif r["cat"] == cat: catl.append(k)
    return spec, catl
rmap = {}
for c in coms:
    s, cl = match_rules(c["en"], c["id"], c["latin"], c["cat"])
    rmap[c["id"]] = {"s": s, "c": [] if s else cl}
bad = [r["id"] for r in rules if (r["driver"] in ("temp_mean_low", "frost_cold_snap", "sst_low") and r["tv"] in ("heat", "sst_warm", "mhw")) or (r["driver"] in ("heat_stress", "temp_mean_high", "sst_high") and r["tv"] in ("cold", "sst_cold")) or (r["driver"] == "drought" and r["tv"] == "wet") or (r["driver"] == "water_excess" and r["tv"] == "drought")]
assert not bad, f"rules that fire on the opposite weather: {bad}"
log(f"rules {len(rules)} verified; by lane {dict(collections.Counter(r['lane'] for r in rules))}; trigger vars {dict(collections.Counter(r['tv'] for r in rules).most_common())}")
log(f"commodities with specific rules {sum(1 for c in coms if rmap[c['id']]['s'])}, with only category rules {sum(1 for c in coms if not rmap[c['id']]['s'] and rmap[c['id']]['c'])}, with none {sum(1 for c in coms if not rmap[c['id']]['s'] and not rmap[c['id']]['c'])}")

# ---------------- fermentation microbiota ----------------
ferment = []
for r in rd("M5", "ferment_microbiota.csv"):
    if r["fm_id"] in OV.get("drop_ferment", {}): continue
    lon, lat = num(r.get("lon")), num(r.get("lat"))
    lvl = (r.get("place_level") or "").strip().lower()
    named = "not named" not in (r.get("place_name_en", "") + r.get("place_name_zh", "")).lower() and lvl != "country"
    u = locate(lon, lat, "T", 2.0) if (lon is not None and named) else None
    ferment.append({"id": r["fm_id"], "food_en": r.get("food_en", ""), "food_zh": clean(r.get("food_zh", "")), "c": r.get("commodity_id", ""),
                    "stage": r.get("process_stage", ""), "mgroup": r.get("microbe_group", ""), "organism": r.get("organism", ""),
                    "en": r.get("place_name_en", ""), "zh": clean(r.get("place_name_zh", "")), "iso": r.get("country_iso3", ""),
                    "lon": lon, "lat": lat, "native": r.get("is_native_vs_starter", ""), "src_env": r.get("environment_source", ""),
                    "role_zh": clean(r.get("sensory_role_zh", "")), "role_en": r.get("sensory_role_en", ""), "cmpd": r.get("compound_formed", ""),
                    "cond": r.get("ambient_condition", ""), "ev": r.get("evidence", ""), "cite": r.get("citation", ""), "noloc": 0 if named else 1, "plvl": lvl,
                    "url": r.get("url", "") or (("https://doi.org/" + r["doi"]) if r.get("doi") else ""), "unit": u})
log(f"ferment rows {len(ferment)}; without a named locality {sum(1 for f in ferment if f['noloc'])}; located {sum(1 for f in ferment if f['unit'])}; foods {len({f['food_en'] for f in ferment})}; direct {sum(1 for f in ferment if f['ev'] == 'direct')}")

# ---------------- cases ----------------
cases = []
for r in rd("G", "cases.csv"):
    if r.get("verified", "").strip().lower() != "yes": continue
    y = yr_of(r.get("year")); lon, lat = num(r.get("lon")), num(r.get("lat")); cat = r.get("commodity_category", "")
    if y is None or r["case_id"] in OV.get("drop_cases", {}): continue
    realm = "M" if cat in AQUA else "T"
    u = locate(lon, lat, realm, 4.0 if realm == "M" else 1.5)
    s, cl = match_rules(r.get("commodity_en", ""), "", "", cat)
    cases.append({"id": r["case_id"], "year": y, "season": r.get("season_or_months", ""), "en": r.get("place_name_en", ""), "zh": clean(r.get("place_name_zh", "")), "iso": r.get("country_iso3", ""), "lon": lon, "lat": lat,
                  "c_en": r.get("commodity_en", ""), "c_zh": clean(r.get("commodity_zh", "")), "cat": cat, "drivers": [x.strip() for x in r.get("drivers", "").split(";") if x.strip()], "event": r.get("event_name", ""),
                  "trait": r.get("trait", ""), "dir": r.get("direction", ""), "metric": r.get("outcome_metric", ""), "value": r.get("outcome_value", ""), "unitv": r.get("outcome_unit", ""), "ref": r.get("reference_value", ""),
                  "sum_zh": clean(r.get("summary_zh", "")), "sum_en": r.get("summary_en", ""), "etype": r.get("evidence_type", ""), "url": r.get("url", ""), "unit": u, "rs": s, "rc": [] if s else cl})
for c in cases:
    o = OV.get("cases", {}).get(c["id"])
    if o:
        if "drop_driver" in o: c["drivers"] = [d for d in c["drivers"] if d != o["drop_driver"]]
        for k, v in o.items():
            if not k.startswith("_") and k != "drop_driver": c[k] = v
for c in cases:
    if c["id"] in POL: c["dir"] = POL[c["id"]]
log(f"cases {len(cases)}; located {sum(1 for c in cases if c['unit'])}; in state years {sum(1 for c in cases if Y0 <= c['year'] <= Y1)}")

# ---------------- sources ----------------
sources = []
LANE_USE = {"A": "空间底座 Spatial frame", "B1": "气候模态 Climate modes", "B2": "气候栅格 Gridded climate", "C": "事件 Events", "D": "静态基线 Static baseline", "E": "生物与生产 Organisms",
            "M1": "菌群默认设定 Microbial baseline", "M2": "菌群波动 Microbial fluctuation", "M3": "菌群事件 Microbial events", "M5": "发酵菌群 Fermentation microbiota"}
def src_rows(lane):
    if lane != "E": return rd(lane, "sources.csv")
    out = rd("E", "sources.csv")
    for fn in sorted(glob.glob(os.path.join(ST, "E2", "sources_*.csv"))):
        with open(fn, encoding="utf8", newline="") as f: out += list(csv.DictReader(f))
    return out
# base layers drawn on the page whose licence is not open: they still have to be credited
CREDIT = {"A-S002", "M1-S003", "D-S004", "B1-S015"}
for lane in LANE_USE:
    for r in src_rows(lane):
        if r.get("licence_tier") in ("open", "attribution") or r["source_id"] in CREDIT:
            sources.append({"id": r["source_id"], "title": r.get("title", ""), "org": r.get("organisation", ""), "url": r.get("url", ""), "licence": r.get("licence", ""), "tier": r["licence_tier"], "used": LANE_USE[lane]})
tiers = collections.Counter()
for lane in list(LANE_USE) + ["F1", "F2", "F3", "F4", "G", "M4"]:
    for r in rd(lane, "sources.csv"): tiers[(lane, r.get("licence_tier", ""))] += 1
log("licence tiers by lane:", {f"{k[0]}:{k[1]}": v for k, v in sorted(tiers.items())})

# ---------------- write ----------------
for u in U:
    if not u["base"]: u.pop("base")
    if not u.get("micev"): u.pop("micev", None)
    if not u["clim"]: u.pop("clim")
pkg = {"meta": {"version": "0.4", "built": datetime.date.today().isoformat(), "years": YEARS, "seasons": SEAS},
       "biomes": biomes, "units": U, "modes": {"meta": M_meta, "year": M_year, "monthly": M_monthly, "enso": enso, "flags": flags}, "atmo": atmo, "tele": tele,
       "events": events, "commodities": [c for c in coms], "places": places, "rules": rules, "rmap": rmap, "cases": cases, "sources": sources,
       "ferment": ferment}
if fire: pkg["fire"] = fire
pj = os.path.join(ROOT, "spec", "project_status.json")
if os.path.exists(pj): pkg["project"] = json.load(open(pj, encoding="utf8"))
with open(os.path.join(OUT, "console.json"), "w", encoding="utf8") as f: json.dump(pkg, f, ensure_ascii=False, separators=(",", ":"))
for fn in ("units.topojson", "land.topojson"):
    src = os.path.join(ST, "A", fn)
    if os.path.exists(src): shutil.copy(src, os.path.join(OUT, fn.replace(".topojson", ".json")))
    else: log(f"[missing] A/{fn}")
log("sizes:", {fn: round(os.path.getsize(os.path.join(OUT, fn)) / 1e6, 2) for fn in os.listdir(OUT)})
open(os.path.join(ROOT, "reports", "build_console.log"), "w", encoding="utf8").write("\n".join(LOG) + "\n")

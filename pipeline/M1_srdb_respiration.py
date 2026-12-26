#!/usr/bin/env python3
"""Lane M1: annual soil respiration per terrestrial ecoregion from the SRDB point database.

Input : raw/M/srdb-data.csv (Soil Respiration Database v5, Bond-Lamberty and Thomson)
        store/A/mask_0p25.npz, store/A/units.csv
Output: store/M1/part_soil_respiration.csv
        columns unit_id, var, value, unit, microbe_group, evidence, period, source_id, n_sites, notes
"""
import csv
import json
import math
import os
import sys

import numpy as np

ROOT = "/opt/eco"
OUT = os.path.join(ROOT, "store", "M1", "part_soil_respiration.csv")

# ---------- lane A frame ----------
mask = np.load(os.path.join(ROOT, "store", "A", "mask_0p25.npz"), allow_pickle=True)
t_index = mask["t_index"]
t_ids = [str(x) for x in mask["t_ids"]]
nlat, nlon = t_index.shape          # 720 x 1440
dlat = 180.0 / nlat
dlon = 360.0 / nlon


def cell(lat, lon):
    """Row/col of the 0.25 deg cell holding (lat, lon). Lat descends from +90."""
    if lon > 180:
        lon -= 360
    r = int((90.0 - lat) / dlat)
    c = int((lon + 180.0) / dlon)
    r = min(max(r, 0), nlat - 1)
    c = min(max(c, 0), nlon - 1)
    return r, c


units = {}
with open(os.path.join(ROOT, "store", "A", "units.csv"), newline="", encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        if row["realm_type"] == "T":
            units[row["unit_id"]] = row

# ---------- SRDB ----------
vals = {}           # unit_id -> list of Rs_annual
site_keys = {}      # unit_id -> set of (study, site) so n_sites is sites not records
eco_vals = {}       # unit_id -> list of (Rs_annual, Ecosystem_type)
kept = 0
skipped = {"no_rs": 0, "no_coord": 0, "dup": 0, "manip": 0, "qflag": 0, "ocean_cell": 0}

with open(os.path.join(ROOT, "raw", "M", "srdb-data.csv"), newline="", encoding="utf-8",
          errors="replace") as fh:
    for row in csv.DictReader(fh):
        rs = (row.get("Rs_annual") or "").strip()
        if not rs:
            skipped["no_rs"] += 1
            continue
        try:
            rsv = float(rs)
        except ValueError:
            skipped["no_rs"] += 1
            continue
        if not (0 < rsv < 5000):
            skipped["no_rs"] += 1
            continue
        if (row.get("Duplicate_record") or "").strip():
            skipped["dup"] += 1
            continue
        # SRDB quality flags (srdb-data_fields.txt field 6): Q0 default, Q01 estimated from
        # figure, Q02 from another study, Q03 estimated other, Q04 future data are all usable;
        # Q10 to Q14 mark potential, suspected or known problems, duplicates, inconsistency.
        # Bare "Q1" is not in the documented list, so it is dropped as ambiguous.
        qf = (row.get("Quality_flag") or "").strip().upper()
        parts = [p.strip() for p in qf.replace(";", ",").split(",") if p.strip()]
        if any(p in ("Q10", "Q11", "Q12", "Q13", "Q14", "Q1") for p in parts):
            skipped["qflag"] += 1
            continue
        man = (row.get("Manipulation") or "").strip().lower()
        if man and man not in ("none",):
            skipped["manip"] += 1
            continue
        try:
            lat = float(row["Latitude"])
            lon = float(row["Longitude"])
        except (TypeError, ValueError):
            skipped["no_coord"] += 1
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 360):
            skipped["no_coord"] += 1
            continue
        r, c = cell(lat, lon)
        idx = int(t_index[r, c])
        if idx < 0:
            # point fell on a cell the terrestrial mask does not claim (coast, lake);
            # look in a 3x3 neighbourhood before giving up
            found = -1
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr = min(max(r + dr, 0), nlat - 1)
                    cc = (c + dc) % nlon
                    if int(t_index[rr, cc]) >= 0:
                        found = int(t_index[rr, cc])
                        break
                if found >= 0:
                    break
            if found < 0:
                skipped["ocean_cell"] += 1
                continue
            idx = found
        uid = t_ids[idx]
        eco = (row.get("Ecosystem_type") or "").strip()
        vals.setdefault(uid, []).append(rsv)
        eco_vals.setdefault(uid, []).append((rsv, eco))
        site_keys.setdefault(uid, set()).add(
            (row.get("Study_number", ""), row.get("Site_name", ""), round(lat, 3), round(lon, 3))
        )
        kept += 1

# ---------- habitat-matched biome fallback ----------
# A RESOLVE polygon contains patches that are not the biome it is named after: a desert
# polygon holds parkland and irrigated farmland, a taiga polygon holds clear-cut grassland.
# Audit MICROBE2 showed that only 26 of the 105 records inside desert units are plots SRDB
# itself calls Desert, and that 32 are Forest, which pushed the desert fill to 555 g C m-2
# yr-1, above boreal forest. The fill pool is therefore restricted to records whose SRDB
# Ecosystem_type belongs to the target biome.
HABITAT = {
    "Tropical & Subtropical Moist Broadleaf Forests": {"Forest"},
    "Tropical & Subtropical Dry Broadleaf Forests": {"Forest"},
    "Tropical & Subtropical Coniferous Forests": {"Forest"},
    "Temperate Broadleaf & Mixed Forests": {"Forest"},
    "Temperate Conifer Forests": {"Forest"},
    "Boreal Forests/Taiga": {"Forest", "Peatland"},
    "Tropical & Subtropical Grasslands, Savannas & Shrublands": {"Grassland", "Savanna", "Shrubland"},
    "Temperate Grasslands, Savannas & Shrublands": {"Grassland", "Savanna", "Shrubland"},
    "Flooded Grasslands & Savannas": {"Grassland", "Savanna", "Wetland"},
    # alpine steppe, alpine shrubland, cold desert-steppe and alpine tundra are all natural
    # formations of the montane grassland biome
    "Montane Grasslands & Shrublands": {"Grassland", "Savanna", "Shrubland", "Desert", "Tundra"},
    # dwarf-shrub tundra and arctic mire are tundra; SRDB codes them Shrubland and Wetland
    "Tundra": {"Tundra", "Shrubland", "Peatland", "Wetland"},
    "Mediterranean Forests, Woodlands & Scrub": {"Forest", "Shrubland"},
    "Deserts & Xeric Shrublands": {"Desert", "Shrubland", "Grassland"},
    "Mangroves": {"Forest", "Wetland"},
    "Rock and ice": {"Bare", "Desert", "Tundra"},
}
MIN_FILL_N = 10

biome_all = {}        # biome -> every record inside units of that biome
biome_matched = {}    # biome -> records whose Ecosystem_type matches the biome
for uid, pairs in eco_vals.items():
    b = units[uid]["biome_name_en"]
    allowed = HABITAT.get(b, set())
    for rsv, eco in pairs:
        biome_all.setdefault(b, []).append(rsv)
        if eco in allowed:
            biome_matched.setdefault(b, []).append(rsv)

rows = []
for uid in sorted(units):
    b = units[uid]["biome_name_en"]
    if uid in vals:
        v = vals[uid]
        n = len(site_keys[uid])
        note = "mean of %d SRDB annual Rs records at %d distinct sites inside the unit" % (len(v), n)
        if n < 3:
            note += "; fewer than 3 sites, treat as indicative only"
        rows.append(dict(unit_id=uid, var="soil_respiration_ann",
                         value=round(sum(v) / len(v), 1), unit="g C m-2 yr-1",
                         microbe_group="soil_bacteria", evidence="direct",
                         period="1961-2024 field campaigns", source_id="M1-S001",
                         n_sites=n, fill_n="", notes=note))
    elif b in biome_matched and len(biome_matched[b]) >= MIN_FILL_N:
        v = biome_matched[b]
        rows.append(dict(unit_id=uid, var="soil_respiration_ann",
                         value=round(sum(v) / len(v), 1), unit="g C m-2 yr-1",
                         microbe_group="soil_bacteria", evidence="modelled",
                         period="1961-2024 field campaigns", source_id="M1-S001",
                         n_sites=0, fill_n=len(v),
                         notes=("no SRDB site inside the unit; biome mean for %s from %d records "
                                "whose SRDB ecosystem type (%s) matches the biome, out of %d "
                                "records inside the biome"
                                % (b, len(v), " or ".join(sorted(HABITAT.get(b, set()))),
                                   len(biome_all[b])))))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["unit_id", "var", "value", "unit", "microbe_group",
                                       "evidence", "period", "source_id", "n_sites", "fill_n",
                                       "notes"])
    w.writeheader()
    for r in rows:
        w.writerow(r)

direct = sum(1 for r in rows if r["evidence"] == "direct")
print("records kept           :", kept)
print("skipped                :", skipped)
print("units with own sites   :", direct, "of", len(units))
print("units with biome fill  :", len(rows) - direct)
print("rows written           :", len(rows), "->", OUT)
print()
print("%-58s %9s %5s %9s %5s" % ("biome", "all mean", "n", "matched", "n"))
for b in sorted(biome_all, key=lambda x: -sum(biome_all[x]) / len(biome_all[x])):
    va = biome_all[b]
    vm = biome_matched.get(b, [])
    mm = "%9.1f %5d" % (sum(vm) / len(vm), len(vm)) if vm else "%9s %5d" % ("none", 0)
    used = "used" if len(vm) >= MIN_FILL_N else "NO FILL"
    print("%-58s %9.1f %5d %s  %s" % (b, sum(va) / len(va), len(va), mm, used))
print()
print("biome means, old pool (g C m-2 yr-1), n records:")
biome_vals = biome_all
for b in sorted(biome_vals, key=lambda x: -sum(biome_vals[x]) / len(biome_vals[x])):
    v = biome_vals[b]
    print("  %-60s %7.1f  n=%d" % (b, sum(v) / len(v), len(v)))

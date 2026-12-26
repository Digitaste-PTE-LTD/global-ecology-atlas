#!/usr/bin/env python3
"""Lane M1: arbuscular and ectomycorrhizal fungal richness per terrestrial ecoregion.

Source: the training tables published in the SPUN richness_maps repository (MIT licence),
the observed rarefied richness behind Van Nuland et al. 2025 Nature 645:414-422. Values in
those files are natural logs of rarefied richness per sample, so the per-unit statistic here
is the back-transformed mean of the logs, i.e. a geometric mean.

Output: store/M1/part_spun_richness.csv
"""
import csv
import math
import os
import sys

import numpy as np

ROOT = "/opt/eco"
REPO = os.path.join(ROOT, "raw", "M1", "spun_richness_maps", "data")
OUT = os.path.join(ROOT, "store", "M1", "part_spun_richness.csv")

DATASETS = [
    ("20250115_arbuscular_mycorrhizal_richness_training_data.csv",
     "arbuscular_mycorrhizal_richness", "fungal_richness_am", "mycorrhizal_am",
     "rarefied virtual taxa per sample, geometric mean"),
    ("20250121_ectomycorrhizal_richness_training_data.csv",
     "ectomycorrhizal_richness", "fungal_richness_ecm", "mycorrhizal_ecm",
     "rarefied OTUs per sample, geometric mean"),
]

mask = np.load(os.path.join(ROOT, "store", "A", "mask_0p25.npz"), allow_pickle=True)
t_index = mask["t_index"]
t_ids = [str(x) for x in mask["t_ids"]]
nlat, nlon = t_index.shape
dlat, dlon = 180.0 / nlat, 360.0 / nlon


def unit_of(lat, lon):
    r = min(max(int((90.0 - lat) / dlat), 0), nlat - 1)
    c = min(max(int((lon + 180.0) / dlon), 0), nlon - 1)
    idx = int(t_index[r, c])
    if idx < 0:
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr = min(max(r + dr, 0), nlat - 1)
                cc = (c + dc) % nlon
                if int(t_index[rr, cc]) >= 0:
                    return t_ids[int(t_index[rr, cc])]
        return None
    return t_ids[idx]


units = {}
with open(os.path.join(ROOT, "store", "A", "units.csv"), newline="", encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        if row["realm_type"] == "T":
            units[row["unit_id"]] = row

rows_out = []
summary = []
for fname, col, var, group, unit_txt in DATASETS:
    path = os.path.join(REPO, fname)
    logs = {}      # unit -> list of log richness
    sites = {}     # unit -> set of coords
    # Biome pools are keyed by distinct coordinate, not by sample. Audit MICROBE2 showed that
    # 319 of the 663 tropical moist broadleaf AM samples, 48 percent, come from three adjacent
    # pixels on Hawai'i Island, so a sample mean let one well-sampled island set the value for
    # 171 units including the whole Amazon. The pool also now takes every sample that carries a
    # biome label, whether or not its coordinate lands on a terrestrial mask cell, because the
    # audit found a land-mask near miss had halved the tropical conifer EcM fill.
    biome_loc = {}     # biome_id -> {(lat, lon): [log richness]}
    n_read = n_drop = n_offmask_kept = 0
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh):
            try:
                v = float(row[col])
                lat = float(row["Pixel_Lat"])
                lon = float(row["Pixel_Long"])
            except (TypeError, ValueError, KeyError):
                n_drop += 1
                continue
            b = row.get("Resolve_Biome", "")
            if b:
                biome_loc.setdefault(b, {}).setdefault((round(lat, 3), round(lon, 3)), []).append(v)
            uid = unit_of(lat, lon)
            if uid is None:
                n_drop += 1
                if b:
                    n_offmask_kept += 1
                continue
            n_read += 1
            logs.setdefault(uid, []).append(v)
            sites.setdefault(uid, set()).add((round(lat, 3), round(lon, 3)))

    # one value per distinct location, then the geometric mean over locations
    biome_fill = {}
    for b, locs in biome_loc.items():
        per_loc = [sum(vs) / len(vs) for vs in locs.values()]
        biome_fill[b] = (math.exp(sum(per_loc) / len(per_loc)), len(per_loc),
                         sum(len(vs) for vs in locs.values()))
    n_direct = 0
    for uid in sorted(units):
        if uid in logs:
            v = logs[uid]
            n = len(sites[uid])
            note = ("geometric mean of %d sequenced samples at %d distinct locations inside the unit"
                    % (len(v), n))
            if n < 3:
                note += "; fewer than 3 locations, indicative only"
            rows_out.append(dict(unit_id=uid, var=var,
                                 value=round(math.exp(sum(v) / len(v)), 1), unit=unit_txt,
                                 microbe_group=group, evidence="direct",
                                 period="GlobalFungi samples to 2025", source_id="M1-S002",
                                 n_sites=n, fill_n="", notes=note))
            n_direct += 1
        else:
            b = units[uid]["biome_id"]
            if b in biome_fill and biome_fill[b][1] >= 10:
                val, n_loc, n_samp = biome_fill[b]
                rows_out.append(dict(unit_id=uid, var=var,
                                     value=round(val, 1), unit=unit_txt,
                                     microbe_group=group, evidence="modelled",
                                     period="GlobalFungi samples to 2025", source_id="M1-S002",
                                     n_sites=0, fill_n=n_loc,
                                     notes=("no sequenced sample inside the unit; geometric mean "
                                            "of the %s biome over %d distinct sampling locations "
                                            "(%d samples, replicates at one location averaged "
                                            "first)"
                                            % (units[uid]["biome_name_en"], n_loc, n_samp))))
    summary.append((var, n_read, n_drop, n_direct,
                    sum(1 for r in rows_out if r["var"] == var)))
    print("%s: %d samples placed, %d dropped (%d of them kept in the biome pool), "
          "%d units with own samples" % (var, n_read, n_drop, n_offmask_kept, n_direct))
    print("   biome geometric means over distinct locations:")
    for b in sorted(biome_fill, key=lambda x: int(x)):
        val, n_loc, n_samp = biome_fill[b]
        name = next((u["biome_name_en"] for u in units.values() if u["biome_id"] == b), b)
        used = "used" if n_loc >= 10 else "NO FILL"
        print("     %2s %-56s %7.1f  locations=%4d samples=%5d  %s"
              % (b, name, val, n_loc, n_samp, used))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["unit_id", "var", "value", "unit", "microbe_group",
                                       "evidence", "period", "source_id", "n_sites", "fill_n",
                                       "notes"])
    w.writeheader()
    for r in rows_out:
        w.writerow(r)
print("rows written:", len(rows_out), "->", OUT)
for s in summary:
    print("  var %s total rows %d" % (s[0], s[4]))

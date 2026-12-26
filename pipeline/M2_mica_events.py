#!/usr/bin/env python3
"""Lane M2: sanity checks of the MICA index against droughts that are known
to have happened, read straight out of store/M2/state_microbe_season_land.csv.

Each check asks only whether the index moves in the direction the event
implies. A drought makes the moisture term fall; a hot dry summer therefore
lowers MICA even though the Q10 term rises.
"""
import csv
import os

ROOT = "/opt/eco"

CASES = [
    ("T686", "Western European broadleaf forests", 2003, "JJA",
     "2003 western European heat and drought"),
    ("T654", "Central European mixed forests", 2003, "JJA",
     "2003 western European heat and drought"),
    ("T679", "Sarmatic mixed forests", 2010, "JJA",
     "2010 western Russian heat and drought"),
    ("T661", "East European forest steppe", 2010, "JJA",
     "2010 western Russian heat and drought"),
    ("T219", "Borneo lowland rain forests", 2016, "MAM",
     "2015-16 El Nino drought in maritime southeast Asia"),
    ("T278", "Sumatran lowland rain forests", 2016, "MAM",
     "2015-16 El Nino drought in maritime southeast Asia"),
    ("T686", "Western European broadleaf forests", 2022, "JJA",
     "2022 western European drought"),
]


def main():
    want = {(u, y, s) for u, _, y, s, _ in CASES}
    pools = {(u, s) for u, _, _, s, _ in CASES}
    got = {}
    rank_pool = {}
    with open(os.path.join(ROOT, "store", "M2",
                           "state_microbe_season_land.csv"),
              encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["var"] != "mica":
                continue
            k = (r["unit_id"], int(r["year"]), r["season"])
            if k in want:
                got[k] = r
            key = (r["unit_id"], r["season"])
            if key in pools:
                rank_pool.setdefault(key, {})[int(r["year"])] = (
                    float(r["z"]) if r["z"] else None)

    rows = []
    for uid, name, year, season, label in CASES:
        r = got.get((uid, year, season))
        if not r or not r["z"]:
            continue
        z = float(r["z"])
        pool = [(y, zz) for y, zz in
                rank_pool.get((uid, season), {}).items()
                if zz is not None]
        pool.sort(key=lambda t: t[1])
        rank = [y for y, _ in pool].index(year) + 1 if pool else ""
        rows.append({
            "check": "mica_z_%s_%d_%s" % (uid, year, season),
            "against": "%s, %s" % (name, label),
            "value": round(z, 3), "n": len(pool),
            "notes": ("soil microbial activity z-score; rank %s of %d, "
                      "1 = the lowest %s on record for this unit. A drought "
                      "should give a negative z because the moisture term "
                      "falls faster than the Q10 term rises."
                      % (rank, len(pool), season)),
        })
    with open(os.path.join(ROOT, "store", "M2", "validation_events.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["check", "against", "value", "n",
                                           "notes"])
        w.writeheader()
        for row in rows:
            w.writerow(row)
    for row in rows:
        print(row["check"], row["value"], "|", row["notes"][:70])


if __name__ == "__main__":
    main()

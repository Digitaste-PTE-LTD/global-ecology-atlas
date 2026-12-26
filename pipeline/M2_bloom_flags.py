#!/usr/bin/env python3
"""Lane M2: describe which marine units have their climatological chlorophyll
maximum in their own winter, and say which of those are suspect.

A winter maximum is not by itself wrong. In the Mediterranean and in the
subtropical gyres winter is when stratification breaks down and nutrients
reach the surface, so the real maximum is in December to February north of
the equator and June to August south of it; summer there is nutrient starved.
Those units are correct as they stand.

The suspect case is the shallow turbid shelf. The North Sea comes out with its
maximum in January, 1.93 mg m-3 against 1.09 in April, which is not a bloom:
in optically complex Case 2 water the ocean-colour algorithm reads resuspended
sediment and coloured dissolved organic matter as chlorophyll, and winter is
when resuspension is strongest and clear-sky retrievals fewest. The deeper
Celtic Seas next door peak in May, as they should.

So the flag combines the two: a winter maximum in a unit that lane D records
as mostly shelf, shallower than 200 m, is marked suspect. For those the level
is probably biased high and bloom_month should not be used. Anomalies and
z-scores are less affected, because each is taken against that unit's own
normal for the same month.
"""
import csv
import os

ROOT = "/opt/eco"
OUT = os.path.join(ROOT, "store", "M2")


def main():
    lat = {}
    name = {}
    with open(os.path.join(ROOT, "store", "A", "units.csv"),
              encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["unit_id"].startswith("M"):
                try:
                    lat[r["unit_id"]] = float(r["centroid_lat"])
                except (ValueError, KeyError):
                    pass
                name[r["unit_id"]] = r["name_en"]

    shelf = {}
    depth = {}
    try:
        with open(os.path.join(ROOT, "store", "D", "baseline_unit.csv"),
                  encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if not r["unit_id"].startswith("M"):
                    continue
                try:
                    if r["var"] == "shelf_share":
                        shelf[r["unit_id"]] = float(r["value"])
                    elif r["var"] == "depth_mean":
                        depth[r["unit_id"]] = float(r["value"])
                except ValueError:
                    pass
    except FileNotFoundError:
        pass

    bloom = {}
    with open(os.path.join(OUT, "baseline_microbe_chl.csv"),
              encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["var"] == "bloom_month":
                bloom[r["unit_id"]] = int(float(r["value"]))

    rows = []
    for uid, bm in sorted(bloom.items()):
        la = lat.get(uid)
        if la is None:
            continue
        winter = ((la >= 25 and bm in (11, 12, 1, 2)) or
                  (la <= -25 and bm in (5, 6, 7, 8)))
        sh = shelf.get(uid)
        dp = depth.get(uid)
        shallow = ((sh is not None and sh >= 0.5) or
                   (dp is not None and dp <= 200))
        if not winter:
            flag, why = "no", "maximum falls in the lit half of the year"
        elif shallow:
            flag, why = ("yes", "winter maximum on a mostly shelf unit, "
                         "probably sediment and CDOM read as chlorophyll")
        else:
            flag, why = ("no", "winter maximum in deep water, which is the "
                         "real winter mixing regime of the Mediterranean and "
                         "the subtropical gyres")
        rows.append({"unit_id": uid, "name_en": name.get(uid, ""),
                     "centroid_lat": round(la, 3), "bloom_month": bm,
                     "shelf_share": "" if sh is None else round(sh, 3),
                     "depth_mean": "" if dp is None else round(dp, 1),
                     "winter_max": "yes" if winter else "no",
                     "winter_max_suspect": flag, "notes": why})

    with open(os.path.join(OUT, "chl_bloom_flags.csv"), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["unit_id", "name_en",
                                           "centroid_lat", "bloom_month",
                                           "shelf_share", "depth_mean",
                                           "winter_max", "winter_max_suspect",
                                           "notes"],
                           quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    n = len(rows)
    bad = sum(1 for r in rows if r["winter_max_suspect"] == "yes")
    winter_n = sum(1 for r in rows if r["winter_max"] == "yes")
    extra = [{
        "check": "marine_units_with_winter_chlorophyll_maximum",
        "against": "bloom_month in store/M2/baseline_microbe.csv",
        "value": round(winter_n / max(n, 1), 4), "n": n,
        "notes": ("units outside 25 degrees of the equator whose maximum "
                  "falls in their own winter; in the Mediterranean and the "
                  "subtropical gyres that is the real winter mixing regime, "
                  "not an error"),
    }, {
        "check": "marine_units_with_suspect_bloom_month",
        "against": "bloom_month in store/M2/baseline_microbe.csv",
        "value": round(bad / max(n, 1), 4), "n": n,
        "notes": ("winter maximum on a unit lane D records as mostly shelf or "
                  "shallower than 200 m, where sediment and CDOM are read as "
                  "chlorophyll; bloom_month for these should not be used. "
                  "Listed per unit in store/M2/chl_bloom_flags.csv"),
    }]
    with open(os.path.join(OUT, "validation_bloomflag.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["check", "against", "value", "n",
                                           "notes"])
        w.writeheader()
        for r in extra:
            w.writerow(r)
    print("units %d, winter-max suspect %d (%.1f%%)"
          % (n, bad, 100 * bad / max(n, 1)))
    for r in rows:
        if r["winter_max_suspect"] == "yes":
            print("  %s %s lat %.1f month %d"
                  % (r["unit_id"], r["name_en"][:34], r["centroid_lat"],
                     r["bloom_month"]))


if __name__ == "__main__":
    main()

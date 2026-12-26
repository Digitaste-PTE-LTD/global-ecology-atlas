#!/usr/bin/env python3
"""Lane M2 validation: correlate the MICA index against measured annual soil
respiration (Rs_annual) in the Soil Respiration Database (SRDB v5).

Only unmanipulated records (Manipulation == 'None') with coordinates and a
positive Rs_annual are used. Each record is placed in a terrestrial ecoregion
unit through lane A's 0.5 degree mask, then matched to MICA for the study's
mid-year (annual season) when that year is inside 1982-2026, otherwise to the
unit's 1991-2020 mean MICA.
"""
import csv
import math
import os

import numpy as np

ROOT = "/opt/eco"
WORK = os.path.join(ROOT, "raw", "M2", "work")


def pearson(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) < 3:
        return float("nan")
    xm = x - x.mean()
    ym = y - y.mean()
    d = math.sqrt((xm ** 2).sum() * (ym ** 2).sum())
    return float((xm * ym).sum() / d) if d > 0 else float("nan")


def spearman(x, y):
    def rank(a):
        a = np.asarray(a, float)
        order = a.argsort()
        r = np.empty(len(a), float)
        r[order] = np.arange(len(a), dtype=float)
        # average ties
        s = a[order]
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and s[j + 1] == s[i]:
                j += 1
            if j > i:
                r[order[i:j + 1]] = (i + j) / 2.0
            i = j + 1
        return r
    return pearson(rank(x), rank(y))


def p_two_sided(r, n):
    """Approximate p value for a Pearson r with n pairs, via the t statistic."""
    if n < 4 or not np.isfinite(r) or abs(r) >= 1:
        return float("nan")
    t = r * math.sqrt((n - 2) / (1 - r * r))
    # Normal approximation is adequate at these sample sizes
    z = abs(t)
    # erfc underflows to 0 at large z; floor it so the table does not claim a
    # p of exactly zero
    return max(float(math.erfc(z / math.sqrt(2))), 1e-16)


def _fmt(value):
    if value is None:
        return ""
    v = float(value)
    if not np.isfinite(v):
        return ""
    if v != 0 and abs(v) < 1e-4:
        return "%.0e" % v
    return round(v, 4)


def main():
    mz = np.load(os.path.join(ROOT, "store", "A", "mask_0p5.npz"),
                 allow_pickle=True)
    tidx = mz["t_index"]
    t_ids = list(mz["t_ids"])
    id_of = {uid: i for i, uid in enumerate(t_ids)}

    mm = np.load(os.path.join(WORK, "mica_monthly.npz"), allow_pickle=True)
    unit_ids = list(mm["unit_ids"])
    ym = mm["ym"]
    MICA = mm["MICA"]
    W = mm["W"]
    uidx = {u: i for i, u in enumerate(unit_ids)}

    years = sorted(set(int(y) for y in ym[:, 0]))
    ann = {}
    ann_w = {}
    for y in years:
        cols = np.where(ym[:, 0] == y)[0]
        if len(cols) < 12:
            continue
        with np.errstate(invalid="ignore"):
            ann[y] = np.nanmean(MICA[:, cols], axis=1)
            ann_w[y] = np.nanmean(W[:, cols], axis=1)
    base = [y for y in ann if 1991 <= y <= 2020]
    unit_mean = np.nanmean(np.vstack([ann[y] for y in base]), axis=0)

    recs = []
    skipped = {"no_coord": 0, "manip": 0, "no_rs": 0, "no_unit": 0,
               "no_mica": 0}
    with open(os.path.join(ROOT, "raw", "M", "srdb-data.csv"),
              encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            if r.get("Manipulation", "") != "None":
                skipped["manip"] += 1
                continue
            try:
                rs = float(r["Rs_annual"])
            except (ValueError, KeyError, TypeError):
                skipped["no_rs"] += 1
                continue
            if not (0 < rs < 10000):
                skipped["no_rs"] += 1
                continue
            try:
                lat = float(r["Latitude"])
                lon = float(r["Longitude"])
            except (ValueError, TypeError):
                skipped["no_coord"] += 1
                continue
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                skipped["no_coord"] += 1
                continue
            row = int((90.0 - lat) / 0.5)
            col = int((lon + 180.0) / 0.5)
            row = min(max(row, 0), tidx.shape[0] - 1)
            col = min(max(col, 0), tidx.shape[1] - 1)
            ui = int(tidx[row, col])
            if ui < 0:
                skipped["no_unit"] += 1
                continue
            uid = t_ids[ui]
            if uid not in uidx:
                skipped["no_unit"] += 1
                continue
            k = uidx[uid]
            try:
                my = int(float(r["Study_midyear"]))
            except (ValueError, TypeError):
                my = None
            matched_year = None
            if my is not None and my in ann and np.isfinite(ann[my][k]):
                mv = float(ann[my][k])
                wv = float(ann_w[my][k])
                matched_year = my
            elif np.isfinite(unit_mean[k]):
                mv = float(unit_mean[k])
                wv = float("nan")
            else:
                skipped["no_mica"] += 1
                continue
            recs.append({
                "unit_id": uid, "lat": lat, "lon": lon, "rs": rs,
                "mica": mv, "sm": wv, "year": matched_year,
                "biome": r.get("Biome", ""), "eco": r.get("Ecosystem_type", ""),
                "mat": r.get("MAT", ""), "map": r.get("MAP", ""),
                "site": r.get("Site_name", ""),
            })

    print("records used %d" % len(recs))
    print("skipped %s" % skipped)

    out = []

    def add(check, against, value, n, notes):
        out.append({"check": check, "against": against,
                    "value": _fmt(value),
                    "n": n, "notes": notes})

    rs = np.array([r["rs"] for r in recs])
    mica = np.array([r["mica"] for r in recs])
    add("pearson_r_mica_vs_rs_annual", "SRDB v5 Rs_annual, record level",
        pearson(mica, rs), len(recs),
        "unmanipulated records only; MICA at study mid-year where known, "
        "else unit 1991-2020 mean")
    add("spearman_rho_mica_vs_rs_annual", "SRDB v5 Rs_annual, record level",
        spearman(mica, rs), len(recs), "rank correlation, same pairs")
    add("p_value_pearson_record_level", "SRDB v5 Rs_annual, record level",
        p_two_sided(pearson(mica, rs), len(recs)), len(recs),
        "two sided, normal approximation to the t statistic; the true "
        "value underflows, so this is a floor, read it as p below 1e-16")

    with_year = [r for r in recs if r["year"] is not None]
    if with_year:
        a = np.array([r["mica"] for r in with_year])
        b = np.array([r["rs"] for r in with_year])
        add("pearson_r_mica_vs_rs_year_matched", "SRDB v5 Rs_annual",
            pearson(a, b), len(with_year),
            "subset whose study mid-year falls in 1982-2026, MICA of that year")

    # unit level: mean Rs per unit against mean MICA per unit
    byu = {}
    for r in recs:
        byu.setdefault(r["unit_id"], []).append(r)
    ua, ub = [], []
    for uid, rr in byu.items():
        ua.append(np.mean([x["mica"] for x in rr]))
        ub.append(np.mean([x["rs"] for x in rr]))
    add("pearson_r_mica_vs_rs_unit_level", "SRDB v5 Rs_annual, unit means",
        pearson(ua, ub), len(ua),
        "one pair per ecoregion unit, removes pseudo-replication from "
        "repeat-measured sites")
    add("spearman_rho_mica_vs_rs_unit_level", "SRDB v5 Rs_annual, unit means",
        spearman(ua, ub), len(ua), "rank correlation of the unit means")
    add("p_value_pearson_unit_level", "SRDB v5 Rs_annual, unit means",
        p_two_sided(pearson(ua, ub), len(ua)), len(ua),
        "two sided, normal approximation; floored at 1e-16, read it as "
        "p below 1e-16")

    # how much of Rs does MAT alone explain, for comparison
    mat = [(float(r["mat"]), r["rs"]) for r in recs
           if r["mat"] not in ("", "NA") and _isnum(r["mat"])]
    if len(mat) > 10:
        add("pearson_r_mat_vs_rs_annual", "SRDB v5 Rs_annual vs SRDB MAT",
            pearson([m for m, _ in mat], [s for _, s in mat]), len(mat),
            "reference comparison: site mean annual temperature as reported "
            "by SRDB, same record filter")

    os.makedirs(os.path.join(ROOT, "store", "M2"), exist_ok=True)
    with open(os.path.join(ROOT, "store", "M2", "validation_srdb.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["check", "against", "value", "n",
                                           "notes"], quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for row in out:
            w.writerow(row)
    for row in out:
        print(row["check"], row["value"], "n=", row["n"])

    # save the matched pairs so the report can be checked
    with open(os.path.join(WORK, "srdb_pairs.csv"), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["unit_id", "lat", "lon", "rs",
                                           "mica", "sm", "year", "biome",
                                           "eco", "mat", "map", "site"])
        w.writeheader()
        for r in recs:
            w.writerow(r)


def _isnum(s):
    try:
        float(s)
        return True
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":
    main()

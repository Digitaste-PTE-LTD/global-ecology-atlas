#!/usr/bin/env python3
"""Lane M2: compare the delivered MICA index with the index exactly as
SPEC_M section 3 writes it.

SPEC_M puts w_min at the 15th percentile of each unit's own 1991-2020 monthly
soil moisture and lets the moisture term reach zero. One month in seven then
lands on an exact zero, and in a seasonal unit those months fall in the same
season, so several years tie at the same floor and the dry season loses its
ranking. It was decided on 2026-12-25 that the console uses w_min at
the 2nd percentile with the moisture term floored at 0.05; the SPEC version
stays in the table as mica_spec. This writes the numbers behind that decision.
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
    xm, ym = x - x.mean(), y - y.mean()
    d = math.sqrt((xm ** 2).sum() * (ym ** 2).sum())
    return float((xm * ym).sum() / d) if d > 0 else float("nan")


def main():
    mm = np.load(os.path.join(WORK, "mica_monthly.npz"), allow_pickle=True)
    unit_ids = list(mm["unit_ids"])
    ym, MICA, SPEC = mm["ym"], mm["MICA"], mm["MICA_SPEC"]
    yrs = ym[:, 0]
    rows = []

    def add(check, against, value, n, notes):
        rows.append({"check": check, "against": against,
                     "value": round(float(value), 4), "n": int(n),
                     "notes": notes})

    fin_s = np.isfinite(SPEC)
    fin_m = np.isfinite(MICA)
    add("mica_spec_monthly_share_exactly_zero",
        "mica_spec, the index as SPEC_M section 3 writes it",
        (fin_s & (SPEC == 0)).sum() / max(fin_s.sum(), 1), int(fin_s.sum()),
        "share of unit-months on an exact zero, where the index carries no "
        "information about how dry the month was; this is why the console "
        "does not use mica_spec")
    add("mica_delivered_monthly_share_exactly_zero",
        "mica, the index the console uses",
        (fin_m & (MICA == 0)).sum() / max(fin_m.sum(), 1), int(fin_m.sum()),
        "the remaining zeros are months below -2 degC, where SPEC_M sets the "
        "Q10 term to zero; that floor is physical, frozen ground, not an "
        "artefact of the moisture term")

    # how many units lose the ranking of a season under each definition
    flags = list(csv.DictReader(
        open(os.path.join(ROOT, "store", "M2", "mica_floor_flags.csv"),
             encoding="utf-8")))
    for season in ("JJA", "DJF"):
        sub = [r for r in flags if r["season"] == season]
        if not sub:
            continue
        add("units_with_%s_flattened_in_mica_spec" % season,
            "terrestrial units with a %s series in mica_spec" % season,
            sum(1 for r in sub if r["flattened_in_spec"] == "yes") / len(sub),
            len(sub),
            "share of units where more than three %s months in ten sit on the "
            "zero floor under the SPEC definition, so the console would have "
            "to grey that season out; per unit in "
            "store/M2/mica_floor_flags.csv" % season)
    jjadjf = {r["unit_id"] for r in flags
              if r["season"] in ("JJA", "DJF") and r["flattened_in_spec"] == "yes"}
    allu = {r["unit_id"] for r in flags}
    add("units_with_jja_or_djf_flattened_in_mica_spec",
        "all terrestrial units with a MICA series",
        len(jjadjf) / max(len(allu), 1), len(allu),
        "units that would need greying out in at least one of the two solstice "
        "seasons under the SPEC definition; the delivered index removes this")

    # both indices against the same soil respiration records
    def annual(M):
        out = {}
        for y in sorted(set(int(a) for a in yrs)):
            cols = np.where(yrs == y)[0]
            if len(cols) < 12:
                continue
            with np.errstate(invalid="ignore"):
                out[y] = np.nanmean(M[:, cols], axis=1)
        return out

    aM, aS = annual(MICA), annual(SPEC)
    byear = [y for y in aM if 1991 <= y <= 2020]
    mM = np.nanmean(np.vstack([aM[y] for y in byear]), axis=0)
    mS = np.nanmean(np.vstack([aS[y] for y in byear]), axis=0)
    uix = {u: i for i, u in enumerate(unit_ids)}
    a_m, a_s, b = [], [], []
    with open(os.path.join(WORK, "srdb_pairs.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            k = uix.get(r["unit_id"])
            if k is None:
                continue
            y = r["year"]
            if y and y != "None" and int(y) in aM and np.isfinite(aM[int(y)][k]):
                vm, vs = aM[int(y)][k], aS[int(y)][k]
            else:
                vm, vs = mM[k], mS[k]
            if np.isfinite(vm) and np.isfinite(vs):
                a_m.append(float(vm))
                a_s.append(float(vs))
                b.append(float(r["rs"]))
    add("pearson_r_mica_delivered_vs_rs_annual",
        "SRDB v5 Rs_annual, same records as mica_spec",
        pearson(a_m, b), len(b),
        "the index the console uses, w_min at the 2nd percentile and the "
        "moisture term floored at 0.05")
    add("pearson_r_mica_spec_vs_rs_annual",
        "SRDB v5 Rs_annual, same records as the delivered index",
        pearson(a_s, b), len(b),
        "the index exactly as SPEC_M section 3 writes it, delivered as "
        "var mica_spec")

    with open(os.path.join(ROOT, "store", "M2", "validation_floor.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["check", "against", "value", "n",
                                           "notes"])
        w.writeheader()
        for row in rows:
            w.writerow(row)
    for row in rows:
        print(row["check"], row["value"], "n=", row["n"])


if __name__ == "__main__":
    main()

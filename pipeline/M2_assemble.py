#!/usr/bin/env python3
"""Lane M2: merge the partial tables into the four deliverables and add the
coverage rows to validation.csv."""
import csv
import glob
import os

import numpy as np

ROOT = "/opt/eco"
OUT = os.path.join(ROOT, "store", "M2")

STATE_COLS = ["unit_id", "year", "season", "var", "value", "anom", "z",
              "evidence", "source_id"]
CLIM_COLS = ["unit_id", "month", "var", "value", "base_period", "source_id"]
BASE_COLS = ["unit_id", "var", "value", "unit", "microbe_group", "evidence",
             "period", "source_id"]
VAL_COLS = ["check", "against", "value", "n", "notes"]
# bloom_month, chl_seasonal_amp, mic_activity_mean, mic_season_amp are this
# lane's four baseline variables; chl_mean belongs to lane D, so it is left out
# here and can be read from clim_microbe_month.csv instead.
BASE_KEEP = {"bloom_month", "chl_seasonal_amp", "mic_activity_mean",
             "mic_season_amp"}


def merge(parts, cols, out_name, keep_var=None):
    n = 0
    with open(os.path.join(OUT, out_name), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for p in parts:
            path = os.path.join(OUT, p)
            if not os.path.exists(path):
                print("  missing part %s" % p)
                continue
            with open(path, encoding="utf-8") as src:
                for r in csv.DictReader(src):
                    if keep_var and r.get("var") not in keep_var:
                        continue
                    w.writerow({c: r.get(c, "") for c in cols})
                    n += 1
    print("%s rows=%d" % (out_name, n))
    return n


def coverage_rows():
    mz = np.load(os.path.join(ROOT, "store", "A", "mask_0p5.npz"),
                 allow_pickle=True)
    n_t = len(mz["t_ids"])
    n_m = len(mz["m_ids"])
    seen = {}
    years = {}
    seasons = {}
    with open(os.path.join(OUT, "state_microbe_season.csv"),
              encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v = r["var"]
            seen.setdefault(v, set()).add(r["unit_id"])
            years.setdefault(v, set()).add(int(r["year"]))
            seasons.setdefault(v, set()).add(r["season"])
    rows = []
    for v, total, what in (("mica", n_t, "terrestrial"),
                           ("sm", n_t, "terrestrial"),
                           ("chl", n_m, "marine")):
        u = seen.get(v, set())
        y = years.get(v, set())
        rows.append({
            "check": "coverage_units_with_%s" % v,
            "against": "all %d %s units in store/A/mask_0p5.npz"
                       % (total, what),
            "value": round(len(u) / total, 4), "n": len(u),
            "notes": ("years %s to %s, seasons %s"
                      % (min(y) if y else "", max(y) if y else "",
                         " ".join(sorted(seasons.get(v, [])))))})
    return rows


def main():
    merge(["state_microbe_season_land.csv", "state_microbe_season_chl.csv"],
          STATE_COLS, "state_microbe_season.csv")
    merge(["clim_microbe_month_land.csv", "clim_microbe_month_chl.csv"],
          CLIM_COLS, "clim_microbe_month.csv")
    merge(["baseline_microbe_land.csv", "baseline_microbe_chl.csv"],
          BASE_COLS, "baseline_microbe.csv", keep_var=BASE_KEEP)

    rows = []
    for p in sorted(glob.glob(os.path.join(OUT, "validation_*.csv"))):
        with open(p, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                rows.append({c: r.get(c, "") for c in VAL_COLS})
    rows = coverage_rows() + rows
    with open(os.path.join(OUT, "validation.csv"), "w", encoding="utf-8",
              newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=VAL_COLS, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print("validation.csv rows=%d" % len(rows))


if __name__ == "__main__":
    main()

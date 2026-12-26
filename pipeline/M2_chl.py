#!/usr/bin/env python3
"""Lane M2 part 2: ESA OC CCI monthly chlorophyll aggregated to MEOW marine
ecoregion units, 1997-09 to 2026-09.

Chlorophyll is log-normally distributed, so every average is taken on log10
values. Reported `value` is the back-transformed geometric mean in mg m-3;
`anom` is in log10 units (dex) relative to the unit's own monthly normals;
`z` is that anomaly divided by the interannual standard deviation of the
season's mean log10 anomaly over the baseline.

Baseline is 1998-2020, not 1991-2020: the record starts in September 1997.

A three-month season needs at least two valid months, otherwise it is left
empty (high latitudes have no winter retrievals). The annual season needs at
least six, and because its anomaly is built from month-specific normals it is
not biased by which months a given year happens to have.
"""
import csv
import datetime
import glob
import math
import os
import re
import sys

import numpy as np

ROOT = "/opt/eco"
OUTDIR = os.path.join(ROOT, "store", "M2")
WORK = os.path.join(ROOT, "raw", "M2", "work")
CHLDIR = os.path.join(ROOT, "raw", "M2", "chl")
SRC = "M2-S002"
EPOCH = datetime.datetime(1970, 1, 1)
BASE0, BASE1 = 1998, 2020
SEASONS = {"DJF": [12, 1, 2], "MAM": [3, 4, 5], "JJA": [6, 7, 8],
           "SON": [9, 10, 11]}


def build_monthly():
    """Unit geometric-mean log10 chlorophyll, keyed (year, month)."""
    cache = os.path.join(WORK, "chl_monthly.npz")
    old = None
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        old = (z["unit_ids"], z["ym"], z["L"], z["ncell"])
        if "--update" not in sys.argv:
            return old

    import netCDF4 as nc

    mz = np.load(os.path.join(ROOT, "store", "A", "mask_0p5.npz"),
                 allow_pickle=True)
    midx = mz["m_index"].astype(np.int32)
    m_ids = mz["m_ids"]
    n_units = len(m_ids)

    files = sorted(glob.glob(os.path.join(CHLDIR, "chl_*.nc")))
    if not files:
        raise SystemExit("no chlorophyll files in %s" % CHLDIR)

    # grid mapping, taken from the first file and reused
    d0 = nc.Dataset(files[-1])
    lat = np.asarray(d0.variables["latitude"][:], dtype=np.float64)
    lon = np.asarray(d0.variables["longitude"][:], dtype=np.float64)
    d0.close()
    lon180 = np.where(lon > 180.0, lon - 360.0, lon)
    rows = np.clip(((90.0 - lat) / 0.5).astype(int), 0, midx.shape[0] - 1)
    cols = np.clip(((lon180 + 180.0) / 0.5).astype(int), 0, midx.shape[1] - 1)
    cell = midx[np.ix_(rows, cols)].ravel()          # unit index per sample
    keep = cell >= 0
    lab = cell[keep]

    recs = []
    for path in files:
        year = int(re.search(r"chl_(\d{4})\.nc", path).group(1))
        d = nc.Dataset(path)
        tv = np.asarray(d.variables["time"][:], dtype=np.float64)
        chl = d.variables["chlor_a"]
        nmon = chl.shape[0]
        for k in range(nmon):
            # month from the time value, seconds since 1970
            t = EPOCH + datetime.timedelta(seconds=float(tv[k]))
            a = np.asarray(chl[k, :, :], dtype=np.float32).ravel()[keep]
            a = np.where(np.isfinite(a) & (a > 0), a, np.nan)
            l = np.log10(a, out=np.full_like(a, np.nan), where=np.isfinite(a))
            ok = np.isfinite(l)
            s = np.bincount(lab[ok], weights=l[ok].astype(np.float64),
                            minlength=n_units)
            n = np.bincount(lab[ok], minlength=n_units)
            with np.errstate(invalid="ignore", divide="ignore"):
                mean = np.where(n > 0, s / np.maximum(n, 1), np.nan)
            recs.append((t.year, t.month, mean.astype(np.float32),
                         n.astype(np.int32)))
        d.close()
        print("  read %d (%d months)" % (year, nmon), flush=True)

    if old is not None:      # --update: freshly read months replace cached ones, the rest is kept
        assert list(old[0]) == list(m_ids)
        new = {(r[0], r[1]) for r in recs}
        recs += [(int(y), int(m), old[2][:, j], old[3][:, j]) for j, (y, m) in enumerate(old[1]) if (int(y), int(m)) not in new]
    recs.sort(key=lambda r: (r[0], r[1]))
    ym = np.array([[r[0], r[1]] for r in recs], dtype=np.int32)
    L = np.vstack([r[2] for r in recs]).T.astype(np.float32)
    ncell = np.vstack([r[3] for r in recs]).T.astype(np.int32)
    os.makedirs(WORK, exist_ok=True)
    np.savez_compressed(cache, unit_ids=m_ids, ym=ym, L=L, ncell=ncell)
    return m_ids, ym, L, ncell


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    unit_ids, ym, L, ncell = build_monthly()
    n_units = len(unit_ids)
    print("marine units %d, months %d" % (n_units, len(ym)), flush=True)

    yrs = ym[:, 0]
    mon = ym[:, 1]
    base = (yrs >= BASE0) & (yrs <= BASE1)

    # month-specific normals on log10, 1998-2020
    C = np.full((n_units, 12), np.nan, dtype=np.float32)
    for m in range(1, 13):
        cols = np.where(base & (mon == m))[0]
        if not len(cols):
            continue
        with np.errstate(invalid="ignore"):
            cm = np.nanmean(L[:, cols], axis=1)
        n = np.isfinite(L[:, cols]).sum(axis=1)
        C[:, m - 1] = np.where(n >= 10, cm, np.nan)

    dL = np.full_like(L, np.nan)
    for j in range(L.shape[1]):
        dL[:, j] = L[:, j] - C[:, mon[j] - 1]

    years = np.arange(1998, int(yrs.max()) + 1)
    rows = []
    for season, months in list(SEASONS.items()) + [("ANN", list(range(1, 13)))]:
        need = 6 if season == "ANN" else 2
        val = np.full((n_units, len(years)), np.nan, dtype=np.float32)
        ano = np.full((n_units, len(years)), np.nan, dtype=np.float32)
        for k, y in enumerate(years):
            cols = []
            for m in months:
                yy = y - 1 if (season == "DJF" and m == 12) else y
                w = np.where((yrs == yy) & (mon == m))[0]
                if w.size:
                    cols.append(w[0])
            if not cols:
                continue
            bl = L[:, cols]
            ba = dL[:, cols]
            n = np.isfinite(bl).sum(axis=1)
            na = np.isfinite(ba).sum(axis=1)
            with np.errstate(invalid="ignore"):
                val[:, k] = np.where(n >= need, np.nanmean(bl, axis=1), np.nan)
                ano[:, k] = np.where(na >= need, np.nanmean(ba, axis=1), np.nan)
        sel = (years >= BASE0) & (years <= BASE1)
        with np.errstate(invalid="ignore"):
            sd = np.nanstd(ano[:, sel], axis=1, ddof=1)
            nrm = np.nanmean(val[:, sel], axis=1)
        nb = np.isfinite(ano[:, sel]).sum(axis=1)
        sd = np.where((nb >= 12) & (sd > 0), sd, np.nan)
        for u in range(n_units):
            for k, y in enumerate(years):
                v = val[u, k]
                if not np.isfinite(v):
                    continue
                a = ano[u, k]
                zz = a / sd[u] if np.isfinite(sd[u]) and np.isfinite(a) else np.nan
                rows.append((unit_ids[u], int(y), season, "chl",
                             round(float(10.0 ** v), 5),
                             round(float(a), 4) if np.isfinite(a) else "",
                             round(float(zz), 3) if np.isfinite(zz) else "",
                             "direct", SRC))
        print("%s rows %d" % (season, len(rows)), flush=True)

    with open(os.path.join(OUTDIR, "state_microbe_season_chl.csv"), "w",
              encoding="utf-8") as fh:
        fh.write("unit_id,year,season,var,value,anom,z,evidence,source_id\n")
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote state_microbe_season_chl.csv rows=%d" % len(rows), flush=True)

    # monthly climatology, in mg m-3
    clim = []
    for u in range(n_units):
        for m in range(1, 13):
            if np.isfinite(C[u, m - 1]):
                clim.append((unit_ids[u], m, "chl",
                             round(float(10.0 ** C[u, m - 1]), 5),
                             "1998-2020", SRC))
    with open(os.path.join(OUTDIR, "clim_microbe_month_chl.csv"), "w",
              encoding="utf-8") as fh:
        fh.write("unit_id,month,var,value,base_period,source_id\n")
        for r in clim:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote clim_microbe_month_chl.csv rows=%d" % len(clim), flush=True)

    # baseline: bloom month and seasonal amplitude
    bl = []
    lin = 10.0 ** C
    for u in range(n_units):
        v = lin[u]
        if np.isfinite(v).sum() < 6:
            continue
        bm = int(np.nanargmax(v)) + 1
        amp = float(np.nanmax(v) - np.nanmin(v))
        bl.append((unit_ids[u], "bloom_month", bm, "month", "phytoplankton",
                   "direct", "1998-2020", SRC))
        bl.append((unit_ids[u], "chl_seasonal_amp", round(amp, 5), "mg m-3",
                   "phytoplankton", "direct", "1998-2020", SRC))
        bl.append((unit_ids[u], "chl_mean",
                   round(float(10.0 ** np.nanmean(C[u])), 5), "mg m-3",
                   "phytoplankton", "direct", "1998-2020", SRC))
    with open(os.path.join(OUTDIR, "baseline_microbe_chl.csv"), "w",
              encoding="utf-8") as fh:
        fh.write("unit_id,var,value,unit,microbe_group,evidence,period,source_id\n")
        for r in bl:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote baseline_microbe_chl.csv rows=%d" % len(bl), flush=True)

    # ---- validation signals ----
    checks = []
    uix = {u: i for i, u in enumerate(unit_ids)}

    # 1. Peruvian coastal chlorophyll during the 1997-98 El Nino
    for uid, nm in (("M175", "Central Peru"), ("M176", "Humboldtian")):
        if uid not in uix:
            continue
        u = uix[uid]
        sel = [j for j in range(len(ym))
               if (yrs[j] == 1997 and mon[j] >= 11) or
                  (yrs[j] == 1998 and mon[j] <= 5)]
        v = dL[u, sel]
        v = v[np.isfinite(v)]
        if v.size:
            checks.append({
                "check": "chl_anomaly_1997_11_to_1998_05_%s" % uid,
                "against": "ESA OC CCI monthly chlorophyll, unit normals",
                "value": round(float(np.mean(v)), 4), "n": int(v.size),
                "notes": ("%s; mean log10 anomaly over the 1997-98 El Nino "
                          "peak; negative means chlorophyll below normal, "
                          "-0.30 is a halving" % nm)})
            # how it ranks against every other Nov-May window in the record
            wins = []
            for y in range(1998, int(yrs.max())):
                s2 = [j for j in range(len(ym))
                      if (yrs[j] == y and mon[j] >= 11) or
                         (yrs[j] == y + 1 and mon[j] <= 5)]
                vv = dL[u, s2]
                vv = vv[np.isfinite(vv)]
                if vv.size >= 5:
                    wins.append((y, float(np.mean(vv))))
            if wins:
                allw = wins + [(1997, float(np.mean(v)))]
                allw.sort(key=lambda t: t[1])
                rank = [t[0] for t in allw].index(1997) + 1
                checks.append({
                    "check": "chl_1997_98_rank_among_nov_may_windows_%s" % uid,
                    "against": "all Nov-May windows 1997-98 to %d" % (allw[-1][0]),
                    "value": rank, "n": len(allw),
                    "notes": ("rank 1 = the lowest chlorophyll window on "
                              "record for %s" % nm)})

    # 2. North Atlantic spring bloom timing
    for uid, nm in (("M025", "North Sea"), ("M026", "Celtic Seas"),
                    ("M040", "Gulf of Maine/Bay of Fundy"),
                    ("M039", "Scotian Shelf"),
                    ("M027", "South European Atlantic Shelf")):
        if uid not in uix:
            continue
        u = uix[uid]
        v = lin[u]
        if np.isfinite(v).sum() < 6:
            continue
        checks.append({
            "check": "bloom_month_%s" % uid,
            "against": "ESA OC CCI 1998-2020 monthly climatology",
            "value": int(np.nanargmax(v)) + 1, "n": int(np.isfinite(v).sum()),
            "notes": ("%s; the North Atlantic spring bloom is expected in "
                      "month 4 or 5, earlier on southern shelves" % nm)})

    with open(os.path.join(OUTDIR, "validation_chl.csv"), "w",
              encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["check", "against", "value", "n",
                                           "notes"])
        w.writeheader()
        for c in checks:
            w.writerow(c)
    for c in checks:
        print(c["check"], c["value"], "n=", c["n"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Lane M2 part 1: soil microbial activity index (MICA) and soil moisture
per terrestrial ecoregion unit, monthly then aggregated to five seasons.

Inputs
  raw/M2/soilw.mon.mean.v2.nc  CPC monthly column soil moisture, mm, 0.5 deg
  raw/B2/air.mon.mean.nc       GHCN CAMS monthly 2 m air temperature, K, 0.5 deg
  store/A/mask_0p5.npz         lane A terrestrial unit index on the 0.5 deg grid

Both input grids are (lat 89.75 -> -89.75, lon 0.25 -> 359.75); the lane A mask
is (lat 89.75 -> -89.75, lon -179.75 -> 179.75), so the inputs are rolled by
360 columns.

MICA follows SPEC_M section 3:
  Q10_term      = 2.0 ** ((T - 15) / 10), capped at T = 35 C, zero below -2 C
  moisture_term = min(1, max(0, (w - w_min) / (w_opt - w_min))),
                  and above w_opt  max(0.3, 1 - (w - w_opt) / (w_sat - w_opt))
  w_min, w_opt, w_sat = 15th, 60th, 95th percentile of that unit's own
  1991-2020 monthly soil moisture.

Writes intermediate npz/csv so an interruption does not lose the zonal means.
"""
import datetime
import os

import numpy as np

ROOT = "/opt/eco"
OUTDIR = os.path.join(ROOT, "store", "M2")
WORK = os.path.join(ROOT, "raw", "M2", "work")
SRC_SM = "M2-S001"      # CPC monthly soil moisture
SRC_T = "M2-S003"       # CPC GHCN_CAMS monthly land temperature

SEASONS = {
    "DJF": [12, 1, 2],
    "MAM": [3, 4, 5],
    "JJA": [6, 7, 8],
    "SON": [9, 10, 11],
}
YEAR0, YEAR1 = 1982, datetime.date.today().year      # months beyond the source files are skipped
BASE0, BASE1 = 1991, 2020


def roll_to_mask(a):
    """0-360 longitude -> -180..180 longitude, same as the lane A mask."""
    return np.roll(a, 360, axis=-1)


def monthly_zonal():
    """Unit-mean monthly temperature (C) and soil moisture (mm).

    Returns (unit_ids, years, months, T, W) where T and W are
    (n_units, n_months) float32 with NaN where the unit has no valid cells.
    """
    cache = os.path.join(WORK, "zonal_monthly.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        return (z["unit_ids"], z["ym"], z["T"], z["W"])

    import netCDF4 as nc

    mz = np.load(os.path.join(ROOT, "store", "A", "mask_0p5.npz"),
                 allow_pickle=True)
    tidx = mz["t_index"].astype(np.int32)
    t_ids = mz["t_ids"]
    n_units = len(t_ids)

    flat = tidx.ravel()
    valid = flat >= 0
    lab = flat[valid]
    counts = np.bincount(lab, minlength=n_units).astype(np.float64)

    dsm = nc.Dataset(os.path.join(ROOT, "raw", "M2", "soilw.mon.mean.v2.nc"))
    dt = nc.Dataset(os.path.join(ROOT, "raw", "B2", "air.mon.mean.nc"))
    nt_sm = dsm.variables["soilw"].shape[0]
    nt_t = dt.variables["air"].shape[0]
    # both files start 1948-01 monthly
    def idx(year, month):
        return (year - 1948) * 12 + (month - 1)

    ym = []
    for y in range(YEAR0 - 1, YEAR1 + 1):
        for m in range(1, 13):
            i = idx(y, m)
            if i < 0 or i >= min(nt_sm, nt_t):
                continue
            ym.append((y, m, i))
    ym = np.array(ym, dtype=np.int32)

    T = np.full((n_units, len(ym)), np.nan, dtype=np.float32)
    W = np.full((n_units, len(ym)), np.nan, dtype=np.float32)

    svar = dsm.variables["soilw"]
    tvar = dt.variables["air"]
    for j, (y, m, i) in enumerate(ym):
        sm = roll_to_mask(np.asarray(svar[i, :, :], dtype=np.float32))
        ta = roll_to_mask(np.asarray(tvar[i, :, :], dtype=np.float32))
        sm = np.where(np.isfinite(sm), sm, np.nan).ravel()[valid]
        ta = np.where(np.isfinite(ta), ta, np.nan).ravel()[valid]
        # netCDF4 returns masked arrays; fill_value survives as a huge number
        sm = np.where(np.abs(sm) > 1e9, np.nan, sm)
        ta = np.where(np.abs(ta) > 1e9, np.nan, ta)
        for arr, out in ((sm, W), (ta, T)):
            ok = np.isfinite(arr)
            s = np.bincount(lab[ok], weights=arr[ok].astype(np.float64),
                            minlength=n_units)
            n = np.bincount(lab[ok], minlength=n_units).astype(np.float64)
            with np.errstate(invalid="ignore", divide="ignore"):
                out[:, j] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
        if j % 60 == 0:
            print("  month %d/%d (%d-%02d)" % (j, len(ym), y, m), flush=True)
    T = T - 273.15  # K -> C
    dsm.close()
    dt.close()

    os.makedirs(WORK, exist_ok=True)
    np.savez_compressed(cache, unit_ids=t_ids, ym=ym, T=T, W=W,
                        counts=counts)
    return t_ids, ym, T, W


def mica_monthly(T, W):
    """Monthly MICA per unit, plus the per-unit moisture breakpoints."""
    n_units, nm = T.shape
    q10 = np.full_like(T, np.nan)
    Tc = np.clip(T, None, 35.0)
    q10 = 2.0 ** ((Tc - 15.0) / 10.0)
    q10 = np.where(T < -2.0, 0.0, q10)
    q10 = np.where(np.isfinite(T), q10, np.nan)
    return q10


def breakpoints(W, ym, p_min=2):
    """w_min, w_opt, w_sat from each unit's own 1991-2020 monthly values.

    SPEC_M section 3 puts w_min at the 15th percentile. It was decided
    on 2026-12-25 that the index the console uses puts it at the 2nd
    percentile instead, because the 15th percentile puts 22.6 percent of
    unit-months on an exact zero and flattens the dry season. p_min selects
    which, so both can be produced from one run.
    """
    yrs = ym[:, 0]
    sel = (yrs >= BASE0) & (yrs <= BASE1)
    sub = W[:, sel]
    n_units = W.shape[0]
    wmin = np.full(n_units, np.nan)
    wopt = np.full(n_units, np.nan)
    wsat = np.full(n_units, np.nan)
    for u in range(n_units):
        v = sub[u][np.isfinite(sub[u])]
        if v.size < 60:
            continue
        wmin[u], wopt[u], wsat[u] = np.percentile(v, [p_min, 60, 95])
    return wmin, wopt, wsat


def moisture_term(W, wmin, wopt, wsat, floor=0.05):
    out = np.full_like(W, np.nan, dtype=np.float32)
    n_units = W.shape[0]
    for u in range(n_units):
        if not np.isfinite(wopt[u]):
            continue
        w = W[u]
        lo_span = max(wopt[u] - wmin[u], 1e-6)
        hi_span = max(wsat[u] - wopt[u], 1e-6)
        rising = np.clip((w - wmin[u]) / lo_span, floor, 1.0)
        falling = np.maximum(0.3, 1.0 - (w - wopt[u]) / hi_span)
        mt = np.where(w > wopt[u], falling, rising)
        out[u] = np.where(np.isfinite(w), mt, np.nan).astype(np.float32)
    return out


def to_seasons(unit_ids, ym, M):
    """Monthly (n_units, nm) -> dict[(season)] = (years, n_units x n_years)."""
    yrs = ym[:, 0]
    mon = ym[:, 1]
    years = np.arange(YEAR0, YEAR1 + 1)
    out = {}
    # annual: calendar-year mean, needs all 12 months present
    for season, months in list(SEASONS.items()) + [("ANN", list(range(1, 13)))]:
        arr = np.full((M.shape[0], len(years)), np.nan, dtype=np.float32)
        nvalid = np.zeros((M.shape[0], len(years)), dtype=np.int16)
        for k, y in enumerate(years):
            cols = []
            for m in months:
                yy = y - 1 if (season == "DJF" and m == 12) else y
                w = np.where((yrs == yy) & (mon == m))[0]
                if w.size:
                    cols.append(w[0])
            if not cols:
                continue
            block = M[:, cols]
            n = np.isfinite(block).sum(axis=1)
            with np.errstate(invalid="ignore"):
                mean = np.nanmean(block, axis=1)
            need = len(months) if season == "ANN" else 2
            arr[:, k] = np.where(n >= need, mean, np.nan)
            nvalid[:, k] = n
        out[season] = (years, arr, nvalid)
    return out


def anomalies(years, arr):
    sel = (years >= BASE0) & (years <= BASE1)
    with np.errstate(invalid="ignore"):
        normal = np.nanmean(arr[:, sel], axis=1)
        sd = np.nanstd(arr[:, sel], axis=1, ddof=1)
    n_base = np.isfinite(arr[:, sel]).sum(axis=1)
    normal = np.where(n_base >= 15, normal, np.nan)
    sd = np.where((n_base >= 15) & (sd > 0), sd, np.nan)
    anom = arr - normal[:, None]
    z = anom / sd[:, None]
    return normal, sd, anom, z


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    print("zonal means ...", flush=True)
    unit_ids, ym, T, W = monthly_zonal()
    print("units %d months %d" % (len(unit_ids), len(ym)), flush=True)

    q10 = mica_monthly(T, W)
    # the index the console uses: w_min at the 2nd percentile, moisture term
    # floored at 0.05 (decided 2026-12-25)
    wmin, wopt, wsat = breakpoints(W, ym, p_min=2)
    MICA = (q10 * moisture_term(W, wmin, wopt, wsat, floor=0.05)).astype(
        np.float32)
    # the index exactly as SPEC_M section 3 writes it, kept for comparison
    wmin_s, wopt_s, wsat_s = breakpoints(W, ym, p_min=15)
    MICA_SPEC = (q10 * moisture_term(W, wmin_s, wopt_s, wsat_s,
                                     floor=0.0)).astype(np.float32)
    np.savez_compressed(os.path.join(WORK, "breakpoints.npz"),
                        unit_ids=unit_ids, wmin=wmin, wopt=wopt, wsat=wsat,
                        wmin_spec=wmin_s)
    np.savez_compressed(os.path.join(WORK, "mica_monthly.npz"),
                        unit_ids=unit_ids, ym=ym, MICA=MICA,
                        MICA_SPEC=MICA_SPEC, W=W, T=T)
    print("MICA monthly done, finite %d of %d; zeros main %d spec %d"
          % (np.isfinite(MICA).sum(), MICA.size,
             int((MICA == 0).sum()), int((MICA_SPEC == 0).sum())), flush=True)

    # per-unit flag table: where the SPEC floor flattens a season
    flags = []
    yrs_m, mon_m = ym[:, 0], ym[:, 1]
    for season, months in (("JJA", [6, 7, 8]), ("DJF", [12, 1, 2]),
                           ("MAM", [3, 4, 5]), ("SON", [9, 10, 11]),
                           ("ANN", list(range(1, 13)))):
        cols = np.where(np.isin(mon_m, months) & (yrs_m >= YEAR0))[0]
        for u in range(len(unit_ids)):
            v = MICA_SPEC[u, cols]
            v = v[np.isfinite(v)]
            if v.size < 20:
                continue
            vm = MICA[u, cols]
            vm = vm[np.isfinite(vm)]
            flags.append((unit_ids[u], season, v.size,
                          round(float((v == 0).mean()), 4),
                          round(float((vm == 0).mean()), 4),
                          "yes" if (v == 0).mean() > 0.3 else "no"))
    with open(os.path.join(OUTDIR, "mica_floor_flags.csv"), "w",
              encoding="utf-8") as fh:
        fh.write("unit_id,season,n_months,share_zero_mica_spec,"
                 "share_zero_mica,flattened_in_spec\n")
        for r in flags:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote mica_floor_flags.csv rows=%d" % len(flags), flush=True)

    rows = []
    for var, M in (("mica", MICA), ("mica_spec", MICA_SPEC), ("sm", W)):
        seas = to_seasons(unit_ids, ym, M)
        for season, (years, arr, nvalid) in seas.items():
            normal, sd, anom, z = anomalies(years, arr)
            for u in range(len(unit_ids)):
                if not np.isfinite(normal[u]):
                    continue
                for k, y in enumerate(years):
                    v = arr[u, k]
                    if not np.isfinite(v):
                        continue
                    a = anom[u, k]
                    zz = z[u, k]
                    rows.append((unit_ids[u], int(y), season, var,
                                 round(float(v), 4),
                                 round(float(a), 4) if np.isfinite(a) else "",
                                 round(float(zz), 3) if np.isfinite(zz) else "",
                                 "modelled" if var == "sm" else "inferred",
                                 SRC_SM if var == "sm" else "%s;%s" % (SRC_SM, SRC_T)))
        print("%s rows so far %d" % (var, len(rows)), flush=True)

    out = os.path.join(OUTDIR, "state_microbe_season_land.csv")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("unit_id,year,season,var,value,anom,z,evidence,source_id\n")
        for r in rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote %s rows=%d" % (out, len(rows)), flush=True)

    # monthly climatology for clim_microbe_month.csv
    yrs = ym[:, 0]
    mon = ym[:, 1]
    base = (yrs >= BASE0) & (yrs <= BASE1)
    clim = []
    for var, M, src in (("mica", MICA, "%s;%s" % (SRC_SM, SRC_T)),
                        ("mica_spec", MICA_SPEC, "%s;%s" % (SRC_SM, SRC_T)),
                        ("sm", W, SRC_SM)):
        for m in range(1, 13):
            cols = np.where(base & (mon == m))[0]
            with np.errstate(invalid="ignore"):
                cm = np.nanmean(M[:, cols], axis=1)
            n = np.isfinite(M[:, cols]).sum(axis=1)
            for u in range(len(unit_ids)):
                if n[u] < 15:
                    continue
                clim.append((unit_ids[u], m, var, round(float(cm[u]), 4),
                             "1991-2020", src))
    out2 = os.path.join(OUTDIR, "clim_microbe_month_land.csv")
    with open(out2, "w", encoding="utf-8") as fh:
        fh.write("unit_id,month,var,value,base_period,source_id\n")
        for r in clim:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote %s rows=%d" % (out2, len(clim)), flush=True)

    # baseline: mic_activity_mean and mic_season_amp per terrestrial unit
    annual = to_seasons(unit_ids, ym, MICA)["ANN"]
    years, arr, _ = annual
    sel = (years >= BASE0) & (years <= BASE1)
    with np.errstate(invalid="ignore"):
        mean_ann = np.nanmean(arr[:, sel], axis=1)
    climmat = np.full((len(unit_ids), 12), np.nan)
    for m in range(1, 13):
        cols = np.where(base & (mon == m))[0]
        with np.errstate(invalid="ignore"):
            climmat[:, m - 1] = np.nanmean(MICA[:, cols], axis=1)
    with np.errstate(invalid="ignore"):
        amp = np.nanmax(climmat, axis=1) - np.nanmin(climmat, axis=1)
    bl = []
    for u in range(len(unit_ids)):
        if np.isfinite(mean_ann[u]):
            bl.append((unit_ids[u], "mic_activity_mean",
                       round(float(mean_ann[u]), 4), "unitless",
                       "soil_bacteria", "inferred", "1991-2020",
                       "%s;%s" % (SRC_SM, SRC_T)))
        if np.isfinite(amp[u]):
            bl.append((unit_ids[u], "mic_season_amp", round(float(amp[u]), 4),
                       "unitless", "soil_bacteria", "inferred", "1991-2020",
                       "%s;%s" % (SRC_SM, SRC_T)))
    out3 = os.path.join(OUTDIR, "baseline_microbe_land.csv")
    with open(out3, "w", encoding="utf-8") as fh:
        fh.write("unit_id,var,value,unit,microbe_group,evidence,period,source_id\n")
        for r in bl:
            fh.write(",".join(str(x) for x in r) + "\n")
    print("wrote %s rows=%d" % (out3, len(bl)), flush=True)


if __name__ == "__main__":
    main()

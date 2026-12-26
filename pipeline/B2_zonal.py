#!/usr/bin/env python3
"""Lane B2: gridded climate -> default climate and yearly seasonal state per ecoregion unit.

Run (after the downloads listed in store/B2/sources.csv are in raw/B2 and lane A masks exist):
    nice -n 10 python3 -I pipeline/B2_zonal.py            # full run, writes the store/B2 tables
    nice -n 10 python3 -I pipeline/B2_zonal.py --checks   # native-grid checks only (no masks needed)

Method in short
- Native grid first: monthly climatology 1991-2020 per cell (a cell needs >= 20 years in every
  calendar month), then monthly anomalies per cell against it.
- Zonal step: each mask cell (lane A, 0.5 or 0.25 degree) takes the nearest data cell; unit value is the
  cos(latitude) weighted mean. Unit monthly anomaly = weighted mean of cell anomalies (cells may drop
  out in single months without shifting the level); unit monthly climatology = weighted mean of the
  cell climatologies.
- Seasons: DJF of year Y = Dec of Y-1 + Jan, Feb of Y. Temperature and SST seasonal means are plain
  means of the monthly values, precipitation is the seasonal total. A season needs all its months.
- Normal and standard deviation (ddof=1) per unit and season over 1991-2020. Precipitation anomaly is
  the departure in percent of the normal; z is left empty when the seasonal normal is under 10 mm.
- Sources per variable: t normals and t state to 2025 from CRU TS 4.10, later seasons from GHCN_CAMS with
  its 2021-2025 offset against CRU TS removed; p from GPCC full data, newest months from GPCC first guess;
  sst normals from OISST v2.1 0.25 degree, anomalies from OISST v2 1 degree to 2022 and ERSSTv5 afterwards.
Memory: one month is read at a time, float32.
"""
import sys, os, csv, datetime
import numpy as np
import netCDF4 as nc
from scipy import ndimage

ROOT = "/opt/eco"
RAW = f"{ROOT}/raw/B2"
OUT = f"{ROOT}/store/B2"
MASKDIR = f"{ROOT}/store/A"
B0, B1 = 1991, 2020
Y0 = 1982
SEASONS = {"ANN": tuple(range(1, 13)), "DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}
BASE = f"{B0}-{B1}"
MIN_SD = 0.1   # degC; below this the 1991-2020 spread is degenerate (sea-ice pinned SST) and z is left empty

S_T, S_PFULL, S_PFG, S_OI1, S_OIHR, S_ERSST, S_GISS, S_ONI, S_CRU = (
    "B2-S001", "B2-S002", "B2-S003", "B2-S004", "B2-S005", "B2-S006", "B2-S007", "B2-S008", "B2-S009")
SCRATCH = os.path.join(os.environ.get("TMPDIR", "/tmp"), "b2cru")


def log(*a):
    print(datetime.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


class Grid:
    """One variable of a monthly NetCDF file, read month by month as float32 with NaN."""

    def __init__(self, fn, var, offset=0.0, vmin=None, vmax=None, keep=None):
        self.fn = fn
        self.ds = nc.Dataset(fn if os.path.isabs(fn) else os.path.join(RAW, fn))
        self.v = self.ds[var]
        t = self.ds["time"]
        d = nc.num2date(t[:], t.units, calendar=getattr(t, "calendar", "standard"), only_use_cftime_datetimes=True)
        self.ym = [(x.year, x.month) for x in d]
        self.idx = {k: i for i, k in enumerate(self.ym)}
        self.lat = np.asarray(self.ds["lat"][:], "f8")
        self.lon = np.asarray(self.ds["lon"][:], "f8")
        self.shape = (self.lat.size, self.lon.size)
        self.offset, self.vmin, self.vmax, self.keep = offset, vmin, vmax, keep
        self.n_out_of_range = 0
        self.bad2d = np.zeros(self.shape, "i4")

    def month(self, y, m):
        i = self.idx.get((y, m))
        if i is None:
            return None
        a = np.ma.filled(self.v[i].astype("f4"), np.nan).astype("f4")
        a[np.abs(a) > 1e30] = np.nan
        if self.offset:
            a += np.float32(self.offset)
        if self.vmin is not None:
            bad = (a < self.vmin) | (a > self.vmax)
            self.n_out_of_range += int(bad.sum())
            self.bad2d += bad
            a[bad] = np.nan
        if self.keep is not None:
            a[~self.keep] = np.nan
        return a

    def last(self):
        return self.ym[-1]


class StaticGrid:
    """Coordinates of a climatology that is already in memory."""

    def __init__(self, lat, lon):
        self.lat, self.lon = np.asarray(lat, "f8"), np.asarray(lon, "f8")
        self.shape = (self.lat.size, self.lon.size)


def cru_clim(var):
    """1991-2020 monthly climatology of a CRU TS 4.10 variable from the three decadal files (gunzipped to scratch)."""
    import gzip, shutil
    os.makedirs(SCRATCH, exist_ok=True)
    s = np.zeros((12, 360, 720), "f8")
    n = np.zeros((12, 360, 720), "i2")
    for dec in ("1991.2000", "2001.2010", "2011.2020"):
        name = f"cru_ts4.10.{dec}.{var}.dat.nc"
        tmp = os.path.join(SCRATCH, name)
        if not os.path.exists(tmp):
            with gzip.open(os.path.join(RAW, "cru", name + ".gz"), "rb") as fi, open(tmp, "wb") as fo:
                shutil.copyfileobj(fi, fo, 1 << 24)
        ds = nc.Dataset(tmp)
        v = ds[var]
        for i in range(v.shape[0]):
            a = np.ma.filled(v[i].astype("f4"), np.nan)
            a[np.abs(a) > 1e30] = np.nan
            ok = np.isfinite(a)
            s[i % 12][ok] += a[ok]
            n[i % 12] += ok
        lat, lon = np.asarray(ds["lat"][:], "f8"), np.asarray(ds["lon"][:], "f8")
        ds.close()
    with np.errstate(invalid="ignore", divide="ignore"):
        clim = np.where(n == 30, s / np.maximum(n, 1), np.nan).astype("f4")
    return clim, StaticGrid(lat, lon)


class CruGrid:
    """CRU TS 4.10 monthly variable across the decadal files, same interface as Grid."""
    DEC = ((1981, 1990), (1991, 2000), (2001, 2010), (2011, 2020), (2021, 2025))

    def __init__(self, var):
        import gzip, shutil
        os.makedirs(SCRATCH, exist_ok=True)
        self.fn, self.var, self.files = f"cru_ts4.10 {var}", var, {}
        for a, b in self.DEC:
            name = f"cru_ts4.10.{a}.{b}.{var}.dat.nc"
            tmp = os.path.join(SCRATCH, name)
            if not os.path.exists(tmp):
                with gzip.open(os.path.join(RAW, "cru", name + ".gz"), "rb") as fi, open(tmp, "wb") as fo:
                    shutil.copyfileobj(fi, fo, 1 << 24)
            self.files[(a, b)] = nc.Dataset(tmp)
        ds = self.files[self.DEC[0]]
        self.lat, self.lon = np.asarray(ds["lat"][:], "f8"), np.asarray(ds["lon"][:], "f8")
        self.shape = (self.lat.size, self.lon.size)
        self.n_out_of_range = 0

    def month(self, y, m):
        for (a, b), ds in self.files.items():
            if a <= y <= b:
                x = np.ma.filled(ds[self.var][(y - a) * 12 + m - 1].astype("f4"), np.nan).astype("f4")
                x[np.abs(x) > 1e30] = np.nan
                return x
        return None

    def last(self):
        return (self.DEC[-1][1], 12)


def dilate_wrap(sel, cells):
    nx = sel.shape[1]
    p = np.concatenate([sel[:, -cells:], sel, sel[:, :cells]], axis=1)
    p = ndimage.binary_dilation(p, structure=np.ones((3, 3), bool), iterations=cells)
    return p[:, cells:cells + nx]


def native_clim(g, min_years=20):
    ny, nx = g.shape
    s = np.zeros((12, ny, nx), "f8")
    n = np.zeros((12, ny, nx), "i2")
    for y in range(B0, B1 + 1):
        for m in range(1, 13):
            a = g.month(y, m)
            if a is None:
                continue
            ok = np.isfinite(a)
            s[m - 1][ok] += a[ok]
            n[m - 1] += ok
    with np.errstate(invalid="ignore", divide="ignore"):
        clim = np.where(n >= min_years, s / np.maximum(n, 1), np.nan)
    valid = np.isfinite(clim).all(axis=0)
    clim[:, ~valid] = np.nan
    return clim.astype("f4"), valid


def nearest_valid(valid):
    """Flat index of the nearest valid cell (index space, longitude wrapped) and its distance in cells."""
    ny, nx = valid.shape
    pad = nx // 4
    vp = np.concatenate([valid[:, -pad:], valid, valid[:, :pad]], axis=1)
    dist, ind = ndimage.distance_transform_edt(~vp, return_indices=True)
    ii = ind[0][:, pad:pad + nx]
    jj = (ind[1][:, pad:pad + nx] - pad) % nx
    return (ii * nx + jj).astype("i8"), dist[:, pad:pad + nx]


class Mask:
    def __init__(self, res, realm):
        z = np.load(f"{MASKDIR}/mask_{res}.npz", allow_pickle=False)
        key = "t" if realm == "T" else "m"
        self.index = z[f"{key}_index"]
        self.ids = [str(x) for x in z[f"{key}_ids"]]
        ny, nx = self.index.shape
        step = 180.0 / ny
        self.lat = 90.0 - step / 2 - step * np.arange(ny)
        self.lon = -180.0 + step / 2 + step * np.arange(nx)
        self.nu = len(self.ids)


class Mapping:
    """Mask cells -> data cells, with a nearest-valid fallback for units that have no valid data cell."""

    def __init__(self, mask, g, valid, max_fill_deg):
        ny, nx = g.shape
        dlat, dlon = g.lat[1] - g.lat[0], g.lon[1] - g.lon[0]
        i = np.clip(np.rint((mask.lat - g.lat[0]) / dlat).astype("i8"), 0, ny - 1)
        j = np.rint(((mask.lon - g.lon[0]) % 360.0) / dlon).astype("i8") % nx
        rr, cc = np.nonzero(mask.index >= 0)
        self.u = mask.index[rr, cc].astype("i8")
        self.w = np.cos(np.deg2rad(mask.lat[rr]))
        di = i[rr] * nx + j[cc]
        vflat = valid.ravel()
        ok = vflat[di]
        have = np.bincount(self.u[ok], minlength=mask.nu) > 0
        self.fallback = {}
        need = ~have[self.u]
        if need.any():
            nv, dist = nearest_valid(valid)
            dist_deg = dist.ravel()[di] * abs(dlat)
            use = need & (dist_deg <= max_fill_deg)
            di = np.where(use, nv.ravel()[di], di)
            ok = vflat[di]
            for k in np.unique(self.u[use]):
                self.fallback[mask.ids[k]] = round(float(dist_deg[use & (self.u == k)].min()), 2)
        self.u, self.w, self.di = self.u[ok], self.w[ok], di[ok]
        self.nu = mask.nu
        self.den = np.bincount(self.u, self.w, minlength=self.nu)
        pair = np.unique(self.u * (ny * nx) + self.di)
        self.n_cells = np.bincount(pair // (ny * nx), minlength=self.nu)

    def agg(self, field, min_share=0.5):
        x = field.ravel()[self.di]
        ok = np.isfinite(x)
        num = np.bincount(self.u[ok], self.w[ok] * x[ok], minlength=self.nu)
        den = np.bincount(self.u[ok], self.w[ok], minlength=self.nu)
        with np.errstate(invalid="ignore", divide="ignore"):
            out = num / den
        out[(den <= 0) | (den < min_share * self.den)] = np.nan
        return out


def months_between(a, b):
    y, m = a
    out = []
    while (y, m) <= b:
        out.append((y, m))
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def process(g, masks, start=(Y0 - 1, 12), end=None, max_fill_deg=1.0, boxes=None, pre=None):
    """Native climatology, then per unit: monthly climatology (nu,12) and monthly anomalies (nu,nmonths).
    masks: dict name -> Mask. boxes: dict name -> (lat_min, lat_max, lon_min_0_360, lon_max_0_360)."""
    clim, valid = pre if pre is not None else native_clim(g)
    log(g.fn, "native climatology done, valid cells", int(valid.sum()))
    months = months_between(start, end or g.last())
    wlat = np.cos(np.deg2rad(g.lat))[:, None] * np.ones(g.shape)
    res = {"months": months, "clim_grid": clim, "valid": valid, "units": {}, "box": {}}
    maps = {}
    for name, mk in (masks or {}).items():
        mp = Mapping(mk, g, valid, max_fill_deg)
        maps[name] = mp
        uclim = np.stack([mp.agg(clim[m], min_share=0.999) for m in range(12)], axis=1)
        res["units"][name] = {"ids": mk.ids, "clim": uclim, "anom": np.full((mk.nu, len(months)), np.nan),
                              "n_cells": mp.n_cells, "fallback": mp.fallback}
    bx = {"global": valid.copy()}
    lon360 = g.lon % 360.0
    for name, (la0, la1, lo0, lo1) in (boxes or {}).items():
        bx[name] = valid & ((g.lat >= la0) & (g.lat <= la1))[:, None] & ((lon360 >= lo0) & (lon360 <= lo1))[None, :]
    for name in bx:
        res["box"][name] = np.full(len(months), np.nan)
    for k, (y, m) in enumerate(months):
        a = g.month(y, m)
        if a is None:
            continue
        an = a - clim[m - 1]
        for name, mp in maps.items():
            res["units"][name]["anom"][:, k] = mp.agg(an)
        for name, sel in bx.items():
            ok = sel & np.isfinite(an)
            if ok.any():
                res["box"][name][k] = float((an[ok] * wlat[ok]).sum() / wlat[ok].sum())
    log(g.fn, "monthly anomalies done", months[0], "to", months[-1], "out-of-range values dropped:", g.n_out_of_range)
    return res


def unit_abs(g, mask, months, max_fill_deg=1.0):
    """Absolute unit means for a short record without its own 1991-2020 climatology (GPCC first guess)."""
    ok = None
    for (y, m) in months:
        a = g.month(y, m)
        f = np.isfinite(a)
        ok = f if ok is None else ok & f
    mp = Mapping(mask, g, ok, max_fill_deg)
    out = np.full((mask.nu, len(months)), np.nan)
    for k, (y, m) in enumerate(months):
        out[:, k] = mp.agg(g.month(y, m))
    return out, mp


def seasonal(x, months, how, years):
    """x (nu, nmonths) -> dict season -> (nu, nyears); NaN unless every month of the season is present."""
    pos = {ym: k for k, ym in enumerate(months)}
    out = {}
    for s, mm in SEASONS.items():
        arr = np.full((x.shape[0], len(years)), np.nan)
        for iy, y in enumerate(years):
            keys = [((y - 1, 12) if (s == "DJF" and m == 12) else (y, m)) for m in mm]
            if all(k in pos for k in keys):
                sub = x[:, [pos[k] for k in keys]]
                arr[:, iy] = sub.sum(axis=1) if how == "sum" else sub.mean(axis=1)
        out[s] = arr
    return out


def clim_season(uclim, how):
    return {s: (uclim[:, [m - 1 for m in mm]].sum(axis=1) if how == "sum" else uclim[:, [m - 1 for m in mm]].mean(axis=1))
            for s, mm in SEASONS.items()}


def base_sd(a, years):
    sel = [i for i, y in enumerate(years) if B0 <= y <= B1]
    sub = a[:, sel]
    n = np.isfinite(sub).sum(axis=1)
    with np.errstate(invalid="ignore"):
        sd = np.nanstd(sub, axis=1, ddof=1)
    sd[n < 25] = np.nan
    return sd


def fmt(v, nd):
    return "" if (v is None or not np.isfinite(v)) else f"{v:.{nd}f}"


def state_rows(ids, var, anom_seas, normal_seas, sd_seas, years, src_of, percent=False, dry_mm=10.0, nd=2):
    """Yield state rows. anom_seas: absolute anomaly (degC or mm). src_of(season, year) -> source_id or None."""
    for s in SEASONS:
        A, N, SD = anom_seas[s], normal_seas[s], sd_seas[s]
        for iu, uid in enumerate(ids):
            if not np.isfinite(N[iu]):
                continue
            for iy, y in enumerate(years):
                a = A[iu, iy]
                if not np.isfinite(a):
                    continue
                src = src_of(s, y)
                if src is None:
                    continue
                val = N[iu] + a
                if percent:
                    val = max(val, 0.0)
                    an = (a / N[iu] * 100.0) if N[iu] > 0 else np.nan
                    z = (a / SD[iu]) if (N[iu] >= dry_mm and np.isfinite(SD[iu]) and SD[iu] > 0) else np.nan
                    yield [uid, y, s, var, fmt(val, 1), fmt(an, 1), fmt(z, 2), src]
                else:
                    z = (a / SD[iu]) if (np.isfinite(SD[iu]) and SD[iu] >= MIN_SD) else np.nan
                    yield [uid, y, s, var, fmt(val, nd), fmt(a, nd), fmt(z, 2), src]


def corr(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1]), int(ok.sum())


def read_gistemp(fn):
    out = {}
    with open(os.path.join(RAW, fn), encoding="utf-8") as f:
        rows = list(csv.reader(f))
    hdr = rows[1]
    jd = hdr.index("J-D")
    for r in rows[2:]:
        try:
            out[int(r[0])] = float(r[jd])
        except (ValueError, IndexError):
            pass
    return out


def read_oni_djf(fn):
    out = {}
    with open(os.path.join(RAW, fn), encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) == 4 and p[0] == "DJF":
                out[int(p[1])] = float(p[3])
    return out


def annual_from_monthly(series, months, years):
    pos = {ym: k for k, ym in enumerate(months)}
    return [np.mean([series[pos[(y, m)]] for m in range(1, 13)]) if all((y, m) in pos for m in range(1, 13)) else np.nan
            for y in years]


def djf_from_monthly(series, months, years):
    pos = {ym: k for k, ym in enumerate(months)}
    out = []
    for y in years:
        keys = [(y - 1, 12), (y, 1), (y, 2)]
        out.append(np.mean([series[pos[k]] for k in keys]) if all(k in pos for k in keys) else np.nan)
    return out


def write_csv(path, header, rows):
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)
            n += 1
    log("wrote", path, n, "rows")
    return n


def main():
    checks_only = "--checks" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    chk = []
    NINO34 = {"nino34": (-5.0, 5.0, 190.0, 240.0)}

    if not checks_only:
        mT, mM = Mask("0p5", "T"), Mask("0p5", "M")
        mM25 = Mask("0p25", "M")
        log("masks loaded: terrestrial units", mT.nu, "marine units", mM.nu)

    # ---------------- land air temperature (GHCN_CAMS 0.5 degree) ----------------
    g = Grid("air.mon.mean.nc", "air", offset=-273.15, vmin=-80.0, vmax=50.0)
    gclim, gvalid = native_clim(g)
    cru_t, cru_grid = cru_clim("tmp")
    # CRU normals on the GHCN_CAMS grid (same 0.5 degree cell centres, other ordering)
    ci = np.rint((g.lat - cru_grid.lat[0]) / 0.5).astype(int)
    cj = np.rint(((g.lon + 180.0) % 360.0 - 180.0 - cru_grid.lon[0]) / 0.5).astype(int)
    cru_on_g = cru_t.mean(axis=0)[np.ix_(ci, cj)]
    hot = g.bad2d > 0                                  # cells with a monthly mean above 50 degC in 1991-2020
    diff = np.nanmean(gclim, axis=0) - cru_on_g
    ring = dilate_wrap(hot, 10) & (hot | (np.nan_to_num(diff, nan=0.0) > 3.0) | (np.nanmax(gclim, axis=0) > 42.0))
    gclim[:, ring] = np.nan
    gvalid &= ~ring
    g.keep = ~ring
    log("GHCN_CAMS quality screen: hot-spot cells", int(hot.sum()), "cells removed with their surroundings", int(ring.sum()))
    rt = process(g, None if checks_only else {"T": mT}, max_fill_deg=1.0, pre=(gclim, gvalid))
    t_last = g.last()
    yrs_all = list(range(Y0, t_last[0] + 1))
    land_ann = annual_from_monthly(rt["box"]["global"], rt["months"], yrs_all)
    for fn, lab in (("gistemp_GLB.Ts+dSST.csv", "GISTEMP v4 land-ocean J-D"), ("gistemp_GLB.Ts.csv", "GISTEMP v4 station-only J-D")):
        if os.path.exists(os.path.join(RAW, fn)):
            gi = read_gistemp(fn)
            r, n = corr(land_ann, [gi.get(y, np.nan) for y in yrs_all])
            chk.append(["global_land_t_vs_gistemp", lab, f"{r:.3f}", n, f"annual means {Y0} to last complete year"])
    t_dropped = g.n_out_of_range

    # ---------------- land precipitation (GPCC full data 0.5 degree, first guess for the newest months) ------
    g = Grid("gpcc_full_v2025_0p5.nc", "precip", vmin=0.0, vmax=8000.0)
    rp = process(g, None if checks_only else {"T": mT}, max_fill_deg=1.0)
    p_last_full = g.last()

    # ---------------- SST: OISST v2 1 degree (to 2022), ERSSTv5 (all years), OISST v2.1 0.25 degree normals ---
    ls = nc.Dataset(os.path.join(RAW, "oisst_v2_1deg_lsmask.nc"))
    ocean = np.ma.filled(ls["mask"][0], 0) > 0.5
    g = Grid("oisst_v2_1deg_sst.mnmean.nc", "sst", vmin=-3.0, vmax=45.0, keep=ocean)
    ro = process(g, None if checks_only else {"M": mM}, max_fill_deg=3.0, boxes=NINO34)
    oi_last = g.last()
    g = Grid("ersst_v5_sst.mnmean.nc", "sst", vmin=-3.0, vmax=45.0)
    re_ = process(g, None if checks_only else {"M": mM}, max_fill_deg=4.0, boxes=NINO34)
    er_last = g.last()
    oni = read_oni_djf("cpc_oni.ascii.txt")
    for lab, r_, last in (("OISST v2 1 degree", ro, oi_last), ("ERSSTv5", re_, er_last)):
        ys = list(range(Y0, last[0] + 1))
        mine = djf_from_monthly(r_["box"]["nino34"], r_["months"], ys)
        r, n = corr(mine, [oni.get(y, np.nan) for y in ys])
        chk.append(["nino34_djf_vs_oni", lab, f"{r:.3f}", n, "DJF mean anomaly in 5S-5N 170W-120W against CPC ONI DJF"])

    if checks_only:
        for c in chk:
            print(c)
        return

    # ============================ zonal products ============================
    clim_rows, base_rows, cov_rows, fb_rows = [], [], [], []
    state_path = f"{OUT}/state_unit_season.csv"
    HDR = ["unit_id", "year", "season", "var", "value", "anom", "z", "source_id"]
    span = {}

    def note_span(rows, var):
        for r in rows:
            k = (r[0], var)
            a = span.get(k)
            span[k] = (r[1], r[1]) if a is None else (min(a[0], r[1]), max(a[1], r[1]))
            yield r

    fstate = open(state_path, "w", newline="", encoding="utf-8")
    wstate = csv.writer(fstate)
    wstate.writerow(HDR)
    nstate = 0

    # ---- temperature
    U = rt["units"]["T"]
    ids = U["ids"]
    years = list(range(Y0, t_last[0] + 1))
    an_s = seasonal(U["anom"], rt["months"], "mean", years)
    cru_valid = np.isfinite(cru_t).all(axis=0)
    mpc = Mapping(mT, cru_grid, cru_valid, max_fill_deg=1.0)
    cclim = np.stack([mpc.agg(cru_t[m], min_share=0.999) for m in range(12)], axis=1)
    cru_d, _ = cru_clim("dtr")
    dclim = np.stack([mpc.agg(cru_d[m], min_share=0.999) for m in range(12)], axis=1)
    t_anchor = cclim.copy()
    t_src = [S_CRU] * len(ids)
    cmp_rows = []
    for iu, uid in enumerate(ids):
        gc = U["clim"][iu]
        if not np.isfinite(t_anchor[iu]).all() and np.isfinite(gc).all():
            t_anchor[iu], t_src[iu] = gc, S_T
        cmp_rows.append([uid, fmt(cclim[iu].mean(), 2), fmt(gc.mean(), 2), fmt(gc.mean() - cclim[iu].mean(), 2),
                         int(mpc.n_cells[iu]), int(U["n_cells"][iu])])
    write_csv(f"{OUT}/t_normals_compare.csv",
              ["unit_id", "t_mean_ann_cru", "t_mean_ann_ghcn_cams", "ghcn_minus_cru", "n_cells_cru", "n_cells_ghcn_cams"], cmp_rows)
    nrm = clim_season(t_anchor, "mean")
    sd = {s: base_sd(an_s[s], years) for s in SEASONS}
    for iu, uid in enumerate(ids):
        c = t_anchor[iu]
        if not np.isfinite(c).all():
            continue
        for m in range(12):
            clim_rows.append([uid, m + 1, "t", fmt(c[m], 2), BASE, t_src[iu]])
        base_rows += [[uid, "t_mean_ann", fmt(c.mean(), 2), "degC", BASE, t_src[iu]],
                      [uid, "t_warmest_month", fmt(c.max(), 2), "degC", BASE, t_src[iu]],
                      [uid, "t_coldest_month", fmt(c.min(), 2), "degC", BASE, t_src[iu]],
                      [uid, "t_range_ann", fmt(c.max() - c.min(), 2), "degC", BASE, t_src[iu]]]
        if np.isfinite(dclim[iu]).all():
            base_rows.append([uid, "dtr_mean", fmt(dclim[iu].mean(), 2), "degC", BASE, S_CRU])
    for uid, d in mpc.fallback.items():
        fb_rows.append([uid, "t", "nearest valid data cell (normals CRU TS)", d, S_CRU])
    # independent check: CRU TS unit anomalies 1982-2025 against the GHCN_CAMS ones
    rc = process(CruGrid("tmp"), {"T": mT}, max_fill_deg=1.0)
    cy = list(range(Y0, 2026))
    cs = seasonal(rc["units"]["T"]["anom"], rc["months"], "mean", cy)
    gs = seasonal(U["anom"], rt["months"], "mean", cy)
    late = [i for i, y in enumerate(cy) if y >= 2021]
    tchk, r_ann = [], []
    for iu, uid in enumerate(ids):
        row = [uid]
        for s_ in ("ANN", "DJF", "JJA"):
            a, b = gs[s_][iu], cs[s_][iu]
            ok = np.isfinite(a) & np.isfinite(b)
            r = np.corrcoef(a[ok], b[ok])[0, 1] if ok.sum() >= 20 and np.std(a[ok]) > 0 and np.std(b[ok]) > 0 else np.nan
            row.append(fmt(r, 3))
            if s_ == "ANN":
                row_mad = np.mean(np.abs(a[ok] - b[ok])) if ok.sum() >= 20 else np.nan
                if np.isfinite(r):
                    r_ann.append(r)
        a, b = gs["ANN"][iu], cs["ANN"][iu]
        dl = np.nanmean(a[late] - b[late]) if np.isfinite(a[late]).any() and np.isfinite(b[late]).any() else np.nan
        flag = "" if row[1] == "" else ("low" if float(row[1]) < 0.7 or (np.isfinite(dl) and abs(dl) > 1.0) else "ok")
        tchk.append(row + [fmt(row_mad, 2), fmt(dl, 2), flag])
    csd = {s_: base_sd(cs[s_], cy) for s_ in SEASONS}
    # station support of CRU TS: share of cell-months 1991-2020 without any station in reach (stn = 0), where the
    # analysis falls back to its climatology and anomalies are damped
    cg = CruGrid("tmp")
    cg.var = "stn"
    nos = np.zeros(cg.shape, "f8")
    for y in range(B0, B1 + 1):
        for m in range(1, 13):
            nos += (cg.month(y, m) == 0)
    nos = np.where(cru_valid, nos / 360.0, np.nan)
    nos_u = mpc.agg(nos, min_share=0.5)
    for iu in range(len(ids)):
        tchk[iu].append(fmt(nos_u[iu], 2))
    chk.append(["cru_ts_station_support", "share of cell-months 1991-2020 with no station in reach, per unit",
                f"{np.nanmedian(nos_u):.2f}", int(np.isfinite(nos_u).sum()),
                f"median across units; units above 0.5: {int((nos_u > 0.5).sum())}; units above 0.9: {int((nos_u > 0.9).sum())}"])
    # third reference: GISTEMP v4 land-only 250 km gridded anomalies (2 degree), to judge which series to trust
    gz = os.path.join(RAW, "gistemp250_GHCNv4.nc.gz")
    if os.path.exists(gz):
        import gzip, shutil
        os.makedirs(SCRATCH, exist_ok=True)
        with gzip.open(gz, "rb") as fi, open(os.path.join(SCRATCH, "gistemp250_GHCNv4.nc"), "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 24)
        gg = Grid(os.path.join(SCRATCH, "gistemp250_GHCNv4.nc"), "tempanomaly", vmin=-60.0, vmax=60.0)
        rg = process(gg, {"T": mT}, end=(2025, 12), max_fill_deg=0.0)
        xs = seasonal(rg["units"]["T"]["anom"], rg["months"], "mean", cy)["ANN"]
        rr_g, rr_c, of_g, of_c = [], [], [], []
        for iu, uid in enumerate(ids):
            x, a, b = xs[iu], gs["ANN"][iu], cs["ANN"][iu]
            ok = np.isfinite(x) & np.isfinite(a) & np.isfinite(b)
            if ok.sum() >= 30 and min(np.std(x[ok]), np.std(a[ok]), np.std(b[ok])) > 0:
                rgh, rcr = np.corrcoef(a[ok], x[ok])[0, 1], np.corrcoef(b[ok], x[ok])[0, 1]
                lt = [i for i in late if ok[i]]
                og = np.mean(a[lt] - x[lt]) if len(lt) >= 3 else np.nan
                oc = np.mean(b[lt] - x[lt]) if len(lt) >= 3 else np.nan
                rr_g.append(rgh); rr_c.append(rcr)
                if np.isfinite(og):
                    of_g.append(abs(og)); of_c.append(abs(oc))
                tchk[iu] += [fmt(rgh, 3), fmt(rcr, 3), fmt(og, 2), fmt(oc, 2)]
            else:
                tchk[iu] += ["", "", "", ""]
        rr_g, rr_c = np.array(rr_g), np.array(rr_c)
        chk.append(["t_units_vs_gistemp250", "GHCN_CAMS ANN anomalies 1982-2025", f"{np.median(rr_g):.3f}", int(rr_g.size),
                    f"median r across units with GISTEMP land coverage; 10th percentile {np.percentile(rr_g, 10):.3f}; units with r under 0.7: {int((rr_g < 0.7).sum())}; median absolute 2021-2025 offset {np.median(of_g):.2f} degC, 90th percentile {np.percentile(of_g, 90):.2f}"])
        chk.append(["t_units_vs_gistemp250", "CRU TS 4.10 ANN anomalies 1982-2025", f"{np.median(rr_c):.3f}", int(rr_c.size),
                    f"median r across the same units; 10th percentile {np.percentile(rr_c, 10):.3f}; units with r under 0.7: {int((rr_c < 0.7).sum())}; median absolute 2021-2025 offset {np.median(of_c):.2f} degC, 90th percentile {np.percentile(of_c, 90):.2f}; units where CRU TS has the higher r: {int((rr_c > rr_g).sum())}"])
    else:
        for row in tchk:
            row += ["", "", "", ""]
    # Main temperature series: CRU TS anomalies to 2025. Later seasons come from GHCN_CAMS after removing its
    # mean 2021-2025 offset against CRU TS for that unit and season, scaled with the GHCN_CAMS 1991-2020 spread.
    # A unit without CRU TS cells keeps the plain GHCN_CAMS series.
    n_c = n_g = n_adj = 0
    for s_ in SEASONS:
        with np.errstate(invalid="ignore"):
            d = gs[s_][:, late] - cs[s_][:, late]
            off = np.where(np.isfinite(d).sum(axis=1) >= 3, np.nanmean(np.where(np.isfinite(d), d, np.nan), axis=1), np.nan)
        for iu, uid in enumerate(ids):
            if not np.isfinite(nrm[s_][iu]):
                continue
            for iy, y in enumerate(years):
                a = cs[s_][iu, iy] if iy < len(cy) else np.nan
                if np.isfinite(a) and np.isfinite(csd[s_][iu]):
                    sdv, src = csd[s_][iu], S_CRU; n_c += 1
                else:
                    a = an_s[s_][iu, iy]
                    if not np.isfinite(a):
                        continue
                    sdv = sd[s_][iu]          # GHCN_CAMS anomalies are scaled with the GHCN_CAMS spread
                    if iy >= len(cy) and np.isfinite(off[iu]):
                        a = a - off[iu]; n_adj += 1
                    else:
                        n_g += 1
                    src = S_T
                z = a / sdv if (np.isfinite(sdv) and sdv >= MIN_SD) else np.nan
                wstate.writerow([uid, y, s_, "t", fmt(nrm[s_][iu] + a, 2), fmt(a, 2), fmt(z, 2), src]); nstate += 1
                k = (uid, "t"); sp = span.get(k)
                span[k] = (y, y) if sp is None else (min(sp[0], y), max(sp[1], y))
    log("t rows: CRU TS", n_c, "GHCN_CAMS offset-adjusted", n_adj, "GHCN_CAMS plain", n_g)
    # the series first planned, GHCN_CAMS for every year, kept as an alternative file
    write_csv(f"{OUT}/state_unit_season_t_ghcncams.csv", HDR,
              state_rows(ids, "t", an_s, nrm, sd, years, lambda s_, y: S_T))
    write_csv(f"{OUT}/clim_unit_month_t_ghcncams.csv", ["unit_id", "month", "var", "value", "base_period", "source_id"],
              ([uid, m + 1, "t", fmt(U["clim"][iu][m], 2), BASE, S_T] for iu, uid in enumerate(ids)
               if np.isfinite(U["clim"][iu]).all() for m in range(12)))
    cru_ann = annual_from_monthly(rc["box"]["global"], rc["months"], cy)
    gi = read_gistemp("gistemp_GLB.Ts.csv")
    r, n = corr(cru_ann, [gi.get(y, np.nan) for y in cy])
    chk.append(["global_land_t_vs_gistemp", "CRU TS 4.10 against GISTEMP v4 station-only J-D", f"{r:.3f}", n, "annual means 1982 to 2025"])
    write_csv(f"{OUT}/t_state_check.csv",
              ["unit_id", "r_ann", "r_djf", "r_jja", "mean_abs_diff_ann_degc", "ghcn_minus_cru_2021_2025_degc", "agreement",
               "cru_no_station_share", "r_ann_ghcn_vs_gistemp", "r_ann_cru_vs_gistemp", "ghcn_minus_gistemp_2021_2025_degc", "cru_minus_gistemp_2021_2025_degc"], tchk)
    r_ann = np.array(r_ann)
    n_low = sum(1 for r in tchk if r[6] == "low")
    chk.append(["t_ghcn_cams_vs_cru_ts_units", "ANN anomalies 1982-2025", f"{np.median(r_ann):.3f}", int(r_ann.size),
                f"median r across terrestrial units; 10th percentile r {np.percentile(r_ann, 10):.3f}; units flagged low (r under 0.7 or 2021-2025 mean offset above 1 degC): {n_low}"])
    for uid, d in U["fallback"].items():
        fb_rows.append([uid, "t", "nearest valid data cell (anomalies GHCN_CAMS)", d, S_T])
    ncell = {(uid, "t"): int(mpc.n_cells[iu]) if t_src[iu] == S_CRU else int(U["n_cells"][iu]) for iu, uid in enumerate(ids)}

    # ---- precipitation
    U = rp["units"]["T"]
    ids = U["ids"]
    months = list(rp["months"])
    anom = U["anom"].copy()
    fg = Grid("gpcc_firstguess_1x1.nc", "precip", vmin=0.0, vmax=8000.0)
    fg_last = fg.last()
    fg_months = months_between((2012, 1), fg_last)
    fg_abs, fg_map = unit_abs(fg, mT, fg_months, max_fill_deg=2.0)
    fg_anom = fg_abs - U["clim"][:, [m - 1 for (_, m) in fg_months]]
    extra = [ym for ym in fg_months if ym > p_last_full]
    fgpos = {ym: k for k, ym in enumerate(fg_months)}
    if extra:
        months = months + extra
        anom = np.concatenate([anom, fg_anom[:, [fgpos[ym] for ym in extra]]], axis=1)
    years = list(range(Y0, months[-1][0] + 1))
    an_s = seasonal(anom, months, "sum", years)
    nrm = clim_season(U["clim"], "sum")
    sd = {s: base_sd(an_s[s], years) for s in SEASONS}
    extra_set = set(extra)

    def p_src(s, y):
        keys = [((y - 1, 12) if (s == "DJF" and m == 12) else (y, m)) for m in SEASONS[s]]
        return S_PFG if any(k in extra_set for k in keys) else S_PFULL

    for r in note_span(state_rows(ids, "p", an_s, nrm, sd, years, p_src, percent=True), "p"):
        wstate.writerow(r); nstate += 1
    for iu, uid in enumerate(ids):
        c = U["clim"][iu]
        if not np.isfinite(c).all():
            continue
        c = np.maximum(c, 0.0)
        for m in range(12):
            clim_rows.append([uid, m + 1, "p", fmt(c[m], 1), BASE, S_PFULL])
        cv = (c.std(ddof=0) / c.mean() * 100.0) if c.mean() > 0 else np.nan
        base_rows += [[uid, "p_ann", fmt(c.sum(), 1), "mm", BASE, S_PFULL],
                      [uid, "p_wettest_month", fmt(c.max(), 1), "mm", BASE, S_PFULL],
                      [uid, "p_driest_month", fmt(c.min(), 1), "mm", BASE, S_PFULL],
                      [uid, "p_seasonality", fmt(cv, 1), "percent", BASE, S_PFULL]]
    for uid, d in U["fallback"].items():
        fb_rows.append([uid, "p", "nearest valid data cell", d, S_PFULL])
    ncell.update({(uid, "p"): int(U["n_cells"][iu]) for iu, uid in enumerate(ids)})
    # agreement of first guess with full data on the overlap (seasonal totals per unit, 2013 to last full year)
    ov_years = list(range(2013, p_last_full[0] + 1))
    fgs = seasonal(fg_anom, fg_months, "sum", ov_years)
    fus = seasonal(U["anom"], rp["months"], "sum", ov_years)
    for s in ("SON", "ANN"):
        rs, bias = [], []
        for iu in range(len(ids)):
            a, b = fgs[s][iu], fus[s][iu]
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() >= 8 and np.std(a[ok]) > 0 and np.std(b[ok]) > 0:
                rs.append(np.corrcoef(a[ok], b[ok])[0, 1])
                if nrm[s][iu] >= 10:
                    bias.append(np.mean(a[ok] - b[ok]) / nrm[s][iu] * 100.0)
        chk.append(["gpcc_firstguess_vs_full", f"{s} unit totals", f"{np.median(rs):.3f}", len(rs),
                    f"median r across units; 10th percentile r {np.percentile(rs, 10):.3f}; median bias {np.median(bias):.1f} percent of normal, 10th to 90th percentile {np.percentile(bias, 10):.1f} to {np.percentile(bias, 90):.1f}"])

    # ---- SST
    hr = Grid("oisst_highres_ltm_1991-2020.nc", "sst", vmin=-3.0, vmax=45.0)
    hr_clim = np.stack([np.ma.filled(hr.v[m].astype("f4"), np.nan) for m in range(12)])
    hr_clim[np.abs(hr_clim) > 1e30] = np.nan
    hr_valid = np.isfinite(hr_clim).all(axis=0)
    mp25 = Mapping(mM25, hr, hr_valid, max_fill_deg=1.0)
    hclim = np.stack([mp25.agg(hr_clim[m], min_share=0.999) for m in range(12)], axis=1)
    UO, UE = ro["units"]["M"], re_["units"]["M"]
    ids = UO["ids"]
    assert ids == mM25.ids == UE["ids"]
    anchor = hclim.copy()
    anchor_src = [S_OIHR] * len(ids)
    for iu in range(len(ids)):
        if not np.isfinite(anchor[iu]).all():
            if np.isfinite(UO["clim"][iu]).all():
                anchor[iu], anchor_src[iu] = UO["clim"][iu], S_OI1
            elif np.isfinite(UE["clim"][iu]).all():
                anchor[iu], anchor_src[iu] = UE["clim"][iu], S_ERSST
    years = list(range(Y0, er_last[0] + 1))
    nrm = clim_season(anchor, "mean")
    ao = seasonal(UO["anom"], ro["months"], "mean", years)
    ae = seasonal(UE["anom"], re_["months"], "mean", years)
    sdo = {s: base_sd(ao[s], years) for s in SEASONS}
    sde = {s: base_sd(ae[s], years) for s in SEASONS}
    # spliced main series: OISST v2 1 degree while it has the complete season, ERSSTv5 afterwards
    n_o = n_e = 0
    for s in SEASONS:
        for iu, uid in enumerate(ids):
            if not np.isfinite(nrm[s][iu]):
                continue
            for iy, y in enumerate(years):
                if np.isfinite(ao[s][iu, iy]) and np.isfinite(sdo[s][iu]):
                    a, sdv, src = ao[s][iu, iy], sdo[s][iu], S_OI1; n_o += 1
                elif np.isfinite(ae[s][iu, iy]) and np.isfinite(sde[s][iu]):
                    a, sdv, src = ae[s][iu, iy], sde[s][iu], S_ERSST; n_e += 1
                else:
                    continue
                z = a / sdv if sdv >= MIN_SD else np.nan
                wstate.writerow([uid, y, s, "sst", fmt(nrm[s][iu] + a, 2), fmt(a, 2), fmt(z, 2), src]); nstate += 1
                k = (uid, "sst"); sp = span.get(k)
                span[k] = (y, y) if sp is None else (min(sp[0], y), max(sp[1], y))
    fstate.close()
    log("wrote", state_path, nstate, "rows; sst rows from OISST", n_o, "from ERSST", n_e)
    # homogeneous alternative: ERSSTv5 for every year
    write_csv(f"{OUT}/state_unit_season_sst_ersst.csv", HDR,
              state_rows(ids, "sst", ae, nrm, sde, years, lambda s, y: S_ERSST))
    # agreement of the two SST sources per unit on the overlap
    rs, ratio, per_unit = [], [], []
    for iu, uid in enumerate(ids):
        row = [uid]
        for s in ("ANN", "DJF", "JJA"):
            a, b = ao[s][iu], ae[s][iu]
            ok = np.isfinite(a) & np.isfinite(b)
            r = np.corrcoef(a[ok], b[ok])[0, 1] if ok.sum() >= 20 and np.std(a[ok]) > 0 and np.std(b[ok]) > 0 else np.nan
            row.append(fmt(r, 3))
            if s == "ANN" and np.isfinite(r):
                rs.append(r)
                if sdo[s][iu] > 0:
                    ratio.append(sde[s][iu] / sdo[s][iu])
        row += [fmt(sdo["ANN"][iu], 3), fmt(sde["ANN"][iu], 3), int(UO["n_cells"][iu]), int(UE["n_cells"][iu])]
        per_unit.append(row)
    write_csv(f"{OUT}/sst_splice_check.csv",
              ["unit_id", "r_ann", "r_djf", "r_jja", "sd_ann_oisst", "sd_ann_ersst", "n_cells_oisst_1deg", "n_cells_ersst_2deg"], per_unit)
    chk.append(["sst_ersst_vs_oisst_units", "ANN anomalies 1982-2022", f"{np.median(rs):.3f}", len(rs),
                f"median r across marine units; 10th percentile r {np.percentile(rs, 10):.3f}; units with r under 0.7: {int((np.array(rs) < 0.7).sum())}; median sd ratio ERSST to OISST {np.median(ratio):.2f}"])
    for iu, uid in enumerate(ids):
        c = anchor[iu]
        if not np.isfinite(c).all():
            continue
        for m in range(12):
            clim_rows.append([uid, m + 1, "sst", fmt(c[m], 2), BASE, anchor_src[iu]])
        base_rows += [[uid, "sst_mean_ann", fmt(c.mean(), 2), "degC", BASE, anchor_src[iu]],
                      [uid, "sst_warmest_month", fmt(c.max(), 2), "degC", BASE, anchor_src[iu]],
                      [uid, "sst_coldest_month", fmt(c.min(), 2), "degC", BASE, anchor_src[iu]]]
    for src, U_, lab in ((S_OI1, UO, "sst anomalies OISST 1 degree"), (S_ERSST, UE, "sst anomalies ERSSTv5")):
        for uid, d in U_["fallback"].items():
            fb_rows.append([uid, "sst", "nearest valid data cell (" + lab + ")", d, src])
    for uid, d in mp25.fallback.items():
        fb_rows.append([uid, "sst", "nearest valid data cell (normals OISST 0.25 degree)", d, S_OIHR])
    ncell.update({(uid, "sst"): int(UO["n_cells"][iu]) for iu, uid in enumerate(ids)})

    # ---- remaining tables
    write_csv(f"{OUT}/clim_unit_month.csv", ["unit_id", "month", "var", "value", "base_period", "source_id"], clim_rows)
    write_csv(f"{OUT}/baseline_unit.csv", ["unit_id", "var", "value", "unit", "period", "source_id"], base_rows)
    for (uid, var), n in sorted(ncell.items()):
        sp = span.get((uid, var))
        cov_rows.append([uid, var, n if sp else 0, sp[0] if sp else "", sp[1] if sp else ""])
    write_csv(f"{OUT}/coverage.csv", ["unit_id", "var", "n_cells", "first_year", "last_year"], cov_rows)
    write_csv(f"{OUT}/fallback_units.csv", ["unit_id", "var", "method", "distance_deg", "source_id"], fb_rows)
    chk.append(["ghcn_cams_out_of_range", "monthly values outside -80 to 50 degC set to missing", str(t_dropped), "", ""])
    chk.append(["last_months", "t / p full / p first guess / oisst 1deg / ersst",
                f"{t_last} / {p_last_full} / {fg_last} / {oi_last} / {er_last}", "", ""])
    write_csv(f"{OUT}/checks.csv", ["check", "against", "value", "n", "notes"], chk)
    for c in chk:
        print(c)


if __name__ == "__main__":
    main()

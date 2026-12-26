#!/usr/bin/env python3
"""MICA with CRU TS 4.10 temperature (spec/预注册 菌群监测.md, section 7).
1982-2025 CRU TS monthly unit means; from 2026 GHCN_CAMS minus the unit's own 2021-2025 mean difference for that calendar month.
Everything else (moisture, breakpoints, response function, seasons, z) is M2_mica.py unchanged."""
import os, sys, gzip, shutil
import numpy as np, netCDF4 as nc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import M2_mica as M
ROOT = M.ROOT; SCR = "/tmp/b2cru"; os.makedirs(SCR, exist_ok=True)
DEC = ((1981, 1990), (1991, 2000), (2001, 2010), (2011, 2020), (2021, 2025))

uid, ym, Tg, W = M.monthly_zonal()
mz = np.load(f"{ROOT}/store/A/mask_0p5.npz", allow_pickle=True)
flat = mz["t_index"].astype(np.int32).ravel(); valid = flat >= 0; lab = flat[valid]; n_u = len(mz["t_ids"])
assert list(uid) == list(mz["t_ids"])
Tc = np.full_like(Tg, np.nan)
col = {(int(y), int(m)): j for j, (y, m, _) in enumerate(ym)}
for a, b in DEC:
    name = f"cru_ts4.10.{a}.{b}.tmp.dat.nc"; tmp = f"{SCR}/{name}"
    if not os.path.exists(tmp):
        with gzip.open(f"{ROOT}/raw/B2/cru/{name}.gz", "rb") as fi, open(tmp, "wb") as fo: shutil.copyfileobj(fi, fo, 1 << 24)
    ds = nc.Dataset(tmp); lat, lon = ds["lat"][:], ds["lon"][:]
    assert lat[0] < lat[-1] and abs(float(lon[0]) + 179.75) < 1e-6      # south first, -180 first: flip latitude to match the mask
    v = ds["tmp"]
    for i in range(v.shape[0]):
        y, m = a + i // 12, i % 12 + 1; j = col.get((y, m))
        if j is None: continue
        x = np.ma.filled(v[i].astype("f4"), np.nan)[::-1].ravel()[valid]; x[np.abs(x) > 1e30] = np.nan
        ok = np.isfinite(x); s = np.bincount(lab[ok], weights=x[ok].astype("f8"), minlength=n_u); n = np.bincount(lab[ok], minlength=n_u)
        Tc[:, j] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
    ds.close()
T = Tc.copy(); yrs, mon = ym[:, 0], ym[:, 1]
for m in range(1, 13):
    r = (mon == m) & (yrs >= 2021) & (yrs <= 2025); c26 = (mon == m) & (yrs > 2025)
    off = np.nanmean(Tg[:, r] - Tc[:, r], axis=1)
    if c26.any(): T[:, c26] = Tg[:, c26] - off[:, None]
no_cru = ~np.isfinite(Tc).any(axis=1) & np.isfinite(Tg).any(axis=1)
T[no_cru] = Tg[no_cru]
print("units without CRU, kept on GHCN_CAMS:", int(no_cru.sum()), list(uid[no_cru])[:20])
print("monthly r CRU vs GHCN %.4f; mean diff 2021-2025 GHCN-CRU %.2f, 1991-2020 %.2f" % (np.corrcoef(Tg[np.isfinite(Tg) & np.isfinite(Tc)], Tc[np.isfinite(Tg) & np.isfinite(Tc)])[0, 1],
      np.nanmean((Tg - Tc)[:, (yrs >= 2021) & (yrs <= 2025)]), np.nanmean((Tg - Tc)[:, (yrs >= 1991) & (yrs <= 2020)])))
M.monthly_zonal = lambda: (uid, ym, T.astype(np.float32), W)
M.SRC_T = "M2-S006"
M.main()

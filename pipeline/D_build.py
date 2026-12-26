"""Lane D: zonal statistics of static baseline layers per ecoregion unit.
All overlays are done on the ETOPO 2022 60 arc-second grid, where lane A polygons were
burned by pipeline/D_rasterize_units.py. Area weights are cos(latitude).
Usage: python3 -I pipeline/D_build.py <work_dir>
Reads raw/D/*, writes store/D/baseline_unit.csv, koppen_unit.csv, coverage.csv."""
import sys, csv, numpy as np, netCDF4 as nc, rasterio
from rasterio.windows import Window
from scipy import ndimage

ROOT = '/opt/eco'; RAW = ROOT + '/raw/D'; OUT = ROOT + '/store/D'; WORK = sys.argv[1]
H, W, B = 10800, 21600, 600
t_idx = np.load(WORK + '/t60_idx.npy', mmap_mode='r'); t_ids = open(WORK + '/t60_ids.txt').read().split('\n')
m_idx = np.load(WORK + '/m60_idx.npy', mmap_mode='r'); m_ids = open(WORK + '/m60_ids.txt').read().split('\n')
nt, nm = len(t_ids), len(m_ids)
wrow = np.cos(np.radians(90.0 - (np.arange(H) + 0.5) / 60.0))

def northup(path, var):
    d = nc.Dataset(path); v = d.variables[var]
    a = np.ma.filled(v[0, 0].astype('float32'), np.nan)
    lat = d.variables['lat'][:]; d.close()
    return a[::-1] if lat[0] < lat[-1] else a

def nearest_fill(a, maxdist):
    bad = ~np.isfinite(a)
    dist, (ii, jj) = ndimage.distance_transform_edt(bad, return_indices=True)
    f = a[ii, jj].copy(); f[dist > maxdist] = np.nan
    return f

woa = {'salinity': northup(RAW + '/woa/woa23_decav91C0_s00_01.nc', 's_an'),
       'o2_surface': northup(RAW + '/woa/woa23_all_o00_01.nc', 'o_an'),
       'nitrate_surface': northup(RAW + '/woa/woa23_all_n00_01.nc', 'n_an')}
chl = np.load(WORK + '/chl_mean.npy')
fields = {k: (v, 60) for k, v in woa.items()}; fields['chl_mean'] = (chl, 15)
fields_fill = {k: (nearest_fill(v, 3.0 if f == 60 else 8.0), f) for k, (v, f) in fields.items()}

# accumulators
TAGS = ['full', 'any', 'pos']   # land definitions tried in this order
T = {k: np.zeros(nt) for k in ['w_all'] + ['w_' + t for t in TAGS] + ['sz_' + t for t in TAGS]}
tmin = {k: np.full(nt, np.inf) for k in TAGS}; tmax = {k: np.full(nt, -np.inf) for k in TAGS}
tn = {k: np.zeros(nt, 'int64') for k in TAGS}
khist = np.zeros(nt * 31)
# elev_min is taken over land pixels that also have a SoilGrids value (removes lake beds, fjords and coastal water)
soil_valid = np.isfinite(np.load(WORK + '/soil_phh2o.npy'))
tmin_soil = np.full(nt, np.inf); tn_soil = np.zeros(nt, 'int64')
M = {k: np.zeros(nm) for k in ['w_all', 'w_sea', 'sdepth', 'sshelf']}; mn_sea = np.zeros(nm, 'int64')
F = {k: {'s': np.zeros(nm), 'w': np.zeros(nm), 'sf': np.zeros(nm), 'wf': np.zeros(nm), 'n': np.zeros(nm, 'int64')} for k in fields}

et = nc.Dataset(RAW + '/etopo/ETOPO_2022_v1_60s_N90W180_surface.nc'); zvar = et.variables['z']
assert et.variables['lat'][0] < et.variables['lat'][-1]
kop = rasterio.open(RAW + '/koppen/koppen_geiger_1991_2020_0p00833333.tif')
for r0 in range(0, H, B):
    z = np.ma.filled(zvar[H - r0 - B:H - r0, :], np.nan)[::-1].astype('float32')
    k = kop.read(1, window=Window(0, 2 * r0, 2 * W, 2 * B))
    w2 = np.broadcast_to(wrow[r0:r0 + B, None], (B, W))
    k4 = [k[a::2, b::2] for a in (0, 1) for b in (0, 1)]
    land_any = (k4[0] > 0) | (k4[1] > 0) | (k4[2] > 0) | (k4[3] > 0)
    land_full = (k4[0] > 0) & (k4[1] > 0) & (k4[2] > 0) & (k4[3] > 0)
    # terrestrial
    u = np.asarray(t_idx[r0:r0 + B]); inu = u >= 0
    if inu.any():
        T['w_all'] += np.bincount(u[inu], weights=w2[inu], minlength=nt)
        for tag, sel in (('full', inu & land_full), ('any', inu & land_any), ('pos', inu & (z > 0))):
            if not sel.any(): continue
            us = u[sel]; zs = z[sel]; ws = w2[sel]
            T['w_' + tag] += np.bincount(us, weights=ws, minlength=nt)
            T['sz_' + tag] += np.bincount(us, weights=ws * zs, minlength=nt)
            tn[tag] += np.bincount(us, minlength=nt)
            lab = np.where(sel, u + 1, 0); pres = np.unique(us) + 1
            tmin[tag][pres - 1] = np.minimum(tmin[tag][pres - 1], ndimage.minimum(z, lab, pres))
            tmax[tag][pres - 1] = np.maximum(tmax[tag][pres - 1], ndimage.maximum(z, lab, pres))
        sv = np.repeat(np.repeat(soil_valid[r0 // 3:(r0 + B) // 3], 3, axis=0), 3, axis=1)
        sel = inu & land_full & sv
        if sel.any():
            lab = np.where(sel, u + 1, 0); pres = np.unique(u[sel]) + 1
            tmin_soil[pres - 1] = np.minimum(tmin_soil[pres - 1], ndimage.minimum(z, lab, pres))
            tn_soil += np.bincount(u[sel], minlength=nt)
        for kk in k4:
            sel = inu & (kk > 0)
            if sel.any():
                khist += np.bincount(u[sel].astype('int64') * 31 + kk[sel], weights=w2[sel] * 0.25, minlength=nt * 31)
    # marine
    um = np.asarray(m_idx[r0:r0 + B]); inm = um >= 0
    if inm.any():
        M['w_all'] += np.bincount(um[inm], weights=w2[inm], minlength=nm)
        sea = inm & (z < 0) & ~land_full
        if sea.any():
            us = um[sea]; ws = w2[sea]; dep = -z[sea]
            M['w_sea'] += np.bincount(us, weights=ws, minlength=nm)
            M['sdepth'] += np.bincount(us, weights=ws * dep, minlength=nm)
            M['sshelf'] += np.bincount(us, weights=ws * (dep < 200.0), minlength=nm)
            mn_sea += np.bincount(us, minlength=nm)
        for name in fields:
            for store, src in (('', fields), ('f', fields_fill)):
                a, f = src[name]
                val = np.repeat(np.repeat(a[r0 // f:(r0 + B) // f], f, axis=0), f, axis=1)
                sel = inm & np.isfinite(val)
                if sel.any():
                    F[name]['s' + store] += np.bincount(um[sel], weights=w2[sel] * val[sel], minlength=nm)
                    F[name]['w' + store] += np.bincount(um[sel], weights=w2[sel], minlength=nm)
                    if store == '': F[name]['n'] += np.bincount(um[sel], minlength=nm)
    print('band', r0, flush=True)
et.close(); kop.close()

# soil on 0.05 degree grid, 3x3 sub-pixel membership
SOIL = {'soil_ph': 'phh2o', 'soil_soc': 'soc', 'soil_clay': 'clay', 'soil_sand': 'sand', 'soil_n': 'nitrogen', 'soil_cec': 'cec'}
soil = {k: np.load(f'{WORK}/soil_{v}.npy') for k, v in SOIL.items()}
S = {k: {'s': np.zeros(nt), 'w': np.zeros(nt), 'n': np.zeros(nt, 'int64')} for k in SOIL}
w05 = np.broadcast_to(np.cos(np.radians(90.0 - (np.arange(3600) + 0.5) * 0.05))[:, None], (3600, 7200))
for a in range(3):
    for b in range(3):
        u = np.asarray(t_idx[a::3, b::3]); inu = u >= 0
        for k2, arr in soil.items():
            sel = inu & np.isfinite(arr)
            S[k2]['s'] += np.bincount(u[sel], weights=w05[sel] * arr[sel], minlength=nt)
            S[k2]['w'] += np.bincount(u[sel], weights=w05[sel], minlength=nt)
            S[k2]['n'] += np.bincount(u[sel], minlength=nt)
    print('soil offset', a, flush=True)
# unit weight on the same 0.05 grid basis: 9 sub-pixels each weighted by the 0.05 row weight (approximation of w_all)
soil_tot = np.zeros(nt)
for a in range(3):
    for b in range(3):
        u = np.asarray(t_idx[a::3, b::3]); inu = u >= 0
        soil_tot += np.bincount(u[inu], weights=w05[inu], minlength=nt)

# cropland 0.025 degree (GLAD 2019 epoch), sampled at pixel centres
with rasterio.open(RAW + '/landuse/Global_cropland_3km_2019.tif') as s:
    c = s.read(1); tr = s.transform
ci = np.floor((90.0 - (tr.f + tr.e * (np.arange(c.shape[0]) + 0.5))) * 60.0).astype(int)
cj = np.floor(((tr.c + tr.a * (np.arange(c.shape[1]) + 0.5)) + 180.0) * 60.0).astype(int)
cj = np.clip(cj, 0, W - 1)
wc = np.cos(np.radians(tr.f + tr.e * (np.arange(c.shape[0]) + 0.5)))
C = {'s': np.zeros(nt), 'w': np.zeros(nt), 'n': np.zeros(nt, 'int64')}
for i0 in range(0, c.shape[0], 400):
    rows = ci[i0:i0 + 400]
    u = np.asarray(t_idx[rows.min():rows.max() + 1])[rows - rows.min()][:, cj]
    v = c[i0:i0 + 400]; sel = (u >= 0) & (v <= 100)
    ww = np.broadcast_to(wc[i0:i0 + 400, None], v.shape)
    C['s'] += np.bincount(u[sel], weights=ww[sel] * v[sel] / 100.0, minlength=nt)
    C['w'] += np.bincount(u[sel], weights=ww[sel], minlength=nt)
    C['n'] += np.bincount(u[sel], minlength=nt)
crop_cov = np.where(T['w_all'] > 0, (C['w'] * 0.025 ** 2) / np.maximum(T['w_all'] * (1 / 60.0) ** 2, 1e-12), 0)

legend = {}
for line in open(RAW + '/koppen/legend.txt', encoding='utf-8'):
    p = line.strip().split()
    if len(p) > 2 and p[0].endswith(':') and p[0][:-1].isdigit(): legend[int(p[0][:-1])] = p[1]
assert len(legend) == 30, legend

rows, cov, krows = [], [], []
def add(uid, var, value, unit, period, sid): rows.append([uid, var, value, unit, period, sid])
for i, uid in enumerate(t_ids):
    tag = next((t for t in TAGS if tn[t][i] > 0), None)
    if tag:
        add(uid, 'elev_mean', round(T['sz_' + tag][i] / T['w_' + tag][i], 1), 'm', 'static', 'D-S001')
        add(uid, 'elev_min', round(float(tmin_soil[i] if tn_soil[i] > 0 else tmin[tag][i]), 1), 'm', 'static', 'D-S001')
        add(uid, 'elev_max', round(float(tmax[tag][i]), 1), 'm', 'static', 'D-S001')
        cov.append([uid, 'elev', int(tn[tag][i]), round(T['w_' + tag][i] / T['w_all'][i], 4), {'full': 'land_pixels_60s', 'any': 'partly_land_pixels_60s', 'pos': 'pixels_above_sea_level_60s'}[tag]])
        cov.append([uid, 'elev_min', int(tn_soil[i] if tn_soil[i] > 0 else tn[tag][i]), '', 'land_pixels_with_soil_value_60s' if tn_soil[i] > 0 else 'same_as_elev'])
    for k2 in SOIL:
        if S[k2]['w'][i] > 0:
            unit = {'soil_ph': 'pH', 'soil_soc': 'g per kg', 'soil_clay': 'percent', 'soil_sand': 'percent', 'soil_n': 'g per kg', 'soil_cec': 'cmol(c) per kg'}[k2]
            add(uid, k2, round(S[k2]['s'][i] / S[k2]['w'][i], 2), unit, 'static', 'D-S002')
            cov.append([uid, k2, int(S[k2]['n'][i]), round(min(1.0, S[k2]['w'][i] / max(soil_tot[i], 1e-12)), 4), 'cells_0p05_subpixel_3x3'])
    h = khist[i * 31:(i + 1) * 31]; tot = h[1:].sum()
    if tot > 0:
        d = int(np.argmax(h[1:])) + 1
        add(uid, 'koppen_dominant', legend[d], 'class code', '1991-2020', 'D-S003')
        add(uid, 'koppen_share', round(h[d] / tot, 4), 'share 0 to 1', '1991-2020', 'D-S003')
        cov.append([uid, 'koppen', '', round(tot / T['w_all'][i], 4) if T['w_all'][i] > 0 else '', 'pixels_30s'])
        for kc in np.argsort(-h[1:]) + 1:
            sh = round(h[kc] / tot, 4)
            if sh > 0: krows.append([uid, legend[int(kc)], sh])
    if C['w'][i] > 0 and crop_cov[i] >= 0.8:
        add(uid, 'cropland_share', round(C['s'][i] / C['w'][i], 4), 'share 0 to 1', '2016-2019', 'D-S004')
        cov.append([uid, 'cropland_share', int(C['n'][i]), round(min(1.0, crop_cov[i]), 4), 'pixel_centres_0p025'])
PER = {'salinity': ('PSU', '1991-2020', 'D-S005', 2), 'o2_surface': ('umol per kg', '1965-2022', 'D-S006', 1),
       'nitrate_surface': ('umol per kg', '1965-2022', 'D-S007', 2), 'chl_mean': ('mg m-3', '2003-2021', 'D-S008', 3)}
for i, uid in enumerate(m_ids):
    if M['w_sea'][i] > 0:
        add(uid, 'depth_mean', round(M['sdepth'][i] / M['w_sea'][i], 1), 'm', 'static', 'D-S001')
        add(uid, 'shelf_share', round(M['sshelf'][i] / M['w_sea'][i], 4), 'share 0 to 1', 'static', 'D-S001')
        cov.append([uid, 'depth', int(mn_sea[i]), round(M['w_sea'][i] / M['w_all'][i], 4), 'sea_pixels_60s'])
    for name, (unit, per, sid, nd) in PER.items():
        f = F[name]
        if f['w'][i] > 0:
            add(uid, name, round(f['s'][i] / f['w'][i], nd), unit, per, sid)
            cov.append([uid, name, int(f['n'][i]), round(f['w'][i] / M['w_all'][i], 4), 'direct'])
        elif f['wf'][i] > 0:
            add(uid, name, round(f['sf'][i] / f['wf'][i], nd), unit, per, sid)
            cov.append([uid, name, 0, 0.0, 'nearest_cell_fill'])
for fn, hdr, data in (('baseline_unit.csv', ['unit_id', 'var', 'value', 'unit', 'period', 'source_id'], rows),
                      ('koppen_unit.csv', ['unit_id', 'koppen_class', 'share'], krows),
                      ('coverage.csv', ['unit_id', 'var', 'n_cells', 'coverage_share', 'method'], cov)):
    with open(f'{OUT}/{fn}', 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh); wr.writerow(hdr); wr.writerows(data)
    print(fn, len(data))

#!/usr/bin/env python3
"""Lane C fire tables.
fire_country_year.csv: GWIS country profile API (MODIS MCD64A1 burned area, 2002-2025), ba_area_ha / 100 = km2.
fire_unit_year.csv: GFED4.1s monthly burned fraction x grid cell area summed per year (1997-2016) and per lane A unit (needs store/A/mask_0p25.npz).
Also saves the annual 0.25 degree burned-area grids to store/C/gfed4s_burned_km2_0p25_1997_2016.npz so the unit table can be rebuilt later.
Run: python3 -I pipeline/C_build_fire.py"""
import csv, glob, json, os, sys
import numpy as np
ROOT = '/opt/eco'
# ---- country x year ----
rows = []
for fn in sorted(glob.glob(f'{ROOT}/raw/C/fire/gwis_api/banfyear_*.json')):
    d = json.load(open(fn))
    for r in d['banfyear']:
        if r.get('ba_area_ha') is None: continue
        rows.append((d['iso3'], int(r['year']), round(float(r['ba_area_ha']) / 100.0, 2)))
rows.sort()
with open(f'{ROOT}/store/C/fire_country_year.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['country_iso3', 'year', 'burned_km2', 'source_id'])
    for r in rows: w.writerow([*r, 'C-S004'])
print('fire_country_year rows', len(rows), 'countries', len({r[0] for r in rows}), 'years', min(r[1] for r in rows), max(r[1] for r in rows))

# ---- GFED4.1s annual grids ----
import h5py
grid_fn = f'{ROOT}/store/C/gfed4s_burned_km2_0p25_1997_2016.npz'
years = list(range(1997, 2017))
if not os.path.exists(grid_fn):
    ann = np.zeros((len(years), 720, 1440), dtype=np.float32)
    for i, y in enumerate(years):
        with h5py.File(f'{ROOT}/raw/C/fire/gfed4s/GFED4.1s_{y}.hdf5', 'r') as h:
            area = h['ancill/grid_cell_area'][:] / 1e6       # m2 -> km2
            for m in range(1, 13):
                ann[i] += h[f'burned_area/{m:02d}/burned_fraction'][:] * area
            if i == 0:
                lat = h['lat'][:, 0]; lon = h['lon'][0, :]; cell_km2 = area.astype(np.float32)
    np.savez_compressed(grid_fn, burned_km2=ann, years=np.array(years), lat=lat, lon=lon, cell_area_km2=cell_km2)
z = np.load(grid_fn)
ann = z['burned_km2']; cell = z['cell_area_km2']
print('GFED4.1s global burned area Mkm2 by year:', {int(y): round(float(ann[i].sum()) / 1e6, 2) for i, y in enumerate(z['years'])})

mask_fn = f'{ROOT}/store/A/mask_0p25.npz'
if os.path.exists(mask_fn):
    m = np.load(mask_fn, allow_pickle=True)
    t_index = m['t_index']; t_ids = [str(x) for x in m['t_ids']]
    assert t_index.shape == (720, 1440), t_index.shape
    valid = t_index >= 0
    idx = t_index[valid].astype(np.int64)
    unit_area = np.bincount(idx, weights=cell[valid].astype(np.float64), minlength=len(t_ids))
    out = []
    for i, y in enumerate(z['years']):
        b = np.bincount(idx, weights=ann[i][valid].astype(np.float64), minlength=len(t_ids))
        for k, uid in enumerate(t_ids):
            if unit_area[k] <= 0: continue
            out.append((uid, int(y), round(float(b[k]), 2), round(float(b[k] / unit_area[k]), 5)))
    with open(f'{ROOT}/store/C/fire_unit_year.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['unit_id', 'year', 'burned_km2', 'burned_frac', 'source_id'])
        for r in out: w.writerow([*r, 'C-S005'])
    print('fire_unit_year rows', len(out), 'units', len({r[0] for r in out}))
else:
    print('lane A mask not found; fire_unit_year.csv not built (annual grids saved)')

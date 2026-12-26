"""Lane D: long-term mean of MODIS Aqua monthly chlorophyll-a (ERDDAP erdMH1chlamday, stride 6).
Usage: python3 -I pipeline/D_prep_chl.py <chl_dir> <work_dir>"""
import sys, glob, numpy as np, netCDF4 as nc
d, work = sys.argv[1], sys.argv[2]
s = None; n = None; nm = 0; lat = lon = None; years = []
for f in sorted(glob.glob(d + '/erdMH1chlamday_*_stride6.nc')):
    ds = nc.Dataset(f)
    v = ds.variables['chlorophyll']
    if lat is None:
        lat = ds.variables['latitude'][:].data; lon = ds.variables['longitude'][:].data
        s = np.zeros((len(lat), len(lon)), 'float64'); n = np.zeros_like(s, dtype='int32')
    for t in range(v.shape[0]):
        a = np.ma.filled(v[t].astype('float32'), np.nan)
        ok = np.isfinite(a) & (a > 0)
        s[ok] += a[ok]; n[ok] += 1; nm += 1
    years.append(f.split('_')[-2]); ds.close()
m = np.where(n >= 12, s / np.maximum(n, 1), np.nan).astype('float32')   # at least 12 monthly values
if lat[0] < lat[-1]:
    m = m[::-1]; n = n[::-1]; lat = lat[::-1]
np.save(work + '/chl_mean.npy', m); np.save(work + '/chl_n.npy', n)
print('months', nm, 'years', years[0], years[-1], 'shape', m.shape, 'lat', lat[0], lat[-1], 'lon', lon[0], lon[-1],
      'valid', int(np.isfinite(m).sum()), 'median', float(np.nanmedian(m)))

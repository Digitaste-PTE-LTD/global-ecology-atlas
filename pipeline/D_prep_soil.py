"""Lane D: reproject SoilGrids 2.0 5000 m topsoil (0-5 cm) rasters from Homolosine to a
0.05 degree WGS84 grid (average resampling) and apply ISRIC conversion factors.
Usage: python3 -I pipeline/D_prep_soil.py <raw_soil_dir> <work_dir>"""
import sys, numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
src_dir, work = sys.argv[1], sys.argv[2]
# conversion factors from ISRIC SoilGrids FAQ (divide mapped integer by factor)
FACT = {'phh2o': 10.0, 'soc': 10.0, 'clay': 10.0, 'sand': 10.0, 'nitrogen': 100.0, 'cec': 10.0}
W, H = 7200, 3600
dst_tr = from_origin(-180.0, 90.0, 0.05, 0.05)
for v, f in FACT.items():
    with rasterio.open(f'{src_dir}/{v}_0-5cm_mean_5000.tif') as s:
        dst = np.full((H, W), np.nan, dtype='float32')
        reproject(source=rasterio.band(s, 1), destination=dst, src_transform=s.transform, src_crs=s.crs,
                  src_nodata=s.nodata, dst_transform=dst_tr, dst_crs='EPSG:4326', dst_nodata=np.nan,
                  resampling=Resampling.average, num_threads=1)
    dst = dst / f
    np.save(f'{work}/soil_{v}.npy', dst)
    ok = np.isfinite(dst)
    print(v, 'valid cells', int(ok.sum()), 'min', float(np.nanmin(dst)), 'median', float(np.nanmedian(dst)), 'max', float(np.nanmax(dst)), flush=True)

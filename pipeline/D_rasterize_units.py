"""Lane D: burn lane A unit polygons onto the ETOPO 2022 60 arc-second grid
(10800 x 21600, north-up, cell-registered) in latitude bands to keep memory low.
Usage: python3 -I pipeline/D_rasterize_units.py <gpkg> <out_prefix>
Writes <out_prefix>_idx.npy (int16, -1 = none) and <out_prefix>_ids.txt (unit_id per index)."""
import sys, numpy as np, geopandas as gpd
from rasterio.features import rasterize
from rasterio.transform import from_origin
gpkg, out = sys.argv[1], sys.argv[2]
g = gpd.read_file(gpkg)
assert 'unit_id' in g.columns, g.columns
g = g[['unit_id', 'geometry']].dropna(subset=['geometry']).reset_index(drop=True)
# burn large units first so small units are not overwritten
g['a'] = g.geometry.area
g = g.sort_values('a', ascending=False).reset_index(drop=True)
ids = g['unit_id'].tolist()
H, W, BAND = 10800, 21600, 1800
idx = np.full((H, W), -1, dtype='int16')
for r0 in range(0, H, BAND):
    top = 90.0 - r0 / 60.0
    bot = top - BAND / 60.0
    sub = g[(g.geometry.bounds.miny < top) & (g.geometry.bounds.maxy > bot)]
    if len(sub) == 0:
        continue
    tr = from_origin(-180.0, top, 1 / 60.0, 1 / 60.0)
    shapes = ((geom, i + 1) for i, geom in zip(sub.index, sub.geometry))
    band = rasterize(shapes, out_shape=(BAND, W), transform=tr, fill=0, dtype='int16', all_touched=False)
    idx[r0:r0 + BAND] = band - 1
    print('band', r0, 'units', len(sub), 'burned', int((band > 0).sum()), flush=True)
np.save(out + '_idx.npy', idx)
open(out + '_ids.txt', 'w').write('\n'.join(ids))
present = np.unique(idx[idx >= 0])
print('units', len(ids), 'with pixels', len(present), 'missing', [ids[i] for i in set(range(len(ids))) - set(present.tolist())][:40])

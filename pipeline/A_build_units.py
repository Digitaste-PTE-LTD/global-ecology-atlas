#!/usr/bin/env python3
"""Lane A step 1: ecoregion units, simplified GeoPackages, raster masks, first units.csv.

Run: nice -n 10 python3 -I pipeline/A_build_units.py /opt/eco
Inputs (raw/A): RESOLVE Ecoregions2017 shapefile, TNC MEOW shapefile (meow_ecos), Natural Earth 10m land.
Outputs (store/A): units_terrestrial.gpkg, units_marine.gpkg, mask_0p25.npz, mask_0p5.npz,
mask_coverage.csv, units.csv (first version), units_extra.csv.
"""
import sys, time, os
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
from shapely import STRtree
from shapely.geometry import MultiPolygon, box
from rasterio.features import rasterize
from rasterio.transform import from_origin
from pyproj import Transformer

ROOT = sys.argv[1]
RAW = os.path.join(ROOT, "raw", "A")
OUT = os.path.join(ROOT, "store", "A")
TOL = 0.02
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)


def polygonal(geom):
    """Return a MultiPolygon made of the polygonal parts of geom (after make_valid)."""
    if geom is None or geom.is_empty:
        return MultiPolygon()
    if not geom.is_valid:
        geom = shapely.make_valid(geom)
    if geom.geom_type == "Polygon":
        return MultiPolygon([geom])
    if geom.geom_type == "MultiPolygon":
        return geom
    parts = [g for g in shapely.get_parts(geom) if g.geom_type in ("Polygon", "MultiPolygon")]
    polys = []
    for p in parts:
        polys.extend(list(p.geoms) if p.geom_type == "MultiPolygon" else [p])
    polys = [p for p in polys if not p.is_empty and p.area > 0]
    return MultiPolygon(polys)


def simplify_valid(geom):
    s = shapely.simplify(geom, TOL, preserve_topology=True)
    s = polygonal(s)
    if s.is_empty:
        s = polygonal(geom)
    return s


_cea0 = Transformer.from_crs("EPSG:4326", "+proj=cea +lon_0=0 +lat_ts=0 +ellps=WGS84 +units=m +over", always_xy=True)


def area_centroid(geom):
    """Ellipsoidal equal-area (cylindrical) area in km2 and an area-weighted centroid in lon/lat.
    Area and centroid are computed per polygon part (source polygons are split at the antimeridian,
    so every part sits on one side of it); part centroids are then averaged as 3D unit vectors
    weighted by part area, which keeps units that straddle the antimeridian in the right place."""
    g = shapely.transform(geom, lambda xy: np.column_stack(_cea0.transform(xy[:, 0], xy[:, 1])))
    parts = shapely.get_parts(g)
    areas = shapely.area(parts)
    cents = shapely.centroid(parts)
    cx, cy = shapely.get_x(cents), shapely.get_y(cents)
    lon, lat = _cea0.transform(cx, cy, direction="INVERSE")
    lam, phi = np.radians(lon), np.radians(lat)
    v = np.array([np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi)]) * areas
    vx, vy, vz = v.sum(axis=1)
    clon = float(np.degrees(np.arctan2(vy, vx)))
    clat = float(np.degrees(np.arctan2(vz, np.hypot(vx, vy))))
    return float(areas.sum()) / 1e6, clon, clat


def rep_point(geom):
    parts = list(geom.geoms)
    big = max(parts, key=lambda p: p.area)
    p = big.representative_point()
    return p.x, p.y


def build_mask(gdf_full, res):
    """gdf_full: unit_id sorted frame with full-resolution geometry. Cell centre rule.
    Larger units are burned first so that smaller units win where source polygons overlap."""
    nlat, nlon = int(round(180 / res)), int(round(360 / res))
    tf = from_origin(-180.0, 90.0, res, res)
    ids = list(gdf_full["unit_id"])
    idx = {u: i for i, u in enumerate(ids)}
    order = gdf_full.assign(_a=gdf_full.geometry.area).sort_values("_a", ascending=False)
    shapes = [(g, idx[u]) for g, u in zip(order.geometry, order["unit_id"]) if not g.is_empty]
    arr = rasterize(shapes, out_shape=(nlat, nlon), transform=tf, fill=-1, dtype="int32", all_touched=False)
    arr = arr.astype("int16")
    counts = np.bincount(arr[arr >= 0].ravel(), minlength=len(ids))
    fallback = {}
    for i, u in enumerate(ids):
        if counts[i] == 0:
            x, y = rep_point(gdf_full.geometry.iloc[i])
            col = min(nlon - 1, max(0, int(np.floor((x + 180.0) / res))))
            row = min(nlat - 1, max(0, int(np.floor((90.0 - y) / res))))
            prev = arr[row, col]
            note = "yes"
            if prev >= 0 and prev != i and counts[prev] <= 1:
                # the centroid cell is the only cell of another unit: take instead the cell that
                # overlaps this unit most among cells that are free or owned by a unit with spare cells
                geom = gdf_full.geometry.iloc[i]
                minx, miny, maxx, maxy = geom.bounds
                best = None
                for r in range(max(0, int(np.floor((90.0 - maxy) / res))), min(nlat - 1, int(np.floor((90.0 - miny) / res))) + 1):
                    for c in range(max(0, int(np.floor((minx + 180.0) / res))), min(nlon - 1, int(np.floor((maxx + 180.0) / res))) + 1):
                        own = arr[r, c]
                        if own >= 0 and counts[own] <= 1:
                            continue
                        cell = box(-180.0 + c * res, 90.0 - (r + 1) * res, -180.0 + (c + 1) * res, 90.0 - r * res)
                        ov = geom.intersection(cell).area
                        if ov > 0 and (best is None or ov > best[0]):
                            best = (ov, r, c)
                if best is None:
                    note = "yes_conflict"
                else:
                    row, col = best[1], best[2]
                    prev = arr[row, col]
                    note = "yes_alt_cell"
            if note != "yes_conflict":
                if prev >= 0 and prev != i:
                    counts[prev] -= 1
                arr[row, col] = i
                counts[i] = 1
            fallback[u] = note
    counts = np.bincount(arr[arr >= 0].ravel(), minlength=len(ids))
    return arr, np.array(ids), counts, fallback


# ---------------------------------------------------------------- terrestrial
log("read RESOLVE")
t = gpd.read_file(os.path.join(RAW, "resolve", "Ecoregions2017.shp"))
assert t.crs.to_epsg() == 4326
t["ECO_ID"] = t["ECO_ID"].astype(int)
assert t["ECO_ID"].is_unique and len(t) == 847
log("invalid source geometries:", int((~t.geometry.is_valid).sum()))
t["geometry"] = [polygonal(g) for g in t.geometry]
log("made valid; invalid now:", int((~t.geometry.is_valid).sum()), "empty:", int(t.geometry.is_empty.sum()))
t["unit_id"] = ["T%03d" % i for i in t["ECO_ID"]]
t = t.sort_values("unit_id").reset_index(drop=True)
ac = [area_centroid(g) for g in t.geometry]
t["area_km2"] = [round(a[0], 1) for a in ac]
t["centroid_lon"] = [round(a[1], 4) for a in ac]
t["centroid_lat"] = [round(a[2], 4) for a in ac]
log("terrestrial area sum Mkm2:", round(t.area_km2.sum() / 1e6, 3),
    "without rock and ice:", round(t.loc[t.unit_id != "T000", "area_km2"].sum() / 1e6, 3))

rock = t["ECO_ID"] == 0
t["biome_id"] = t["BIOME_NUM"].astype(int)
t.loc[rock, "biome_id"] = 0
t["biome_name_en"] = t["BIOME_NAME"]
t.loc[rock, "biome_name_en"] = "Rock and ice"
t["realm_en"] = t["REALM"]
t.loc[rock, "realm_en"] = "Not assigned"
t["name_en"] = t["ECO_NAME"].str.strip()
t["realm_type"] = "T"
t["province_en"] = ""

masks = {}
for res, tag in [(0.25, "0p25"), (0.5, "0p5")]:
    masks[("t", tag)] = build_mask(t[["unit_id", "geometry"]], res)
    log("terrestrial mask", tag, "units with cells:", int((masks[("t", tag)][2] > 0).sum()),
        "fallback:", len(masks[("t", tag)][3]))

log("simplify terrestrial")
ts = t[["unit_id", "realm_type", "name_en", "biome_id", "biome_name_en", "realm_en", "area_km2",
        "centroid_lon", "centroid_lat"]].copy()
ts = gpd.GeoDataFrame(ts, geometry=[simplify_valid(g) for g in t.geometry], crs="EPSG:4326")
assert ts.geometry.is_valid.all() and not ts.geometry.is_empty.any()
ts.to_file(os.path.join(OUT, "units_terrestrial.gpkg"), layer="units_terrestrial", driver="GPKG")
log("wrote units_terrestrial.gpkg", "vertices:", int(shapely.get_num_coordinates(ts.geometry.values).sum()))

# ---------------------------------------------------------------- marine
log("read MEOW (TNC copy) and Natural Earth 10m land")
m = gpd.read_file(os.path.join(RAW, "meow_tnc", "meow_ecos.shp"))
assert m.crs.to_epsg() == 4326 and len(m) == 232
m["ECO_CODE_X"] = m["ECO_CODE_X"].astype(int)
assert m["ECO_CODE_X"].is_unique
m["geometry"] = [polygonal(g) for g in m.geometry]
m["area_src_km2"] = [round(area_centroid(g)[0], 1) for g in m.geometry]
land = gpd.read_file(os.path.join(RAW, "ne", "ne_10m_land", "ne_10m_land.shp"))
land_parts = [polygonal(g) for g in shapely.get_parts(land.geometry.values)]
land_parts = [p for mp in land_parts for p in mp.geoms]
tree = STRtree(land_parts)
log("land parts:", len(land_parts))
clipped = []
for g in m.geometry:
    minx, miny, maxx, maxy = g.bounds
    hits = tree.query(box(minx, miny, maxx, maxy))
    pieces = []
    for h in hits:
        c = shapely.clip_by_rect(land_parts[h], minx - 0.01, miny - 0.01, maxx + 0.01, maxy + 0.01)
        if not c.is_empty:
            pieces.append(polygonal(c))
    if pieces:
        lu = shapely.union_all(pieces)
        g2 = polygonal(shapely.difference(g, lu))
    else:
        g2 = g
    clipped.append(g2)
m["geometry"] = clipped
assert not m.geometry.is_empty.any()
m["unit_id"] = ["M%03d" % i for i in m["ECO_CODE_X"]]
m = m.sort_values("unit_id").reset_index(drop=True)
ac = [area_centroid(g) for g in m.geometry]
m["area_km2"] = [round(a[0], 1) for a in ac]
m["centroid_lon"] = [round(a[1], 4) for a in ac]
m["centroid_lat"] = [round(a[2], 4) for a in ac]
log("marine area Mkm2 source:", round(m.area_src_km2.sum() / 1e6, 2), "after land removal:", round(m.area_km2.sum() / 1e6, 2))
m["realm_type"] = "M"
m["name_en"] = m["ECOREGION"].str.strip()
m["biome_id"] = ""
m["biome_name_en"] = "Marine " + m["Lat_Zone"].str.lower()
m["realm_en"] = m["REALM"].str.strip()
m["province_en"] = m["PROVINCE"].str.strip()

for res, tag in [(0.25, "0p25"), (0.5, "0p5")]:
    masks[("m", tag)] = build_mask(m[["unit_id", "geometry"]], res)
    log("marine mask", tag, "units with cells:", int((masks[("m", tag)][2] > 0).sum()),
        "fallback:", len(masks[("m", tag)][3]))

log("simplify marine")
ms = m[["unit_id", "realm_type", "name_en", "biome_name_en", "realm_en", "province_en", "area_km2",
        "centroid_lon", "centroid_lat"]].copy()
ms = gpd.GeoDataFrame(ms, geometry=[simplify_valid(g) for g in m.geometry], crs="EPSG:4326")
assert ms.geometry.is_valid.all() and not ms.geometry.is_empty.any()
ms.to_file(os.path.join(OUT, "units_marine.gpkg"), layer="units_marine", driver="GPKG")
log("wrote units_marine.gpkg", "vertices:", int(shapely.get_num_coordinates(ms.geometry.values).sum()))

# ---------------------------------------------------------------- masks and tables
cov = {}
for tag in ("0p25", "0p5"):
    ta, tids, tc, tf_ = masks[("t", tag)]
    ma, mids, mc, mf_ = masks[("m", tag)]
    np.savez_compressed(os.path.join(OUT, f"mask_{tag}.npz"), t_index=ta, m_index=ma,
                        t_ids=tids.astype("U4"), m_ids=mids.astype("U4"))
    for ids, c, f in ((tids, tc, tf_), (mids, mc, mf_)):
        for u, n in zip(ids, c):
            d = cov.setdefault(u, {"unit_id": u, "n_cells_0p25": 0, "n_cells_0p5": 0, "fallback": "no"})
            d[f"n_cells_{tag}"] = int(n)
            if u in f:
                d["fallback"] = "yes"
                d.setdefault("fallback_detail", [])
                d["fallback_detail"].append(f"{tag}:{f[u]}")
covdf = pd.DataFrame(list(cov.values()))
if "fallback_detail" in covdf:
    print(covdf[covdf.fallback == "yes"].to_string())
covdf[["unit_id", "n_cells_0p25", "n_cells_0p5", "fallback"]].to_csv(os.path.join(OUT, "mask_coverage.csv"), index=False)
log("wrote masks and coverage; fallback units:", int((covdf.fallback == "yes").sum()))

cols = ["unit_id", "realm_type", "name_en", "name_zh", "name_zh_status", "biome_id", "biome_name_en",
        "biome_name_zh", "realm_en", "realm_zh", "province_en", "area_km2", "centroid_lon", "centroid_lat", "source_id"]
tt = t.assign(name_zh="", name_zh_status="", biome_name_zh="", realm_zh="", source_id="A-S001")
mm = m.assign(name_zh="", name_zh_status="", biome_name_zh="", realm_zh="", source_id="A-S002")
units = pd.concat([tt[cols], mm[cols]], ignore_index=True)
units.to_csv(os.path.join(OUT, "units.csv"), index=False)
extra_t = t[["unit_id", "ECO_ID", "ECO_BIOME_", "NNH", "NNH_NAME"]].rename(
    columns={"ECO_ID": "src_eco_id", "ECO_BIOME_": "src_eco_biome_code", "NNH": "src_nnh", "NNH_NAME": "src_nnh_name"})
extra_m = m[["unit_id", "ECO_CODE", "ECO_CODE_X", "PROV_CODE", "RLM_CODE", "Lat_Zone", "area_src_km2"]].rename(
    columns={"ECO_CODE": "src_eco_code", "ECO_CODE_X": "src_eco_code_x", "PROV_CODE": "src_prov_code",
             "RLM_CODE": "src_rlm_code", "Lat_Zone": "src_lat_zone", "area_src_km2": "src_area_incl_land_km2"})
pd.concat([extra_t, extra_m], ignore_index=True).to_csv(os.path.join(OUT, "units_extra.csv"), index=False)
log("wrote units.csv rows:", len(units))

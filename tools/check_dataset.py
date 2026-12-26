#!/usr/bin/env python3
"""Check the tables in dataset/: python3 tools/check_dataset.py      (standard library only)

Row counts and checksums against MANIFEST.csv, unique identifiers, links between tables, sources with a licence,
layers that must not be in the open tables, copied internal notes, and an independent recount of the monitor."""
import collections, csv, gzip, hashlib, io, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DS = os.path.join(ROOT, "dataset"); csv.field_size_limit(10**9)
bad = []
def need(ok, msg):
    if not ok: bad.append(msg)
def rd(fn):
    p = os.path.join(DS, fn); f = io.TextIOWrapper(gzip.open(p), encoding="utf8", newline="") if fn.endswith(".gz") else open(p, encoding="utf8", newline="")
    with f: return list(csv.DictReader(f))
T = {}
for m in rd("MANIFEST.csv"):
    fn = m["file"]; p = os.path.join(DS, fn)
    if not os.path.exists(p): bad.append(f"{fn}: missing"); continue
    need(hashlib.sha256(open(p, "rb").read()).hexdigest() == m["sha256"], f"{fn}: changed since MANIFEST.csv was written")
    if fn.endswith((".csv", ".csv.gz")):
        T[fn.split(".")[0]] = rd(fn); need(len(T[fn.split(".")[0]]) == int(m["rows"]), f"{fn}: {len(T[fn.split('.')[0]])} rows, expected {m['rows']}")
extra = {f for f in os.listdir(DS)} - {m["file"] for m in rd("MANIFEST.csv")} - {"MANIFEST.csv"}; need(not extra, f"files not in the manifest: {sorted(extra)}")
KEY = {"units": "unit_id", "events": "event_id", "commodities": "commodity_id", "places": "place_id", "rules": "rule_id", "cases": "case_id", "ferment_microbiota": "fm_id", "teleconnections": "tc_id", "sources": "source_id"}
for t, k in KEY.items():
    c = collections.Counter(r[k] for r in T[t]); d = [x for x, n in c.items() if n > 1 or not x]; need(not d, f"{t}: repeated or empty {k}: {d[:5]}")
U = {r["unit_id"] for r in T["units"]}; C = {r["commodity_id"] for r in T["commodities"]}; S = {r["source_id"] for r in T["sources"]}
used = set()
for t, rows in T.items():
    if t == "sources" or not rows: continue
    cols = rows[0].keys()
    if "unit_id" in cols: x = {r["unit_id"] for r in rows if r["unit_id"]} - U; need(not x, f"{t}: unknown unit_id {sorted(x)[:5]}")
    if "unit_ids" in cols: x = {u for r in rows for u in r["unit_ids"].split(";") if u} - U; need(not x, f"{t}: unknown unit_ids {sorted(x)[:5]}")
    if "commodity_id" in cols and t != "commodities": x = {r["commodity_id"] for r in rows if r["commodity_id"]} - C; need(not x, f"{t}: unknown commodity_id {sorted(x)[:5]}")
    if "source_id" in cols:
        ids = {i for r in rows for i in r["source_id"].split(";") if i}; used |= ids; need(not ids - S, f"{t}: sources without an entry {sorted(ids - S)[:5]}")
        need(all(r["source_id"] for r in rows), f"{t}: rows without a source")
    if "coord_source_id" in cols: used |= {r["coord_source_id"] for r in rows if r["coord_source_id"]}
need(not S - used, f"sources.csv: entries no table uses {sorted(S - used)[:5]}")
need(all(r["licence"] and r["url"].startswith("http") for r in T["sources"]), "sources.csv: a source without a licence note or link")
KEEP_OUT = {"B1-S014", "B1-S015", "B1-S022", "C-S005", "C-S008", "D-S004", "E-S003", "E-S004", "M1-S003", "M3-S001"}   # terms do not clearly allow redistribution, see LICENSE-DATA.md
need(not S & KEEP_OUT, f"layers that must stay out: {sorted(S & KEEP_OUT)}")
need(all(not (r["area_km2"] or r["centroid_lon"] or r["centroid_lat"]) for r in T["units"] if r["realm"] == "M"), "units.csv: marine geometry values present")
topo = json.load(open(os.path.join(DS, "units_terrestrial.topojson"))); g = [x["properties"]["unit_id"] for o in topo["objects"].values() for x in o["geometries"]]
need(len(g) == 847 and all(x.startswith("T") for x in g), "units_terrestrial.topojson: expected 847 land units and nothing else")
need(all(r["evidence_grade"] in "ABCD" and r["evidence_grade"] for r in T["rules"]), "rules.csv: unknown evidence grade")
need(all(re.match(r"https?://", r["url"]) for t in ("rules", "cases", "events", "teleconnections", "ferment_microbiota") for r in T[t]), "a rule, case, event, teleconnection or ferment row has no link")
NOTE = re.compile(r"\u2014\u2014|this session|sandbox|scratchpad|/home/|file://|\blane [A-Z]|microbe_group|车道|泳道", re.I)
for t, rows in T.items():
    if t.startswith(("state", "unit_", "modes_m")): continue
    h = [(k, v[:60]) for r in rows for k, v in r.items() if NOTE.search(v or "")]; need(not h, f"{t}: working notes left in {h[:2]}")
cnt = collections.defaultdict(lambda: [0] * 5)
for r in T["state_microbe"]:
    if r["z"] == "" or r["season"] == "ANN" or (r["var"], r["unit_id"][0]) not in (("mica", "T"), ("chl", "M")): continue
    z = float(r["z"]); c = cnt[(r["var"], r["year"], r["season"])]; c[0] += 1
    c[1] += z <= -2; c[2] += -2 < z <= -1; c[3] += 1 <= z < 2; c[4] += z >= 2
got = {(r["var"], r["year"], r["season"]): [int(r[k]) for k in ("units_with_data", "alert_low", "watch_low", "watch_high", "alert_high")] for r in T["monitor_counts"]}
need(dict(cnt) == got, "monitor_counts.csv differs from a recount of state_microbe.csv.gz")
print("\n".join(f"{k:22s}{len(v):>9,} rows" for k, v in sorted(T.items())))
print("\nAll checks passed." if not bad else "\nProblems:\n- " + "\n- ".join(bad)); sys.exit(1 if bad else 0)

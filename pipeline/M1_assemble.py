#!/usr/bin/env python3
"""Lane M1: concatenate the per-variable part tables into store/M1/baseline_microbe.csv
and run the schema and vocabulary checks."""
import csv
import json
import os
from collections import Counter, defaultdict

ROOT = "/opt/eco"
PARTS = ["part_soil_respiration.csv", "part_spun_richness.csv", "part_mycorrhiza.csv"]
OUT = os.path.join(ROOT, "store", "M1", "baseline_microbe.csv")
COLS = ["unit_id", "var", "value", "unit", "microbe_group", "evidence", "period",
        "source_id", "n_sites", "fill_n", "notes"]

vocab = json.load(open(os.path.join(ROOT, "spec", "vocab.json"), encoding="utf-8"))
baseline_var = set(vocab["baseline_var"])
microbe_group = set(vocab["microbe_group"])
microbe_evidence = set(vocab["microbe_evidence"])

units = {}
with open(os.path.join(ROOT, "store", "A", "units.csv"), newline="", encoding="utf-8") as fh:
    for row in csv.DictReader(fh):
        units[row["unit_id"]] = row
n_terr = sum(1 for u in units.values() if u["realm_type"] == "T")

rows = []
for p in PARTS:
    with open(os.path.join(ROOT, "store", "M1", p), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({c: r.get(c, "") for c in COLS})

problems = []
seen = set()
for r in rows:
    if r["unit_id"] not in units:
        problems.append("unknown unit_id %s" % r["unit_id"])
    elif units[r["unit_id"]]["realm_type"] != "T":
        problems.append("non-terrestrial unit %s" % r["unit_id"])
    if r["var"] not in baseline_var:
        problems.append("var not in vocab: %s" % r["var"])
    if r["microbe_group"] not in microbe_group:
        problems.append("microbe_group not in vocab: %s" % r["microbe_group"])
    if r["evidence"] not in microbe_evidence:
        problems.append("evidence not in vocab: %s" % r["evidence"])
    if "——" in (r["notes"] or ""):
        problems.append("em dash in notes for %s" % r["unit_id"])
    k = (r["unit_id"], r["var"])
    if k in seen:
        problems.append("duplicate %s %s" % k)
    seen.add(k)

rows.sort(key=lambda r: (r["unit_id"], r["var"]))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    for r in rows:
        w.writerow(r)

print("rows:", len(rows), "->", OUT)
print("problems:", len(problems))
for p in sorted(set(problems))[:20]:
    print("  ", p)
print()
cov = defaultdict(set)
ev = defaultdict(Counter)
for r in rows:
    cov[r["var"]].add(r["unit_id"])
    ev[r["var"]][r["evidence"]] += 1
print("%-24s %6s %8s  %s" % ("var", "units", "coverage", "evidence"))
for v in sorted(cov, key=lambda x: -len(cov[x])):
    print("%-24s %6d %7.1f%%  %s" % (v, len(cov[v]), 100.0 * len(cov[v]) / n_terr, dict(ev[v])))
missing_fill_n = [r for r in rows if r["evidence"] == "modelled" and not r["fill_n"]]
print("modelled rows with no fill_n:", len(missing_fill_n))
print("\nterrestrial units with at least one microbial variable: %d of %d (%.1f%%)"
      % (len(set(r["unit_id"] for r in rows)), n_terr,
         100.0 * len(set(r["unit_id"] for r in rows)) / n_terr))

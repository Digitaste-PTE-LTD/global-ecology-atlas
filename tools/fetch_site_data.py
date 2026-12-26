#!/usr/bin/env python3
"""Copy the data files of the live map into site/data/, so the map runs on your own computer.

These files hold a few layers that are not under an open licence (marine outlines among them, see LICENSE-DATA.md).
They are for viewing. Do not pass them on: use the tables in dataset/ for that."""
import os, urllib.request
BASE = "https://ecology.digitaste.ai/data/"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "data"); os.makedirs(OUT, exist_ok=True)
for f in ("console.json", "state.json", "units.json", "land.json"):
    q = urllib.request.Request(BASE + f, headers={"User-Agent": "Mozilla/5.0 (global-ecology fetch_site_data.py)"})
    with urllib.request.urlopen(q, timeout=120) as r, open(os.path.join(OUT, f), "wb") as o: n = o.write(r.read())
    print(f"{f}  {n/1e6:.1f} MB")
print("Now run: python3 -m http.server 8000 --directory site")

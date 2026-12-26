#!/usr/bin/env python3
"""Lane M2: fetch ESA OC CCI monthly chlorophyll from the PIFSC ERDDAP,
one year at a time, stride 12 (0.5 degree sampling), with pauses and retries.

Writes raw/M2/chl/chl_<year>.nc . Skips years already present and non-empty.
"""
import os
import subprocess
import sys
import time

BASE = "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/esa-cci-chla-monthly-v6-0.nc"
OUT = "/opt/eco/raw/M2/chl"
CSV = BASE[:-3] + ".csv?time%5B(last)%5D"
# time index 0 = 1997-09, monthly, continuous; the last month is asked from the server
FIRST_YEAR, FIRST_MONTH = 1997, 9
N_TIME = 0      # set by last_month()


def last_month():
    """Year and month of the newest field on the server, as (year, month)."""
    for attempt in range(6):
        r = subprocess.run(["curl", "-s", "-A", "Mozilla/5.0", "--max-time", "120", CSV], capture_output=True, text=True)
        t = [x for x in r.stdout.split() if x[:2] == "20"]
        if t:
            return int(t[-1][:4]), int(t[-1][5:7])
        time.sleep(15 * (attempt + 1))
    raise SystemExit("ERDDAP did not give its last month")


def tindex(year, month):
    return (year - FIRST_YEAR) * 12 + (month - FIRST_MONTH)


def fetch_year(year):
    i0 = max(0, tindex(year, 1))
    i1 = min(N_TIME - 1, tindex(year, 12))
    if i1 < i0:
        return "skip-range"
    path = os.path.join(OUT, "chl_%d.nc" % year)
    if os.path.exists(path) and os.path.getsize(path) > 50000:
        return "have"
    url = ("%s?chlor_a%%5B%d:1:%d%%5D%%5B0:12:4319%%5D%%5B0:12:8639%%5D"
           % (BASE, i0, i1))
    for attempt in range(4):
        tmp = path + ".part"
        r = subprocess.run(
            ["curl", "-sL", "-A", "Mozilla/5.0", "--max-time", "600",
             "-o", tmp, url],
            capture_output=True)
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 50000:
            with open(tmp, "rb") as fh:
                head = fh.read(4)
            if head[:3] == b"CDF" or head == b"\x89HDF":
                os.replace(tmp, path)
                return "ok %.1f MB" % (os.path.getsize(path) / 1e6)
        if os.path.exists(tmp):
            os.remove(tmp)
        time.sleep(10 * (attempt + 1))
    return "FAIL"


def main():
    global N_TIME
    os.makedirs(OUT, exist_ok=True)
    y1, m1 = last_month()
    N_TIME = tindex(y1, m1) + 1
    print("newest month on the server %d-%02d" % (y1, m1), flush=True)
    first = int(sys.argv[1]) if len(sys.argv) > 1 else 1997
    for year in range(first, y1 + 1):
        st = fetch_year(year)
        print("%d %s" % (year, st), flush=True)
        if st.startswith("ok"):
            time.sleep(4)


if __name__ == "__main__":
    main()

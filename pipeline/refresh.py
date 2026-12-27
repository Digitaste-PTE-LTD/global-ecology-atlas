#!/usr/bin/env python3
"""Quarterly refresh of the console: python3 pipeline/refresh.py all   (or fetch / run / check, one stage at a time)

fetch  download the climate, soil moisture and chlorophyll sources again
run    recompute climate modes, unit climate, microbial index and chlorophyll, rebuild map/
check  compare with the last commit, recount the monitor independently, open the page; writes reports/refresh/<date>.md
Exit code 0 means every check passed. Events, food rules, growing places and backtest cases are not touched by this script.
The scripts use the fixed path /opt/eco, so the repository has to be there (a symlink is fine)."""
import collections, concurrent.futures as cf, csv, datetime, functools, http.server, io, json, os, shutil, subprocess, sys, threading, time
ROOT = "/opt/eco"; RAW = ROOT + "/raw"; UA = "Mozilla/5.0"; TODAY = datetime.date.today()
CPC, PSL, DL = "https://www.cpc.ncep.noaa.gov", "https://psl.noaa.gov/data", "https://downloads.psl.noaa.gov/Datasets"
SMALL = {  # raw/B1; a failed download keeps the copy in the repository and is reported
 "oni.ascii.txt": CPC + "/data/indices/oni.ascii.txt", "soi.txt": CPC + "/data/indices/soi",
 "nao.cpc.txt": CPC + "/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table",
 "pna.cpc.txt": CPC + "/products/precip/CWlink/pna/norm.pna.monthly.b5001.current.ascii.table",
 "ao.cpc.txt": CPC + "/products/precip/CWlink/daily_ao_index/monthly.ao.index.b50.current.ascii.table",
 "aao.cpc.txt": CPC + "/products/precip/CWlink/daily_ao_index/aao/monthly.aao.index.b79.current.ascii.table",
 "qbo.u30.cpc.txt": CPC + "/data/indices/qbo.u30.index", "tele_index.nh": "https://ftp.cpc.ncep.noaa.gov/wd52dg/data/indices/tele_index.nh",
 "pdo.ncei.dat": "https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat", "amo.ncei.dat": "https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.amo.dat",
 "npgo.txt": "http://www.o3d.org/npgo/data/NPGO.txt", "sam.marshall.txt": "http://www.nerc-bas.ac.uk/public/icd/gjma/newsam.1957.2007.txt",
 **{f"nina{n}.anom.data": f"{PSL}/correlation/nina{n}.anom.data" for n in (1, 3, 4, 34)},
 "tna.data": PSL + "/correlation/tna.data", "tsa.data": PSL + "/correlation/tsa.data", "qbo.psl.data": PSL + "/correlation/qbo.data", "np.data": PSL + "/correlation/np.data",
 "amon.us.long.data": PSL + "/correlation/amon.us.long.data", "ammsst.data": PSL + "/timeseries/monthly/AMM/ammsst.data",
 "meiv2.data": "https://psl.noaa.gov/enso/mei/data/meiv2.data", "dmi.had.long.data": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data",
 "co2_annmean_mlo.txt": "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.txt", "ch4_annmean_gl.txt": "https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_annmean_gl.txt",
 "GLB.Ts+dSST.csv": "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv", "SN_y_tot_V2.0.csv": "https://www.sidc.be/SILSO/DATA/SN_y_tot_V2.0.csv"}
GIST = {"B2/gistemp_GLB.Ts+dSST.csv": "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv", "B2/gistemp_GLB.Ts.csv": "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts.csv",
        "B2/gistemp250_GHCNv4.nc.gz": "https://data.giss.nasa.gov/pub/gistemp/gistemp250_GHCNv4.nc.gz"}   # cross-checks only; the host drops connections, so the repository keeps a copy
CRU = "https://crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.10/cruts.2604091129.v4.10"
BIG = {  # needed: a failure stops the refresh
 "B2/air.mon.mean.nc": DL + "/ghcncams/air.mon.mean.nc", "B2/gpcc_full_v2025_0p5.nc": DL + "/gpcc/full_v2025/precip.mon.total.0.50x0.50.v2025.nc",
 "B2/gpcc_firstguess_1x1.nc": DL + "/gpcc/first_guess/precip.first.mon.total.1x1.nc", "B2/gpcc_monitor_v2022_1x1.nc": DL + "/gpcc/monitor/precip.monitor.mon.total.1x1.v2022.nc",
 "B2/oisst_v2_1deg_sst.mnmean.nc": DL + "/noaa.oisst.v2/sst.mnmean.nc", "B2/oisst_v2_1deg_lsmask.nc": DL + "/noaa.oisst.v2/lsmask.nc",
 "B2/oisst_highres_ltm_1991-2020.nc": DL + "/noaa.oisst.v2.highres/sst.mon.ltm.1991-2020.nc", "B2/ersst_v5_sst.mnmean.nc": DL + "/noaa.ersst.v5/sst.mnmean.nc",
 "M2/soilw.mon.mean.v2.nc": DL + "/cpcsoil/soilw.mon.mean.v2.nc",
 **{f"B2/cru/cru_ts4.10.{d}.tmp.dat.nc.gz": f"{CRU}/tmp/cru_ts4.10.{d}.tmp.dat.nc.gz" for d in ("1981.1990", "1991.2000", "2001.2010", "2011.2020", "2021.2025")},
 **{f"B2/cru/cru_ts4.10.{d}.dtr.dat.nc.gz": f"{CRU}/dtr/cru_ts4.10.{d}.dtr.dat.nc.gz" for d in ("1991.2000", "2001.2010", "2011.2020")}}

def get(rel, url, floor, tries=5):
    p = f"{RAW}/{rel}"; os.makedirs(os.path.dirname(p), exist_ok=True)
    if rel in BIG and os.path.exists(p) and time.time() - os.path.getmtime(p) < 43200: return rel, True, os.path.getsize(p)      # already fetched in this run
    for k in range(tries):
        r = subprocess.run(["curl", "-sL", "--fail", "-A", UA, "--connect-timeout", "30", "--max-time", "1500", "-o", p + ".part", "-w", "%{http_code} %header{content-length}", url], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(p + ".part") >= floor:
            want = r.stdout.split()[1:]; n = os.path.getsize(p + ".part")
            if not want or not want[0].isdigit() or int(want[0]) == n or n > int(want[0]): os.replace(p + ".part", p); return rel, True, n
        if os.path.exists(p + ".part"): os.remove(p + ".part")
        time.sleep(8 * (k + 1))
    return rel, False, 0

def fetch():
    kept, lost = [], []
    with cf.ThreadPoolExecutor(5) as ex:
        old = {n: os.path.getsize(f"{RAW}/B1/{n}") if os.path.exists(f"{RAW}/B1/{n}") else 0 for n in SMALL}
        jobs = [ex.submit(get, "B1/" + n, u, max(500, int(old[n] * .9)), 4) for n, u in SMALL.items()] + [ex.submit(get, n, u, 5000, 4) for n, u in GIST.items()] + [ex.submit(get, n, u, 100000) for n, u in BIG.items()]
        for j in cf.as_completed(jobs):
            rel, ok, n = j.result()
            if ok: print(f"  ok {rel} {n/1e6:.1f} MB", flush=True)
            elif rel in BIG or not os.path.exists(f"{RAW}/{rel}"): lost.append(rel); print("  FAILED", rel, flush=True)
            else: kept.append(rel); print("  kept the old copy of", rel, flush=True)
    json.dump({"date": TODAY.isoformat(), "kept_old": sorted(kept)}, open(f"{RAW}/fetch.json", "w"))
    if lost: raise SystemExit("needed sources could not be downloaded: " + ", ".join(lost))
    step("M2_fetch_chl.py", str(TODAY.year - 2))

def step(*a):
    t = time.time(); print(">>", *a, flush=True); os.makedirs(ROOT + "/reports/refresh", exist_ok=True)
    r = subprocess.run([sys.executable, f"{ROOT}/pipeline/{a[0]}", *a[1:]], capture_output=True, text=True, cwd=ROOT)
    open(f"{ROOT}/reports/refresh/last_run.log", "a", encoding="utf8").write(f"\n===== {' '.join(a)} (exit {r.returncode}, {time.time()-t:.0f} s)\n{r.stdout[-6000:]}\n{r.stderr[-3000:]}")
    if r.returncode: print(r.stdout[-1500:], r.stderr[-2500:]); raise SystemExit(f"{a[0]} failed")

def run():
    log = ROOT + "/reports/refresh/last_run.log"
    if os.path.exists(log): os.remove(log)
    os.makedirs(RAW + "/M2/work", exist_ok=True)
    shutil.copy(RAW + "/B1/oni.ascii.txt", RAW + "/B2/cpc_oni.ascii.txt")
    z = RAW + "/M2/work/zonal_monthly.npz"
    if os.path.exists(z): os.remove(z)
    step("B1_build.py"); step("B2_zonal.py"); step("M2_chl.py", "--update"); step("M2_mica_cru.py"); step("M2_mica_events.py"); step("M2_bloom_flags.py"); step("M2_assemble.py")
    step("build_console.py");

SE = ["DJF", "MAM", "JJA", "SON"]
def table(f, keep):
    out = {}
    for r in csv.DictReader(f):
        if r["var"] in keep and r["season"] in SE and r["z"] != "": out[(r["var"], r["unit_id"], int(r["year"]), r["season"])] = float(r["z"])
    return out
def newest(d, v):
    n = collections.Counter((k[2], SE.index(k[3])) for k in d if k[0] == v); top = max(n.values()); y, s = max(k for k, c in n.items() if c >= .5 * top); return f"{y} {SE[s]}", n[(y, s)]

def check():
    bad, L = [], [f"# 季度更新 {TODAY}", ""]
    csv.field_size_limit(10**9)
    kept = json.load(open(RAW + "/fetch.json"))["kept_old"] if os.path.exists(RAW + "/fetch.json") else []
    if kept: L += ["没有下载到、沿用上次的文件：" + "、".join(kept), ""]
    L += ["| 变量 | 上次最新季 | 这次最新季 | 生态区数 | 旧年份里变动超过 0.5 个标准差的比例 |", "|---|---|---|---|---|"]
    for rel, vs in (("store/M2/state_microbe_season.csv", ("mica", "chl")), ("store/B2/state_unit_season.csv", ("t", "p", "sst"))):
        new = table(open(f"{ROOT}/{rel}", encoding="utf8"), vs)
        g = subprocess.run(["git", "show", "HEAD:" + rel], capture_output=True, cwd=ROOT); old = table(io.StringIO(g.stdout.decode("utf8")), vs) if g.returncode == 0 else {}
        for v in vs:
            a, n = newest(new, v); b = newest(old, v)[0] if any(k[0] == v for k in old) else "无"
            sh = [k for k in old if k[0] == v and k[2] <= TODAY.year - 2]; gone = sum(k not in new for k in sh); moved = sum(abs(new[k] - old[k]) > .5 for k in sh if k in new); q = (gone + moved) / max(1, len(sh))
            L.append(f"| {v} | {b} | {a} | {n} | {100*q:.2f}% |")
            if q > .02: bad.append(f"{v}: {100*q:.1f}% of settled values moved by more than 0.5 s.d. or vanished")
            if b != "无" and (int(a[:4]), SE.index(a[5:])) < (int(b[:4]), SE.index(b[5:])): bad.append(f"{v}: newest quarter went backwards")
    r = subprocess.run([sys.executable, ROOT + "/pipeline/monitor_check.py"], capture_output=True, text=True)
    if r.returncode: bad.append("monitor_check.py failed: " + r.stderr[-300:])
    page, err = browse()
    truth = json.load(open("/tmp/monitor_csv.json")); n = miss = 0
    for k, y in truth.items():
        x = page["o"].get(k, {})
        for f in y: n += 1; miss += x.get(f) != y[f]
    L += ["", f"页面数字和独立重算：{n} 个里 {miss} 个不一致。页面报错：{len(err)} 个。", ""]
    if miss: bad.append(f"{miss} of {n} page numbers differ from the recount")
    if err: bad.append("page errors: " + "; ".join(err[:3]))
    for t, name in (("T", "陆地"), ("M", "海洋")):
        yk, si = page["lq"][t]; q = page["o"][f"{t}|{yk}|{(['ANN']+SE)[si]}"]
        L += [f"## {name}最新一季：{yk} 年 {(['ANN']+SE)[si]}", f"{q['n']} 个生态区有数据；偏高预警 {q['ah']}，偏低预警 {q['al']}，偏高关注 {q['wh']}，偏低关注 {q['wl']}。", "", "偏离最大的几个：", ""] + ["- " + x for x in page["top"][t]] + [""]
    L += ["## 检查结论", "", "全部通过。" if not bad else "没有通过：\n" + "\n".join("- " + b for b in bad)]
    p = f"{ROOT}/reports/refresh/{TODAY}.md"; open(p, "w", encoding="utf8").write("\n".join(L) + "\n"); print("\n".join(L)); raise SystemExit(1 if bad else 0)

JS = """()=>{const e=window.__eco,Y=e.D.meta.years,S=['ANN','DJF','MAM','JJA','SON'],o={},lq={},top={};
for(const r of ['T','M']){Y.forEach((y,k)=>S.forEach((s,i)=>{const q=e.monStat(r,k,i);if(q.n)o[r+'|'+y+'|'+s]=q}));
 e.openPane('mic'); document.querySelector(`[data-mr=${r}]`).click(); document.querySelector('#mlatest').click();
 lq[r]=[Y[e.S.yi],e.S.si]; const b=document.querySelector('[data-ms=big]'); if(b)b.click(); top[r]=[...document.querySelectorAll('.mw')].slice(0,10).map(x=>x.innerText.replace(/\\s*\\n+\\s*/g,' · '));
 for(const m of ['long','food']){const c=document.querySelector(`[data-ms=${m}]`); if(c)c.click()} const w=document.querySelector('.mw'); if(w)w.click()}
e.pickUnit(e.uidx.get('T686')); for(const t of ['food','case','about']){e.openPane(t); if(!document.querySelector('#pane-'+t).innerText.trim())throw new Error('empty pane '+t)} e.closePane();
return {o,lq,top}}"""
def browse(folder="map", port=8791):
    from playwright.sync_api import sync_playwright
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(H, directory=f"{ROOT}/{folder}")); threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = next((x for x in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.exists(x)), None); err = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1500, "height": 950}); pg.on("pageerror", lambda e: err.append(str(e)[:200]))
        pg.goto(f"http://127.0.0.1:{port}/index.html"); pg.wait_for_function("window.__eco && window.__eco.D", timeout=60000); pg.wait_for_timeout(2500)
        r = pg.evaluate(JS); pg.wait_for_timeout(500); pg.screenshot(path=f"/tmp/refresh_{folder}.png"); b.close()
    srv.shutdown(); return r, err

if __name__ == "__main__":
    for a in (["fetch", "run", "check"] if sys.argv[1:] in ([], ["all"]) else sys.argv[1:]): {"fetch": fetch, "run": run, "check": check}[a]()

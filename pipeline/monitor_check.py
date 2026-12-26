"""Independent recomputation of the microbial monitor from the lane CSVs (not from the page's packed data).
Rules: spec/预注册 菌群监测.md"""
import csv, collections, json, math
R='/opt/eco/store/'
SE=['DJF','MAM','JJA','SON']
U={r['unit_id']:r for r in csv.DictReader(open(R+'A/units.csv',encoding='utf8'))}
Z=collections.defaultdict(dict)
for r in csv.DictReader(open(R+'M2/state_microbe_season.csv',encoding='utf8')):
    t=U.get(r['unit_id'],{}).get('realm_type')
    if r['z']=='' or not ((r['var']=='mica' and t=='T') or (r['var']=='chl' and t=='M')): continue
    Z[(t,int(r['year']),r['season'])][r['unit_id']]=float(r['z'])
tot={k:sum(1 for u in U.values() if u['realm_type']==k) for k in 'TM'}
out={}
for (t,y,s),d in Z.items():
    n=len(d); f=lambda c:sum(1 for v in d.values() if c(v))
    out[f'{t}|{y}|{s}']={'n':n,'ok':n>=0.5*tot[t],'al':f(lambda v:v<=-2),'ah':f(lambda v:v>=2),'wl':f(lambda v:-2<v<=-1),'wh':f(lambda v:1<=v<2)}
if __name__=='__main__':
    json.dump(out,open('/tmp/monitor_csv.json','w'))
    for t in 'TM':
        print('==',t,tot[t])
        for s in SE:
            print(s,' '.join(f"{y%100:02d}:{100*(out[k]['al'])/out[k]['n']:.0f}/{100*(out[k]['ah'])/out[k]['n']:.0f}" for y in range(1982,2100) if (k:=f'{t}|{y}|{s}') in out))
    chk=[('Peru coast chl DJF 1998 low',['M175','M176'],1998,'DJF'),('Peru coast chl DJF 2016 low',['M175','M176'],2016,'DJF'),('SE Australia SON 2019 low',['T176'],2019,'SON')]
    for lab,us,y,s in chk: print(lab,{u:(U[u]['name_en'],Z[(U[u]['realm_type'],y,s)].get(u)) for u in us})
    for key,y,s in (('ast European forest steppe',2010,'JJA'),('armatic mixed',2010,'JJA'),('ontic steppe',2010,'JJA'),('entral US forest-grass',2012,'JJA'),('entral tall',2012,'JJA'),('orn Belt',2012,'JJA'),('entral-Southern US',2012,'JJA')):
        for u,r in U.items():
            if key in r['name_en']: print(y,s,u,r['name_en'],Z[('T',y,s)].get(u))

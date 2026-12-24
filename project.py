"""Офлайн-анализ Карелии: привязка объектов, показатели, CSV, карта, графики.
Python 3.10+; запуск из любой директории: python project.py.
"""
import argparse,csv,gzip,json,math,statistics,hashlib
from collections import Counter,defaultdict
from pathlib import Path
from shapely.geometry import shape, Point, mapping
from shapely.strtree import STRtree
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'; OUT=ROOT/'data/processed'; RES=ROOT/'results'
def read_csv(path):
    op=gzip.open if str(path).endswith('.gz') else open
    with op(path,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write_csv(path,rows,fields=None):
    if fields is None: fields=list(rows[0]) if rows else []
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fields); w.writeheader();w.writerows(rows)
class Spatial:
    def __init__(self,fc):
        self.features=fc['features']; self.region=shape(next(f['geometry'] for f in self.features if f['properties']['osm_id']==393980))
        self.districts=[f for f in self.features if f['properties']['osm_id']!=393980]
        self.ids=[f['properties']['osm_id'] for f in self.districts];self.geom=[shape(f['geometry']) for f in self.districts]
        self.tree=STRtree(self.geom)
    def locate(self,lon,lat):
        pt=Point(lon,lat)
        if not self.region.covers(pt):return None,'outside_region'
        idx=self.tree.query(pt,predicate='covered_by')
        if len(idx)==1:return self.ids[int(idx[0])],'assigned'
        return None,'ambiguous' if len(idx)>1 else 'unmatched'
def rate(n,p):return 10000*n/p if p>0 else None
def num(s):
    try:
        v=float(s)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):return None
def salary_min(row):
    x=num(row['salary_min'])
    return x if row['currency'].strip('«» ') in ('RUB','руб.','RUR') and x is not None and x>0 else None
def run():
    OUT.mkdir(parents=True,exist_ok=True);RES.mkdir(exist_ok=True)
    with gzip.open(RAW/'osm_boundaries.geojson.gz','rt',encoding='utf-8') as f:fc=json.load(f)
    spatial=Spatial(fc)
    pp=read_csv(RAW/'population.csv')
    pop={int(r['district_id']):r for r in pp}
    assert set(pop)==set(spatial.ids) and sum(int(x['population']) for x in pp)==518950
    candidates=read_csv(RAW/'osm_candidates.csv.gz')
    records=[];unassigned=[];statuses=Counter()
    for r in candidates:
        did,status=spatial.locate(float(r['lon']),float(r['lat']));statuses[status]+=1
        row={**r,'district_id':did or '', 'district':pop[did]['district'] if did else '', 'geo_status':status}
        (records if did else unassigned).append(row)
    cats=Counter(r['category'] for r in records);domains=Counter(r['domain'] for r in records)
    by=Counter((int(r['district_id']),r['domain']) for r in records)
    jobfile=RAW/'vacancies_snapshot.csv.gz'
    jobs=read_csv(jobfile) if jobfile.exists() else []; jobrows=[]; jcounts=Counter(); jstatus=Counter(); salary=defaultdict(list)
    for r in jobs:
        xy=json.loads(r['coordinates_json']); located=[(*spatial.locate(x,y),x,y) for x,y in xy]
        ds={x[0] for x in located if x[0] is not None}
        # Все адреса должны быть сопоставлены с одним районом; иначе запись не распределяется
        did=next(iter(ds)) if len(ds)==1 and all(x[0] is not None for x in located) else None
        status='assigned' if did else ('no_coordinates' if not xy else 'ambiguous_or_outside')
        jstatus[status]+=1
        wage=salary_min(r)
        if did:
            jcounts[did]+=1
            if wage is not None:salary[did].append(wage)
        jobrows.append({**r,'district_id':did or '', 'district':pop[did]['district'] if did else '', 'geo_status':status,'salary_min_valid':wage if wage is not None else ''})
    districts=[]
    for did,p in pop.items():
        P=int(p['population'])
        row={'district_id':did,'district':p['district'],'population_2025':P,'population_share_pct':round(100*P/518950,2)}
        for name,key in [('Услуги','services'),('Туризм','tourism'),('Промышленность','industry')]:
            N=by[did,name];row[key+'_osm']=N;row[key+'_per_10000']=round(rate(N,P),2)
        row.update({'total_osm':sum(by[did,d] for d in domains),'vacancies':jcounts[did] if jobs else '', 'vacancies_per_10000':round(rate(jcounts[did],P),2) if jobs else '', 'salary_min_n':len(salary[did]) if jobs else '', 'salary_min_median':statistics.median(salary[did]) if salary[did] else ''})
        districts.append(row)
    tourism=read_csv(RAW/'tourism.csv')
    t_total=float(next(x['value'] for x in tourism if x['district_id']=='0' and x['indicator']=='Размещённые лица'))
    t_detail=[]
    for x in tourism:
        if x['district_id']=='0' or x['indicator']!='Размещённые лица':continue
        P=int(pop[int(x['district_id'])]['population']);v=float(x['value']);t_detail.append({**x,'share_pct':round(v/t_total*100,2),'guests_per_resident':round(v*1000/P,2)})
    series=read_csv(RAW/'regional_statistics.csv')
    derived=[{'indicator_id':r['indicator_id'],'indicator':r['indicator'],'year':r['year'],'index_pct':r['value'],'change_pct':round(float(r['value'])-100,2),'source_url':r['source_url'],'status':r['status']} for r in series if r['unit']=='% к пред. году']
    write_csv(OUT/'osm_objects.csv',records);write_csv(OUT/'osm_unassigned.csv',unassigned,list(records[0]));write_csv(OUT/'district_metrics.csv',districts)
    write_csv(OUT/'vacancies.csv',jobrows,list(jobrows[0]) if jobrows else ['vacancy_id','geo_status'])
    write_csv(OUT/'tourism_metrics.csv',t_detail);write_csv(OUT/'regional_changes.csv',derived)
    write_csv(OUT/'population.csv',pp);write_csv(OUT/'regional_statistics.csv',series)
    wages=[salary_min(r) for r in jobs];wages=[w for w in wages if w is not None]
    total_t=sum(float(x['value']) for x in t_detail)
    manifest=json.loads((RAW/'osm_manifest.json').read_text())
    jmanifest=json.loads((RAW/'vacancy_manifest.json').read_text()) if jobs else {}
    summary={'population':518950,'district_count':len(pop),'osm_candidates':len(candidates),'osm_assigned':len(records),'osm_geo_status':dict(statuses),'osm_skipped_extraction':manifest['skipped'],'osm_categories':dict(cats),'osm_domains':dict(domains),'osm_named':sum(bool(x['name']) for x in records),'osm_hours':sum(bool(json.loads(x['tags_json']).get('opening_hours')) for x in records),'osm_snapshot':manifest['pbf_timestamp'],'vacancy_records':len(jobs),'vacancy_geo_status':dict(jstatus),'vacancy_valid_salary_min':len(wages),'vacancy_median_salary_min':statistics.median(wages) if wages else None,'vacancy_reported_totals':sorted(set(x['total'] for x in jmanifest.get('page_results',[]) if 'total' in x)),'vacancy_failed_pages':[x['offset'] for x in jmanifest.get('page_results',[]) if 'error' in x],'vacancy_duplicate_rows':jmanifest.get('duplicates'),'tourism_total_thousands':t_total,'tourism_top5_thousands':round(total_t,1),'tourism_top5_share_pct':round(100*total_t/t_total,2),'districts':districts,'tourism_details':t_detail}
    (RES/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    geo={'type':'FeatureCollection','features':[{'type':'Feature','properties':{**f['properties'],'district':pop.get(f['properties']['osm_id'],{}).get('district','Карелия')},'geometry':mapping(shape(f['geometry']).simplify(0.002,preserve_topology=True))} for f in fc['features']]}
    (OUT/'districts_simplified.geojson').write_text(json.dumps(geo,ensure_ascii=False),encoding='utf-8')
    osmgeo={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[float(r['lon']),float(r['lat'])]},'properties':{k:r[k] for k in ('osm_type','osm_id','category','domain','name','district','source_url')}} for r in records]}
    (OUT/'osm_objects.geojson').write_text(json.dumps(osmgeo,ensure_ascii=False),encoding='utf-8')
    # В карте ровно одна из валидных точек вакансии (первый адрес; остальные не суммируются)
    pts=[[float(r['lon']),float(r['lat']),r['domain'],r['category'],r['name'],r['district'],r['source_url']] for r in records]
    for r in jobrows:
        if r['geo_status']=='assigned':
            x,y=json.loads(r['coordinates_json'])[0];pts.append([x,y,'Рынок труда',r['specialisation'] or 'Без категории',r['job_name'],r['district'],r['source_url']])
    payload={'geo':geo,'points':pts,'districts':districts,'summary':{k:summary[k] for k in ('osm_assigned','vacancy_records','osm_snapshot')}}
    data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    (RES/'map.html').write_text((ROOT/'map_template.html').read_text().replace('__DATA__',data),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('districts','tourism_details')},ensure_ascii=False,indent=2))
    from charts import create_charts
    create_charts(RES,summary,series,geo,pts)
if __name__=='__main__':run()

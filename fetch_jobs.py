"""Сбор вакансий Работа России (регион 10); локальный снимок без контактов."""
import csv, gzip, hashlib, json, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'
BASE='https://opendata.trudvsem.ru/api/v1/vacancies/region/10'
FIELDS=['vacancy_id','job_name','specialisation','salary_min','salary_max','currency','work_places','date_modify','coordinates_json','source_url']
def fetch(page):
    url=BASE+'?'+urllib.parse.urlencode({'limit':100,'offset':page})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SPbU-Karelia-project/1.0'}),timeout=45) as r:
                body=r.read(); status=r.status
            obj=json.loads(body)
            if str(obj['status'])!='200': raise ValueError(f'API status {obj["status"]}')
            vacancies=[x['vacancy'] for x in obj['results']['vacancies']]
            return {'offset':page,'url':url,'http_status':status,'total':int(obj['meta']['total']),'count':len(vacancies),'sha256':hashlib.sha256(body).hexdigest()},vacancies
        except Exception as e:
            error=str(e);time.sleep(attempt+1)
    return {'offset':page,'url':url,'error':error},[]
def reduce_vac(v):
    coordinates=[]
    for a in (v.get('addresses') or {}).get('address',[]):
        try:
            pair=[float(a['lng']),float(a['lat'])]
            if -180<=pair[0]<=180 and -90<=pair[1]<=90 and pair not in coordinates: coordinates.append(pair)
        except (ValueError,TypeError,KeyError): pass
    return {'vacancy_id':v.get('id'),'job_name':v.get('job-name',''),'specialisation':(v.get('category') or {}).get('specialisation',''),'salary_min':v.get('salary_min'),'salary_max':v.get('salary_max'),'currency':v.get('currency'),'work_places':v.get('work_places'),'date_modify':v.get('date_modify'),'coordinates_json':json.dumps(coordinates),'source_url':v.get('vac_url','')}
def run():
    RAW.mkdir(parents=True,exist_ok=True)
    begun=datetime.now(timezone.utc).isoformat(); first=fetch(0)
    if 'error' in first[0]: raise RuntimeError(first[0])
    pages=(first[0]['total']+99)//100
    with ThreadPoolExecutor(max_workers=3) as pool: others=list(pool.map(fetch,range(1,pages)))
    responses=[first,*others]; records={}
    for meta,vs in responses:
        for v in vs:
            if v.get('id'): records[v['id']]=reduce_vac(v)
    manifest={'api':BASE,'started_utc':begun,'finished_utc':datetime.now(timezone.utc).isoformat(),'page_size':100,'pages_planned':pages,'page_results':[r[0] for r in responses],'unique_records':len(records),'duplicates':sum(r[0].get('count',0) for r in responses)-len(records),'note':'Динамическая выдача, не атомарная выгрузка. Сохраняются только аналитические поля, без контактов.'}
    with gzip.open(RAW/'vacancies_snapshot.csv.gz','wt',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,FIELDS);w.writeheader();w.writerows(records[k] for k in sorted(records))
    (RAW/'vacancy_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(manifest['unique_records'], 'pages',pages,'failed',[m for m in manifest['page_results'] if 'error' in m])
if __name__=='__main__':run()

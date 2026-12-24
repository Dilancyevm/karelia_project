"""Автоматическое извлечение таблицы 2 нормативного источника."""
import csv,gzip,hashlib,urllib.request,json,argparse,re
from pathlib import Path
from lxml import html,etree
ROOT=Path(__file__).resolve().parent;RAW=ROOT/'data/raw'
URL='https://kodeks.karelia.ru/api/show/407863318'
IDS={'Петрозаводский':1020358,'Костомукшский':1020366,'Беломорский':1020360,'Питкярантский':1020361,'Сегежский':1020365,'Сортавальский':1020370,'Суоярвский':1020371,'Кемский':1020359,'Лахденпохский':1020363,'Медвежьегорский':1020372,'Муезерский':1020373,'Калевальский':1020368,'Кондопожский':1020356,'Лоухский':1020369,'Олонецкий':1020362,'Прионежский':1020357,'Пряжинский':1020367,'Пудожский':1020364}
def parse(data):
    doc=html.fromstring(data); choices=[]
    for t in doc.xpath('//table'):
        txt=t.text_content()
        if 'Петрозаводский' in txt and 'Костомукшский' in txt and '518950' in re.sub(r'\s','',txt):choices.append(t)
    if len(choices)!=1: raise ValueError(f'Таблица не единственна: {len(choices)}')
    t=choices[0]; rows=[]
    for tr in t.xpath('.//tr'):
        cells=[' '.join(td.text_content().split()) for td in tr.xpath('./td|./th')]
        if len(cells)<2:continue
        name=cells[0].split()[0] if cells[0] else ''
        if name in IDS:
            value=int(re.sub(r'\s','',cells[1]))
            rows.append([IDS[name],name,value,'2025-01-01',URL])
    if len(rows)!=18 or len(set(r[0] for r in rows))!=18 or sum(r[2] for r in rows)!=518950:raise ValueError('Не совпали контрольные значения')
    return rows,etree.tostring(t,encoding='utf-8',method='html')
def run(path=None):
    if path:data=Path(path).read_bytes()
    else:
        with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'SPbU-Karelia-project/1.0'}),timeout=60) as r:data=r.read()
    rows,table=parse(data)
    with (RAW/'population.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['district_id','district','population','date','source_url']);w.writerows(rows)
    (RAW/'population_table.html.gz').write_bytes(gzip.compress(table,mtime=0))
    (RAW/'population_manifest.json').write_text(json.dumps({'url':URL,'document_sha256':hashlib.sha256(data).hexdigest(),'document_bytes':len(data),'table':'2','date':'2025-01-01','population_sum':sum(r[2] for r in rows),'rows':len(rows)},ensure_ascii=False,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--html');a=p.parse_args();run(a.html)

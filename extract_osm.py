"""Извлечение тематических записей и границ из регионального PBF.
Запуск: python extract_osm.py /path/RU-KR.pbf. Требуются osmium, shapely.
Сохраняются только выбранные теги и репрезентативные точки; не весь дамп.
"""
import argparse, csv, gzip, hashlib, json, os, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
import osmium
from shapely import wkb, make_valid
from shapely.geometry import mapping, Polygon, MultiPolygon, LineString
from shapely.ops import unary_union, polygonize
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'
RIDS={393980,*range(1020356,1020374)}
CATEGORIES={
 'shop': {'supermarket':'Продукты','convenience':'Продукты','grocery':'Продукты','bakery':'Продукты','butcher':'Продукты','greengrocer':'Продукты','hairdresser':'Красота','beauty':'Красота'},
 'amenity': {'pharmacy':'Аптеки','restaurant':'Общепит','cafe':'Общепит','fast_food':'Общепит','food_court':'Общепит'},
 'tourism': {**dict.fromkeys(['hotel','hostel','motel','guest_house','chalet','camp_site','caravan_site','resort','alpine_hut'],'Размещение'),**dict.fromkeys(['attraction','museum','viewpoint','gallery','theme_park','zoo'],'Достопримечательности')},
 'man_made': {'works':'Промышленные объекты'},
 'landuse': {'quarry':'Карьеры'},
}
DOMAINS={'Продукты':'Услуги','Красота':'Услуги','Аптеки':'Услуги','Общепит':'Услуги','Размещение':'Туризм','Достопримечательности':'Туризм','Промышленные объекты':'Промышленность','Карьеры':'Промышленность'}
KEYS=list(CATEGORIES)+['boundary']
FIELDS=['osm_type','osm_id','category','domain','name','lat','lon','coord_method','tag_key','tag_value','tags_json','source_url']
def categorize(tags):
    # Один объект - одна категория; порядок явно фиксирован
    for k, values in CATEGORIES.items():
        v=tags.get(k)
        if v in values:
            return k,v,values[v]
    return None

def digest(p):
    with open(p,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _digest(f)
def _digest(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def polygonal(g):
    g=make_valid(g)
    if g.geom_type in ('Polygon','MultiPolygon'): return g
    ps=[x for x in getattr(g,'geoms',[]) if x.geom_type in ('Polygon','MultiPolygon')]
    return unary_union(ps) if ps else None
def xml_boundary(ident):
    url=f'https://api.openstreetmap.org/api/0.6/relation/{ident}/full'
    path=RAW/f'boundary_{ident}.osm.gz'
    if path.exists(): data=gzip.decompress(path.read_bytes())
    else:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'SPbU-Karelia-project/1.0'}),timeout=90) as r: data=r.read()
        path.write_bytes(gzip.compress(data,mtime=0))
    root=ET.fromstring(data)
    ns={n.get('id'):(float(n.get('lon')),float(n.get('lat'))) for n in root.findall('node')}
    ws={w.get('id'):[ns[n.get('ref')] for n in w.findall('nd')] for w in root.findall('way')}
    rel=root.find(f'relation[@id="{ident}"]')
    if rel is None: raise ValueError(f'Нет relation {ident}')
    tags={t.get('k'):t.get('v') for t in rel.findall('tag')}
    parts={}
    for role in ('outer','inner'):
        lines=[LineString(ws[m.get('ref')]) for m in rel.findall('member') if m.get('type')=='way' and m.get('role')==role]
        parts[role]=unary_union(list(polygonize(lines)))
    if parts['outer'].is_empty: raise ValueError(f'Нет внешнего полигона {ident}')
    g=polygonal(parts['outer'].difference(parts['inner']))
    return {'type':'Feature','properties':{'osm_id':ident,'name':tags.get('name',''),'admin_level':tags.get('admin_level',''),'source_url':url},'geometry':mapping(g)}

def extract(pbf):
    start=time.monotonic()
    reader=osmium.io.Reader(str(pbf)); hdr=reader.header(); ts=hdr.get('osmosis_replication_timestamp'); reader.close()
    wkbf=osmium.geom.WKBFactory()
    items={}; boundaries={}; skipped={}
    def inc(k): skipped[k]=skipped.get(k,0)+1
    def add(typ, ident, tags, x,y,method):
        cat=categorize(tags)
        if not cat: return
        k,v,c=cat
        tags={z:tags[z] for z in ('name','name:ru','shop','amenity','tourism','man_made','landuse','industrial','opening_hours','rooms','beds','capacity','operator','addr:city','addr:street','addr:housenumber') if z in tags}
        items[typ,ident]={'osm_type':typ,'osm_id':ident,'category':c,'domain':DOMAINS[c],'name':tags.get('name:ru',tags.get('name','')),'lat':round(y,7),'lon':round(x,7),'coord_method':method,'tag_key':k,'tag_value':v,'tags_json':json.dumps(tags,ensure_ascii=False,sort_keys=True),'source_url':f'https://www.openstreetmap.org/{typ}/{ident}'}
    proc=(osmium.FileProcessor(str(pbf)).with_locations('flex_mem').with_areas(osmium.filter.KeyFilter(*KEYS)).with_filter(osmium.filter.KeyFilter(*KEYS)))
    for o in proc:
        tags=dict(o.tags)
        try:
            if isinstance(o,osmium.osm.Node):
                if categorize(tags): add('node',o.id,tags,o.location.lon,o.location.lat,'node')
            elif isinstance(o,osmium.osm.Way):
                if not categorize(tags): continue
                pts=[(n.lon,n.lat) for n in o.nodes if n.location.valid()]
                if len(pts)!=len(o.nodes) or not pts: inc('way_missing_nodes'); continue
                g=Polygon(pts) if len(pts)>=4 and pts[0]==pts[-1] else LineString(pts) if len(pts)>1 else None
                if g is None: inc('way_invalid');continue
                g=make_valid(g); pt=g.representative_point()
                add('way',o.id,tags,pt.x,pt.y,'way_representative_point')
            elif isinstance(o,osmium.osm.Area) and not o.from_way():
                ident=o.orig_id()
                if ident not in RIDS and not categorize(tags): continue
                g=polygonal(wkb.loads(wkbf.create_multipolygon(o),hex=True))
                if g is None or g.is_empty: inc('area_invalid');continue
                if ident in RIDS:
                    boundaries[ident]={'type':'Feature','properties':{'osm_id':ident,'name':tags.get('name',''),'admin_level':tags.get('admin_level','')},'geometry':mapping(g)}
                if categorize(tags):
                    pt=g.representative_point(); add('relation',ident,tags,pt.x,pt.y,'relation_representative_point')
        except (RuntimeError, ValueError, osmium.InvalidLocationError) as e:
            inc(type(e).__name__)
    RAW.mkdir(parents=True,exist_ok=True)
    missing=sorted(RIDS-set(boundaries))
    for ident in missing:
        boundaries[ident]=xml_boundary(ident)
    if set(boundaries)!=RIDS: raise RuntimeError('Не все границы получены')
    with gzip.open(RAW/'osm_candidates.csv.gz','wt',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,FIELDS);w.writeheader();w.writerows(items[k] for k in sorted(items))
    with gzip.open(RAW/'osm_boundaries.geojson.gz','wt',encoding='utf-8') as f: json.dump({'type':'FeatureCollection','features':[boundaries[k] for k in sorted(boundaries)]},f,ensure_ascii=False)
    meta={'url':'https://www.osmlab.ru/regions/RU-KR.pbf','pbf_timestamp':ts,'pbf_bytes':pbf.stat().st_size,'pbf_sha256':digest(pbf),'candidates':len(items),'boundaries':len(boundaries),'skipped':skipped,'supplemental_boundary_ids':missing,'scope':'региональный экстракт OSM; фильтр по выбранным тегам','reduced_snapshot':True}
    (RAW/'osm_manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print(meta,'seconds',round(time.monotonic()-start,1))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pbf',type=Path);args=p.parse_args();extract(args.pbf)

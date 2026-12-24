"""Графики по сохранённым данным; никаких генеративных чисел."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import shape
COLORS={'Услуги':'#216c91','Туризм':'#bd6c23','Промышленность':'#8c3768','Рынок труда':'#298350'}
def create_charts(out,s,series,geo,points):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
    def finish(fig,name):
        fig.tight_layout(rect=(0,.038,1,1) if name=='map.png' else None);fig.savefig(out/name,dpi=150,bbox_inches='tight',facecolor='white');plt.close(fig)
    ds=sorted(s['districts'],key=lambda x:x['services_per_10000'])
    fig,ax=plt.subplots(figsize=(9,7));ax.barh([d['district'] for d in ds],[d['services_per_10000'] for d in ds],color='#923826');ax.set_xlabel('Записей OSM на 10 000 жителей');ax.set_title('Отобранные записи сферы услуг / население');finish(fig,'services_per_capita.png')
    fig,ax=plt.subplots(figsize=(8,4.4))
    for ident,label in [('retail_index','Розничная торговля'),('food_index','Общепит'),('services_index','Платные услуги'),('industry_index','Промышленность')]:
        rr=[r for r in series if r['indicator_id']==ident];ax.plot([int(r['year']) for r in rr],[float(r['value']) for r in rr],marker='o',label=label)
    ax.axhline(100,color='gray',linestyle='--');ax.legend(fontsize=9);ax.set_xticks(range(2021,2026));ax.set_ylabel('% к предыдущему году');finish(fig,'economic_indices.png')
    fig,ax=plt.subplots(figsize=(8,4.3));rr=sorted(s['tourism_details'],key=lambda x:float(x['value']));ax.barh([r['district'] for r in rr],[float(r['value']) for r in rr],color='#bd6c23');ax.set_xlabel('Тысяч размещённых лиц');ax.set_title('Туризм: пять лидирующих территорий, 2025');finish(fig,'tourism.png')
    fig,ax=plt.subplots(figsize=(8,5));rr=sorted(s['districts'],key=lambda r:float(r['vacancies'] or 0))[-8:];ax.barh([r['district'] for r in rr],[int(r['vacancies'] or 0) for r in rr],color='#298350');ax.set_xlabel('Уникальных объявлений с геопривязкой');ax.set_title('Работа России: районы с наибольшим числом записей');finish(fig,'vacancies.png')
    fig,ax=plt.subplots(figsize=(8,9))
    for f in geo['features']:
        g=shape(f['geometry']);ps=[g] if g.geom_type=='Polygon' else list(g.geoms)
        for p in ps:
            x,y=p.exterior.xy;ax.fill(x,y,color='#e8eee8',zorder=0);ax.plot(x,y,color='#88999c',lw=.55,zorder=1)
    for d,color in COLORS.items():
        pp=[p for p in points if p[2]==d]
        if pp: ax.scatter([p[0] for p in pp],[p[1] for p in pp],s=4,alpha=.55,c=color,label=d)
    ax.set_aspect(1/.454);ax.set_xlabel('Долгота, °');ax.set_ylabel('Широта, °');ax.legend(loc='lower right',markerscale=2,fontsize=9);ax.set_title('Экономические записи в границах Карелии')
    fig.text(.04,.014,'© OpenStreetMap contributors, ODbL 1.0; Работа России. Снимки декабря 2026 г.',fontsize=8)
    finish(fig,'map.png')

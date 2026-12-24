"""Проверки исторического снимка; запуск после python run_all.py."""
import gzip,json,unittest,statistics,re
from pathlib import Path
from collections import Counter
import project
R=project.ROOT
class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=json.loads((R/'results/summary.json').read_text())
        cls.d=project.read_csv(R/'data/processed/district_metrics.csv')
        cls.o=project.read_csv(R/'data/processed/osm_objects.csv')
        cls.j=project.read_csv(R/'data/processed/vacancies.csv')
    def test_population(self):
        self.assertEqual(len(self.d),18)
        self.assertEqual(sum(int(x['population_2025']) for x in self.d),518950)
    def test_osm_accounting(self):
        self.assertEqual(len(self.o),6196)
        self.assertEqual(len(self.o)+len(project.read_csv(R/'data/processed/osm_unassigned.csv')),8360)
        self.assertEqual(len({(r['osm_type'],r['osm_id']) for r in self.o}),len(self.o))
        self.assertEqual(Counter(x['domain'] for x in self.o),{'Услуги':2133,'Туризм':3200,'Промышленность':863})
    def test_district_totals(self):
        for key,value in [('services_osm',2133),('tourism_osm',3200),('industry_osm',863),('vacancies',2382)]:
            self.assertEqual(sum(int(r[key]) for r in self.d),value)
    def test_spatial(self):
        with gzip.open(R/'data/raw/osm_boundaries.geojson.gz','rt') as f: sp=project.Spatial(json.load(f))
        self.assertEqual(len(sp.ids),18)
        self.assertEqual(sp.locate(34.36,61.79),(1020358,'assigned'))
        self.assertEqual(sp.locate(0,0),(None,'outside_region'))
        self.assertTrue(all(sp.locate(float(r['lon']),float(r['lat']))==(int(r['district_id']),'assigned') for r in self.o))
    def test_vacancies(self):
        self.assertEqual(len(self.j),2513)
        self.assertEqual(len({r['vacancy_id'] for r in self.j}),2513)
        self.assertEqual(Counter(r['geo_status'] for r in self.j),{'assigned':2382,'no_coordinates':131})
        self.assertEqual(self.s['vacancy_failed_pages'],[])
        self.assertEqual(self.s['vacancy_duplicate_rows'],1)
    def test_wages(self):
        vals=[project.salary_min(r) for r in self.j]; vals=[v for v in vals if v is not None]
        self.assertEqual(len(vals),2510)
        self.assertEqual(statistics.median(vals),51000)
        self.assertIsNone(project.salary_min({'salary_min':'0','currency':'RUB'}))
        self.assertIsNone(project.salary_min({'salary_min':'100','currency':'USD'}))
    def test_rate(self):
        self.assertAlmostEqual(project.rate(87,10451),83.24562242847)
        self.assertIsNone(project.rate(1,0))
        for r in self.d:
            self.assertAlmostEqual(float(r['services_per_10000']),round(project.rate(int(r['services_osm']),int(r['population_2025'])),2))
    def test_tourism(self):
        self.assertEqual(self.s['tourism_top5_thousands'],537.2)
        self.assertAlmostEqual(self.s['tourism_top5_share_pct'],round(537.2/732.7*100,2))
    def test_map(self):
        html=(R/'results/map.html').read_text()
        # payload uses a script tag followed by JS; inspect exact embedded JSON
        m=re.search(r'<script[^>]*id="data"[^>]*>(.*?)</script>',html,re.S)
        if not m:
            m=re.search(r'const DATA\s*=\s*(\{.*?\});',html,re.S)
        self.assertIsNotNone(m)
        payload=json.loads(m.group(1))
        self.assertEqual(len(payload['points']),8578)
        self.assertEqual(len(payload['geo']['features']),19)
    def test_graphs(self):
        for name in ['map','economic_indices','vacancies','tourism','services_per_capita']:
            self.assertTrue((R/'results'/f'{name}.png').read_bytes().startswith(b'\x89PNG'))
if __name__=='__main__':unittest.main()

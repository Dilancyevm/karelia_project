"""Одна команда для воспроизводимости; --refresh обновляет открытые API и дамп."""
import argparse,urllib.request,shutil,tempfile
from pathlib import Path
import project
import collect_population,fetch_jobs
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--refresh',action='store_true');parser.add_argument('--pbf',type=Path);args=parser.parse_args()
    if args.refresh:
        import extract_osm
        # Полный PBF большой; временный файл не помещается в GitHub.
        with tempfile.TemporaryDirectory() as d:
            p=args.pbf or Path(d)/'RU-KR.pbf'
            if not args.pbf:
                with urllib.request.urlopen(urllib.request.Request('https://www.osmlab.ru/regions/RU-KR.pbf',headers={'User-Agent':'SPbU-Karelia-project/1.0'}),timeout=180) as r,p.open('wb') as f:shutil.copyfileobj(r,f)
            extract_osm.extract(p)
        collect_population.run();fetch_jobs.run()
        # Региональная статистика из сборника и пресс-релиза обновляется отдельно вручную.
    project.run()
if __name__=='__main__':main()

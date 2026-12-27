"""Download the supplied dataset and extract its CSV and configuration files."""
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
URL = 'https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip'
FILES = {'orders.csv', 'customers.csv', 'stores.csv', 'riders.csv',
         'experiment_assignment.csv', 'cost_sheet.json', 'cost_rider_by_hour.csv',
         'questions.md', 'README.md'}

def download():
    data = ROOT / 'data'
    data.mkdir(exist_ok=True)
    archive = data / 'night_owl.zip'
    if not archive.exists():
        urlretrieve(URL, archive)
    target = data / 'raw'
    target.mkdir(exist_ok=True)
    with ZipFile(archive) as z:
        for name in FILES:
            (target / name).write_bytes(z.read(name))
    print(f'Dataset ready in {target}')


if __name__ == '__main__':
    download()

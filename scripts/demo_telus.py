"""Run from the project root with python3 -m scripts.demo_telus NEW_DIRECTORY."""
from argparse import ArgumentParser
from pathlib import Path

from credit_monitor.evidence import CreditError
from credit_monitor.memo import MemoService
from credit_monitor.memo_export import export_memo, verify_memo
from credit_monitor.published import PublishedService
from credit_monitor.store import Store

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/source-backed/telus-2024q1/manifest.json'
JUNE = '2024-06-01T00:00:00Z'


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    root = parser.parse_args().directory
    root.mkdir(parents=True,exist_ok=False)
    store = Store(root/'store')
    published = PublishedService(store)
    memos = MemoService(store)
    record = published.run(FIXTURE,JUNE,'source_available')
    key = record['calculation_id']
    draft = memos.from_published(key,JUNE,'source_available')
    export_memo(store,draft['memo_id'],root/'bundle')
    receipt = verify_memo(root/'bundle')
    print((root/'bundle/memo.md').read_text())
    print('Offline arithmetic replay',receipt['status'])
    for date,mode in [('2024-05-08T00:00:00Z','source_available'),(JUNE,'system_known')]:
        unavailable = published.run(FIXTURE,date,mode)
        if unavailable['status']!='unresolved' or unavailable['periods']:
            raise RuntimeError('Unexpected historical disclosure')
        try:
            memos.from_published(key,date,mode)
        except CreditError as exc:
            if exc.code!='memo_cutoff':
                raise
            print(date,mode,unavailable['reasons'],'· saved calculation refused')
        else:
            raise RuntimeError('Memo reused an ineligible result')


if __name__ == '__main__':
    main()

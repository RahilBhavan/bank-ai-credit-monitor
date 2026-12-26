"""Read one public exhibit excerpt on stdin. No source retention or approval."""
import argparse
from hashlib import sha256
import json
import sys

from credit_monitor.term_extraction import schedule_candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('accession')
    args = parser.parse_args()
    text = sys.stdin.read().strip()
    if not text:
        parser.error('Supply the identified exhibit excerpt')
    digest = sha256(text.encode()).hexdigest()
    doc = dict(document_id=args.accession, text_sha256=digest, coverage='excerpt',
               ingest_status='excerpt_only', source_kind='public_web_reader')
    result = schedule_candidates(doc, text)
    print(json.dumps(dict(accession=args.accession, excerpt_sha256=digest,
                          candidates=len(result['candidates']), unresolved=result['unresolved'])))


if __name__ == '__main__':
    main()

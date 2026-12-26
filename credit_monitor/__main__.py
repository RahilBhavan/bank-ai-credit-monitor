"""Use python -m credit_monitor; optional installed console name: credit-review."""
import argparse
import json
from pathlib import Path
import sqlite3
from .acquisition import fetch
from .evidence import CreditError, read_json
from .export import export_review, verify_bundle
from .research import build_review
from .store import Store


def main():
    parser = argparse.ArgumentParser(description='Local evidence-backed corporate credit research')
    parser.add_argument('--store', type=Path, default=Path('artifacts/credit-data'))
    sub = parser.add_subparsers(dest='command', required=True)
    cmd = sub.add_parser('import')
    cmd.add_argument('--manifest', type=Path, required=True)
    cmd = sub.add_parser('review')
    cmd.add_argument('--issuer', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available', 'system_known'], required=True)
    cmd = sub.add_parser('export')
    cmd.add_argument('--review', required=True)
    cmd.add_argument('--out', type=Path, required=True)
    cmd = sub.add_parser('verify')
    cmd.add_argument('bundle', type=Path)
    sub.add_parser('reconcile')
    cmd = sub.add_parser('fetch')
    cmd.add_argument('--url', required=True)
    cmd.add_argument('--out', type=Path, required=True)
    cmd.add_argument('--user-agent', required=True)
    cmd = sub.add_parser('extract-terms')
    cmd.add_argument('--document', required=True)
    cmd = sub.add_parser('propose-terms')
    cmd.add_argument('--proposal', type=Path, required=True)
    cmd.add_argument('--expected-revision', type=int, required=True)
    cmd.add_argument('--key', required=True)
    for name in ['terms', 'term-history']:
        cmd = sub.add_parser(name)
        cmd.add_argument('--version', required=True)
    cmd = sub.add_parser('decide-terms')
    cmd.add_argument('--version', required=True)
    cmd.add_argument('--proposal-hash', required=True)
    cmd.add_argument('--expected-revision', type=int, required=True)
    cmd.add_argument('--decision', choices=['approve','reject'], required=True)
    cmd.add_argument('--scope', choices=['synthetic_test','human_review'], required=True)
    cmd.add_argument('--reason', required=True)
    cmd.add_argument('--key', required=True)
    cmd.add_argument('--attest-reviewed', action='store_true', help='Operator attests applicability, complete definitions/inputs/exceptions and relevant competence; not authenticated qualification')
    cmd = sub.add_parser('calculate-contract')
    cmd.add_argument('--version', required=True)
    cmd.add_argument('--testing-date', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd = sub.add_parser('contract-calculation')
    cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('import-metrics')
    cmd.add_argument('--root', type=Path, required=True, help='Read-only pinned metrics snapshot checkout/copy')
    cmd = sub.add_parser('import-synthetic-facts')
    cmd.add_argument('--batch', type=Path, required=True)
    sub.add_parser('fact-history')
    cmd = sub.add_parser('accounting-calculation')
    cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('calculate-fcf')
    cmd.add_argument('--issuer', required=True)
    cmd.add_argument('--start', required=True)
    cmd.add_argument('--end', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd.add_argument('--source-kind', choices=['real_source','synthetic'], required=True)
    cmd = sub.add_parser('published-reconstruct')
    cmd.add_argument('--fixture', type=Path, required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd = sub.add_parser('published-calculation')
    cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('benchmark-prepare')
    cmd.add_argument('--out', type=Path, required=True)
    cmd = sub.add_parser('benchmark-input')
    cmd.add_argument('--panel', type=Path, required=True)
    cmd.add_argument('--task', required=True)
    cmd = sub.add_parser('benchmark-evaluate')
    cmd.add_argument('--panel', type=Path, required=True)
    cmd.add_argument('--predictions', type=Path)
    cmd = sub.add_parser('dependency-capture')
    cmd.add_argument('--version', required=True)
    cmd.add_argument('--testing-date', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    for name in ['dependency-graph','dependency-impact']:
        cmd = sub.add_parser(name)
        cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('dependency-replay')
    cmd.add_argument('--graph', required=True)
    cmd.add_argument('--testing-date', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd = sub.add_parser('dependency-compare')
    cmd.add_argument('--before', required=True)
    cmd.add_argument('--after', required=True)
    cmd = sub.add_parser('inventory-create')
    cmd.add_argument('--before')
    cmd.add_argument('--after', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd.add_argument('--impact')
    cmd = sub.add_parser('inventory-rank')
    cmd.add_argument('--id', required=True)
    cmd.add_argument('--method', choices=['B0','B1','dependency'], default='dependency')
    cmd.add_argument('--labels')
    cmd.add_argument('--budget', type=int, default=10)
    cmd = sub.add_parser('inventory-override')
    cmd.add_argument('--id', required=True)
    cmd.add_argument('--item', required=True)
    cmd.add_argument('--priority', type=int, required=True)
    cmd.add_argument('--disposition', choices=['keep','investigate','dismiss'], required=True)
    cmd.add_argument('--reason', required=True)
    cmd.add_argument('--expected-revision', type=int, required=True)
    cmd = sub.add_parser('inventory-labels')
    cmd.add_argument('--id', required=True)
    cmd.add_argument('--file', type=Path, required=True)
    cmd = sub.add_parser('model-run')
    cmd.add_argument('--context', type=Path, required=True)
    cmd.add_argument('--replay', type=Path, required=True)
    cmd = sub.add_parser('model-request')
    cmd.add_argument('--context', type=Path, required=True)
    cmd = sub.add_parser('model-response')
    cmd.add_argument('--request', type=Path, required=True)
    cmd.add_argument('--response', type=Path, required=True)
    cmd = sub.add_parser('model-run-record')
    cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('memo-published')
    cmd.add_argument('--id', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd = sub.add_parser('memo-from-run')
    cmd.add_argument('--run', required=True)
    cmd.add_argument('--as-of', required=True)
    cmd.add_argument('--mode', choices=['source_available','system_known'], required=True)
    cmd.add_argument('--title', default='Credit investigation memo')
    for name in ['memo','memo-history']:
        cmd = sub.add_parser(name);cmd.add_argument('--id', required=True)
    cmd = sub.add_parser('memo-change')
    cmd.add_argument('--id', required=True);cmd.add_argument('--expected-revision', type=int, required=True)
    cmd.add_argument('--action', choices=['review_claim','dispose_unknown','edit_claim','refresh_sources'], required=True)
    cmd.add_argument('--payload', type=Path, required=True)
    cmd = sub.add_parser('memo-export')
    cmd.add_argument('--id', required=True);cmd.add_argument('--out', type=Path, required=True)
    cmd = sub.add_parser('memo-verify');cmd.add_argument('bundle', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'memo-verify':
            from .memo_export import verify_memo
            result=verify_memo(args.bundle)
        elif args.command == 'benchmark-prepare':
            from .benchmark_sources import prepare_panel
            result = prepare_panel(args.out)
        elif args.command in {'benchmark-input','benchmark-evaluate'}:
            from .benchmark import read_input, evaluate_panel
            result = read_input(args.panel,args.task) if args.command == 'benchmark-input' else evaluate_panel(args.panel,read_json(args.predictions) if args.predictions else None)
        elif args.command == 'verify':
            result = verify_bundle(args.bundle)
        elif args.command == 'fetch':
            result = fetch(args.url, args.out, args.user_agent)
        else:
            store = Store(args.store)
            if args.command == 'import':
                result = store.import_manifest(args.manifest)
            elif args.command == 'review':
                result = build_review(store, args.issuer, args.as_of, args.mode)
            elif args.command == 'export':
                result = export_review(store, args.review, args.out)
            elif args.command == 'reconcile':
                result = store.reconcile()
            elif args.command.startswith('memo'):
                from .memo import MemoService
                from .memo_export import export_memo
                memos=MemoService(store)
                if args.command=='memo-published':result=memos.from_published(args.id,args.as_of,args.mode)
                elif args.command=='memo-from-run':result=memos.from_run(args.run,args.as_of,args.mode,args.title)
                elif args.command=='memo':result=memos.get(args.id)
                elif args.command=='memo-history':result=memos.history(args.id)
                elif args.command=='memo-export':result=export_memo(store,args.id,args.out)
                else:result=memos.change(args.id,args.expected_revision,args.action,read_json(args.payload))
            elif args.command in {'model-request','model-response'}:
                from .subscription_exchange import SubscriptionExchange
                exchange=SubscriptionExchange(store)
                result=exchange.prepare(read_json(args.context)) if args.command=='model-request' else exchange.accept(read_json(args.request),read_json(args.response))
            elif args.command in {'model-run','model-run-record'}:
                from .model_boundary import ProposalService,ReplayBackend
                models=ProposalService(store)
                result=models.run(read_json(args.context),ReplayBackend(read_json(args.replay))) if args.command=='model-run' else models.get(args.id)
            elif args.command.startswith('inventory-'):
                from .inventory import InventoryService
                inventories=InventoryService(store)
                if args.command=='inventory-create': result=inventories.create(args.before,args.after,args.as_of,args.mode,args.impact)
                elif args.command=='inventory-rank': result=inventories.rank(args.id,args.method,args.labels,args.budget)
                elif args.command=='inventory-labels': result=inventories.import_labels(args.id,read_json(args.file))
                else: result=inventories.override(args.id,args.item,args.priority,args.disposition,args.reason,args.expected_revision)
            elif args.command.startswith('dependency-'):
                from .dependencies import GraphService
                graphs = GraphService(store)
                if args.command == 'dependency-capture':
                    result = graphs.capture(args.version,args.testing_date,args.as_of,args.mode)
                elif args.command == 'dependency-replay':
                    result = graphs.replay(args.graph,args.testing_date,args.as_of,args.mode)
                elif args.command == 'dependency-compare':
                    result = graphs.compare(args.before,args.after)
                elif args.command == 'dependency-impact':
                    result = graphs.impact(args.id)
                else:
                    result = graphs.get(args.id)
            elif args.command in {'published-reconstruct','published-calculation'}:
                from .published import PublishedService
                published = PublishedService(store)
                result = published.run(args.fixture,args.as_of,args.mode) if args.command == 'published-reconstruct' else published.get(args.id)
            elif args.command in {'import-metrics','import-synthetic-facts','fact-history','calculate-fcf','accounting-calculation'}:
                from .financial_store import FinancialService
                financial = FinancialService(store)
                if args.command == 'import-metrics':
                    result = financial.import_metrics(args.root)
                elif args.command == 'import-synthetic-facts':
                    result = financial.import_synthetic(read_json(args.batch))
                elif args.command == 'fact-history':
                    result = financial.history()
                elif args.command == 'accounting-calculation':
                    result = financial.calculation(args.id)
                else:
                    result = financial.calculate(args.issuer,args.start,args.end,args.as_of,args.mode,args.source_kind)
            else:
                from .term_store import TermService
                from .term_extraction import extract_candidates
                terms = TermService(store)
                if args.command == 'extract-terms':
                    result = extract_candidates(store,args.document)
                elif args.command == 'propose-terms':
                    result = terms.propose(read_json(args.proposal),args.expected_revision,args.key)
                elif args.command == 'terms':
                    result = terms.get(args.version)
                elif args.command == 'term-history':
                    result = terms.history(args.version)
                elif args.command == 'decide-terms':
                    result = terms.decide(args.version,args.proposal_hash,args.expected_revision,args.decision,args.scope,args.reason,args.key,args.attest_reviewed)
                elif args.command == 'calculate-contract':
                    result = terms.calculate(args.version,args.testing_date,args.as_of,args.mode)
                else:
                    result = terms.calculation(args.id)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except CreditError as exc:
        print(json.dumps({'status': 'error', 'code': exc.code, 'message': str(exc)}))
        return 2
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
        # Do not expose SQL, filesystem contents or provider data in a traceback.
        print(json.dumps({'status': 'error', 'code': 'invalid_or_unavailable_local_data', 'error_type': type(exc).__name__}))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

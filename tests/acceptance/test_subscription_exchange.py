"""Manual exchange binds inputs and retains all existing model safety controls."""
from copy import deepcopy
import test_model_boundary as model_tests
from test_formula_dependencies import ImpactFixture
from credit_monitor.subscription_exchange import SubscriptionExchange
from credit_monitor.model_boundary import ProposalService, ReplayBackend
from credit_monitor.evidence import CreditError


class SubscriptionExchangeTests(ImpactFixture):
    context = model_tests.ModelBoundary.context
    final = model_tests.ModelBoundary.final
    def response(self, request):
        return {'schema_version': 'subscription-response.v1',
                'request_hash': request['request_hash'],
                'provenance': {'model': 'test-model', 'session': 'test-session',
                               'origin': 'subscription_assisted_manual_exchange'},
                'proposal': self.final()['proposal']}

    def test_bound_exchange_and_replay_have_distinct_identity(self):
        exchange = SubscriptionExchange(self.store)
        request = exchange.prepare(self.context())
        response = self.response(request)
        record = exchange.accept(request, response)
        self.assertEqual(record['status'], 'completed')
        self.assertEqual(record['backend'], 'subscription_assisted_manual_exchange')
        self.assertEqual(record['live_model_performance'], 'not_evaluated')
        self.assertEqual(exchange.accept(request, response), record)
        replay = ProposalService(self.store).run(self.context(), ReplayBackend([self.final()]))
        self.assertNotEqual(replay['run_id'], record['run_id'])
        changed = deepcopy(response)
        changed['provenance']['session'] = 'other-session'
        self.assertNotEqual(exchange.accept(request, changed)['run_id'], record['run_id'])

    def test_reject_tampered_request_and_cross_request_response(self):
        exchange = SubscriptionExchange(self.store)
        request = exchange.prepare(self.context())
        response = self.response(request)
        changed = deepcopy(request)
        changed['source_windows'][0]['span']['quote'] = 'invented'
        with self.assertRaises(CreditError): exchange.accept(changed, response)
        response['request_hash'] = '0' * 64
        with self.assertRaises(CreditError): exchange.accept(request, response)

    def test_reject_forged_numeric_or_unsupported_claim(self):
        exchange = SubscriptionExchange(self.store)
        request = exchange.prepare(self.context())
        for claim in [
            {'text': 'Ratio is 2', 'kind': 'question', 'evidence': [], 'contrary_evidence': [], 'calculation_refs': []},
            {'text': 'Borrower complies', 'kind': 'observation', 'evidence': [], 'contrary_evidence': [], 'calculation_refs': []},
        ]:
            response = self.response(request)
            response['proposal']['claims'] = [claim]
            with self.assertRaises(CreditError): exchange.accept(request, response)
        response = self.response(request)
        span = deepcopy(request['source_windows'][0]['span'])
        span['quote'] = 'forged'
        response['proposal']['claims'][0]['evidence'] = [span]
        with self.assertRaises(CreditError): exchange.accept(request, response)

    def test_reject_claimed_independent_origin_and_extra_tools(self):
        exchange = SubscriptionExchange(self.store)
        request = exchange.prepare(self.context())
        response = self.response(request)
        response['provenance']['origin'] = 'independent_expert'
        with self.assertRaises(CreditError): exchange.accept(request, response)
        response = self.response(request)
        response['tools'] = [{'name': 'approve'}]
        with self.assertRaises(CreditError): exchange.accept(request, response)

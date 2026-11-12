"""Builder-authored evaluation protocol examples; no independent outcomes."""
from copy import deepcopy
import unittest
from credit_monitor.evidence import CreditError
from credit_monitor.evaluation import validate_split,score,adjudicate,study_packet,analyze_study
class Evaluation(unittest.TestCase):
    def manifest(self):return {'schema_version':'evaluation-cases.v1','cases':[{'id':'a','issuer':'one','family':'f','split':'development','exposed':True},{'id':'b','issuer':'two','family':'g','split':'validation','exposed':False}]}
    def test_transitive_split_and_exposure_denied(self):
        m=self.manifest();self.assertEqual(validate_split(m)['components'],2)
        m['cases']+=[{'id':'c','issuer':'one','family':'g','split':'development','exposed':True}]
        with self.assertRaises(CreditError):validate_split(m)
        m=self.manifest();m['cases'][0]['split']='sealed'
        with self.assertRaises(CreditError):validate_split(m)
    def test_metrics_keep_unsupported_missing_and_wrong_context_denominators(self):
        target={'fields':{'amount':{'value':'10','unit':'USD'}},'spans':['s1','s2'],'semantic':{'c':'supported','d':'contradicted'},'numeric':{'n':{'eligible':True,'value':'1/3','issuer':'one','period':'2025','unit':'ratio'},'u':{'eligible':False}}}
        prediction={'fields':{'amount':{'value':'10','unit':'CAD'},'invented':1},'spans':['s1'],'semantic':{'c':'supported','d':'supported'},'numeric':{'n':{'status':'computed','value':'1/3','issuer':'two','period':'2025','unit':'ratio'},'u':{'status':'uncomputed'}}}
        r=score(target,prediction);self.assertEqual(r['fields']['precision'],0);self.assertEqual(r['spans']['recall'],.5);self.assertEqual(r['numeric']['correct_attempts'],0);self.assertEqual(r['numeric']['correct_abstentions'],1);self.assertEqual(r['semantic']['contradicted'],1)
        self.assertIsNone(score({'fields':{},'spans':[],'semantic':{},'numeric':{}},{'fields':{},'spans':[],'semantic':{},'numeric':{}})['fields']['precision'])
    def test_adjudication_keeps_ratings_and_conflict(self):
        ratings=[{'reviewer':'alice','origin':'external_attested','qualifications':'credit analyst','blinded_receipt':'receipt-a','labels':{'x':'yes','y':'yes'}},{'reviewer':'bob','origin':'external_attested','qualifications':'credit analyst','blinded_receipt':'receipt-b','labels':{'x':'yes','y':'no'}}]
        r=adjudicate(ratings,{},['builder']);self.assertEqual(r['unresolved'],['y']);self.assertEqual(r['agreement'],.5);self.assertEqual(r['original_ratings'],ratings)
        bad=deepcopy(ratings);bad[0]['reviewer']='builder'
        with self.assertRaises(CreditError):adjudicate(bad,{},['builder'])
    def test_blank_study_does_not_invent_observations(self):
        p=study_packet(['case-a','case-b'],['anon-a','anon-b']);self.assertEqual(analyze_study(p,[])['status'],'not_evaluated');self.assertEqual(p['assignments'][0]['sequence'],'AB');self.assertEqual(p['assignments'][1]['sequence'],'BA')
        with self.assertRaises(CreditError):analyze_study(p,[{'origin':'model'}])
    def test_numeric_exact_context_and_counterbalanced_transport(self):
        gold={'eligible':True,'value':'1/3','issuer':'one','period':'2025','unit':'ratio','definition':'approved-v','as_of':'2025-01-01','sign':'positive','tier':'synthetic'}
        target={'fields':{},'spans':[],'semantic':{},'numeric':{'n':gold}}
        predicted={'fields':{},'spans':[],'semantic':{},'numeric':{'n':{**gold,'status':'computed'}}}
        self.assertEqual(score(target,predicted)['numeric']['correct_attempts'],1)
        predicted['numeric']['n']['definition']='different'
        self.assertEqual(score(target,predicted)['numeric']['correct_attempts'],0)
        p=study_packet(['case-a','case-b'],['synthetic-a','synthetic-b']);rows=[]
        for assignment in p['assignments']:
            for i,condition in enumerate(assignment['sequence']):
                rows.append({'participant':assignment['participant'],'condition':condition,'case':assignment['case_pair'][i],'seconds':100 if condition=='A' else 80,'errors':0,'origin':'human_observed','consent_receipt':'SYNTHETIC_TRANSPORT_ONLY','completion_receipt':'BUILDER_FIXTURE_NOT_REAL_OBSERVATION'})
        result=analyze_study(p,rows);self.assertEqual(result['paired_seconds_saved_mean'],20)
        self.assertEqual(result['status'],'descriptive_only')
        with self.assertRaises(CreditError):analyze_study(p,rows+[rows[0]])
    def test_method_case_and_macro_denominators(self):
        from credit_monitor.evaluation import compare_methods,aggregate_ranking
        empty={'fields':{},'spans':[],'semantic':{},'numeric':{}}
        with self.assertRaises(CreditError):compare_methods(self.manifest(),{'a':empty,'b':empty},{'B0':{'a':empty}})
        rows=[{'issuer_id':'one','family_id':'f','important_total':2,'important_retrieved':1,'unsupported_selected':0,'selected':1,'misses':['omission']}]
        self.assertEqual(aggregate_ranking(rows)['issuer_macro_recall'],.5)

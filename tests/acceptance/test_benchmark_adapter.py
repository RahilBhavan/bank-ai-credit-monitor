"""C17 expectations authored before adapter behavior; synthetic attacks, external labels separate."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from credit_monitor.benchmark import adapt, execute_program, score, create_panel, read_input, evaluate_panel
from credit_monitor.evidence import CreditError, fingerprint


def example():
    return {'id':'SYNTHETIC/2025/report-0','pre_text':['Synthetic issuer A, FY2025.'],
            'post_text':['USD millions.'],'table':[['Year','2025','2024'],['Cash','12','8']],
            'qa':{'question':'What is the change in cash?','program':'subtract(12, 8)','exe_ans':4,
                  'gold_inds':{'SECRET_LABEL':'DO_NOT_FORWARD'},'model_input':['DO_NOT_FORWARD']},
            'answer':'DO_NOT_FORWARD','text_retrieved':['DO_NOT_FORWARD']}

PROV={'repository':'synthetic://unit-test','commit':'a'*40,'source_sha256':'b'*64,'example_index':0,'exposure':'synthetic_test'}


class BenchmarkAdapter(unittest.TestCase):
    def test_gold_metadata_never_in_public_input(self):
        public,private=adapt(example(),'FinQA',PROV)
        self.assertEqual(set(public),{'schema_version','pre_text','post_text','table','questions'})
        self.assertNotIn('DO_NOT_FORWARD',json.dumps(public));self.assertNotIn('subtract(',json.dumps(public))
        self.assertEqual(private['program'],'subtract(12, 8)');self.assertEqual(private['answer'],'4')

    def test_injected_gold_variants_are_excluded(self):
        raw=example();public,_=adapt(raw,'FinQA',PROV)
        for key in ['qa','gold_inds','program','exe_ans','answer','model_input','annotation','filename','table_ori','table_retrieved_all']:
            changed=deepcopy(raw)
            if key=='qa':changed['qa'].update(program='GOLD_INJECTION',exe_ans='GOLD_INJECTION',gold_inds={'x':'GOLD_INJECTION'})
            else:changed[key]={'program':'GOLD_INJECTION'}
            with self.subTest(key=key):self.assertEqual(adapt(changed,'FinQA',PROV)[0],public)

    def test_nontext_payload_in_allowed_fields_rejected(self):
        for field in ['pre_text','table','post_text']:
            raw=example();raw[field]=[{'answer':'hidden'}]
            with self.subTest(field=field),self.assertRaises(CreditError):adapt(raw,'FinQA',PROV)

    def test_swapped_issuer_or_period_has_new_identity(self):
        public,private=adapt(example(),'FinQA',PROV)
        for what in ['issuer','period']:
            raw=example()
            if what=='issuer':raw['pre_text']=['Synthetic issuer B, FY2025.']
            else:raw['table'][0][1]='2026'
            changed,other=adapt(raw,'FinQA',PROV)
            self.assertNotEqual(other['task_id'],private['task_id'])
            with self.assertRaises(CreditError):score(changed,private,None)

    def test_conv_uses_questions_only_no_gold_history(self):
        raw=example();raw['annotation']={'dialogue_break':['What is cash?','And its change?'],
            'turn_program':['12','subtract(12, 8)'],'exe_ans_list':[12,4],'answer_list':['SECRET_GOLD']}
        public,private=adapt(raw,'ConvFinQA',PROV,turn=1)
        self.assertEqual(public['questions'],['What is cash?','And its change?'])
        self.assertNotIn('SECRET_GOLD',json.dumps(public));self.assertEqual(private['question_index'],1)
        with self.assertRaises(CreditError):adapt(raw,'ConvFinQA',PROV,turn=2)

    def test_exact_arithmetic_constants_references_and_zero(self):
        r=execute_program('subtract(60.94, 25.14), divide(#0, 25.14)')
        self.assertEqual((r['numerator'],r['denominator']),(1790,1257))
        self.assertEqual(execute_program('divide(637, const_5)')['numerator'],637)
        self.assertEqual(execute_program('multiply(2, const_m1)')['numerator'],-2)
        self.assertEqual(execute_program('divide(1, 0)')['status'],'refused')

    def test_unsupported_hostile_or_forward_reference_refused(self):
        for program in ['table_sum(cash, none)','exp(2, 1000000)','__import__(os)','add(#0, 1)','1;print(1)']:
            with self.subTest(program=program):self.assertEqual(execute_program(program)['status'],'refused')

    def test_program_accuracy_and_execution_accuracy_distinct(self):
        public,private=adapt(example(),'FinQA',PROV)
        pred={'input_hash':fingerprint(public),'program':'add(2, 2)'}
        s=score(public,private,pred)
        self.assertTrue(s['prediction_execution_match']);self.assertFalse(s['prediction_program_match'])
        self.assertTrue(s['oracle_execution_match'])

    def test_wrong_units_scale_is_not_automatically_fixed(self):
        public,private=adapt(example(),'FinQA',PROV)
        s=score(public,private,{'input_hash':fingerprint(public),'program':'multiply(4, 100)'})
        self.assertFalse(s['prediction_execution_match'])

    def test_missing_labels_not_invented(self):
        raw=example();del raw['qa']['exe_ans']
        _,private=adapt(raw,'FinQA',PROV)
        self.assertIsNone(private['answer']);self.assertEqual(private['label_status'],'unavailable')

    def test_panel_retry_immutability_restart_and_all_denominators(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)/'panel'
            p,o=adapt(example(),'FinQA',PROV)
            m=create_panel([(p,o)],root)
            self.assertEqual(read_input(root,o['task_id']),p)
            result=evaluate_panel(root)
            self.assertEqual(result['total_tasks'],1);self.assertEqual(result['baseline_refusals'],1)
            self.assertEqual(result['candidate_model'],'not_evaluated')
            with self.assertRaises(CreditError):create_panel([(p,o)],root)
            (root/'inputs'/f"{o['task_id']}.json").write_text('{}')
            with self.assertRaises(CreditError):read_input(root,o['task_id'])

    def test_unsupported_oracle_stays_in_denominator(self):
        with TemporaryDirectory() as directory:
            raw=example();raw['qa']['program']='table_sum(cash, none)'
            pair=adapt(raw,'FinQA',PROV);root=Path(directory)/'panel';create_panel([pair],root)
            r=evaluate_panel(root)
            self.assertEqual(r['total_tasks'],1);self.assertEqual(r['oracle_refusals'],1)
            self.assertEqual(r['oracle_matches'],0)


if __name__=='__main__':unittest.main()

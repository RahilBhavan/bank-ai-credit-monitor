"""Synthetic controller reconciliation checks; never operates on the project state."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_loop import digest, LoopError
from migrate_council_20261109 import migrate


class MigrationChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        def write(name,value):
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(json.dumps(value) if not isinstance(value,str) else value)
        self.write=write
        row={'id':'S1','depends_on':[],'criteria':['AC-1'],'outcome':'old'}
        old={'schema_version':1,'model':'gpt-6.1-sol','max_corrective_passes_per_slice':1,'slices':[row]}
        new={**old,'slices':[row,{'id':'S2','depends_on':['S1'],'criteria':['AC-2'],'outcome':'added'}]}
        write('before/docs/implementation/queue.json',old);write('docs/implementation/queue.json',new)
        self.state={'owner_thread':'owner','active':None,'paused':True,'schedule':{'id':'unchanged'},
                    'contract_hashes':{'docs/implementation/queue.json':digest(self.root/'before/docs/implementation/queue.json')},
                    'slices':{'S1':{'status':'passed','corrective_passes_used':1,'evidence':{}}},'history':[{'command':'prior'}]}
        write('.build-loop/state.json',self.state);write('inputs.json',{'inputs':[]})
        self.receipt={'before_state_sha256':digest(self.root/'.build-loop/state.json'),'owner_thread':'owner',
                      'before_directory':'before','old_contract_hashes':self.state['contract_hashes'],
                      'new_contract_hashes':{'docs/implementation/queue.json':digest(self.root/'docs/implementation/queue.json')},
                      'input_receipts':'inputs.json','added_slices':['S2'],'migration_id':'test-only','authority':'synthetic test'}
        write('receipt.json',self.receipt)

    def test_dry_run_and_apply_preserve_authority_and_history(self):
        migrate(self.root,'receipt.json','owner')
        self.assertEqual(json.loads((self.root/'.build-loop/state.json').read_text()),self.state)
        migrate(self.root,'receipt.json','owner',True)
        after=json.loads((self.root/'.build-loop/state.json').read_text())
        for key in ['owner_thread','paused','schedule','active']:self.assertEqual(after[key],self.state[key])
        self.assertEqual(after['slices']['S1'],self.state['slices']['S1'])
        self.assertEqual(after['history'][:-1],self.state['history'])
        self.assertEqual(after['slices']['S2']['status'],'pending')
        with self.assertRaises(LoopError):migrate(self.root,'receipt.json','owner',True)

    def test_stale_state_refused(self):
        self.write('.build-loop/state.json',{**self.state,'paused':False})
        with self.assertRaisesRegex(LoopError,'Stale'):migrate(self.root,'receipt.json','owner',True)

    def test_unknown_owner_refused(self):
        with self.assertRaisesRegex(LoopError,'recorded owner'):migrate(self.root,'receipt.json','other',True)

    def test_accepted_slice_contract_cannot_be_rewritten(self):
        p=self.root/'docs/implementation/queue.json';q=json.loads(p.read_text());q['slices'][0]['outcome']='rewritten'
        self.write('docs/implementation/queue.json',q)
        self.receipt['new_contract_hashes']['docs/implementation/queue.json']=digest(p)
        self.write('receipt.json',self.receipt)
        with self.assertRaisesRegex(LoopError,'accepted slice'):migrate(self.root,'receipt.json','owner',True)


if __name__=='__main__':unittest.main()

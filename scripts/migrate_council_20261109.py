"""One-shot explicit user-authorized contract reconciliation; never resets loop history."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from build_loop import atomic_json, digest, load_queue, local_path, locked, LoopError, stamp


def migrate(root, receipt_name, owner, apply=False):
    receipt_path=local_path(root,receipt_name)
    receipt=json.loads(receipt_path.read_text())
    with locked(root) as state_path:
        if digest(state_path)!=receipt['before_state_sha256']:
            raise LoopError('Stale or already-applied migration; do not reset history')
        state=json.loads(state_path.read_text())
        if state['active'] or state['owner_thread']!=owner or receipt['owner_thread']!=owner:
            raise LoopError('Migration requires the recorded owner and no active slice')
        before=local_path(root,receipt['before_directory'])
        if state['contract_hashes']!=receipt['old_contract_hashes']:
            raise LoopError('Old contract differs from explicit receipt')
        if set(receipt['new_contract_hashes'])!=set(state['contract_hashes']):
            raise LoopError('Cannot silently add/remove pinned contract files')
        for name,expected in state['contract_hashes'].items():
            if digest(before/name)!=expected:
                raise LoopError('Archived old contract changed')
        for name,expected in receipt['new_contract_hashes'].items():
            if digest(local_path(root,name))!=expected:
                raise LoopError('New contract differs from explicit receipt')
        inputs=json.loads(local_path(root,receipt['input_receipts']).read_text())
        for row in inputs['inputs']:
            if digest(local_path(root,row['retained']))!=row['sha256']:
                raise LoopError('Council input bytes changed')
        queue=load_queue(root)
        old_queue=json.loads((before/'docs/implementation/queue.json').read_text())
        old_rows={r['id']:r for r in old_queue['slices']}
        new_rows={r['id']:r for r in queue['slices']}
        if not set(state['slices'])<=set(new_rows):
            raise LoopError('Existing slice removed')
        if set(new_rows)-set(state['slices'])!=set(receipt['added_slices']):
            raise LoopError('New slice IDs differ from authorized receipt')
        for key,row in state['slices'].items():
            if row['status']=='passed' and new_rows[key]!=old_rows[key]:
                raise LoopError('Cannot rewrite an accepted slice contract')
            for name,expected in row['evidence'].items():
                if digest(local_path(root,name))!=expected:
                    raise LoopError('Accepted evidence changed')
        after=deepcopy(state)
        after['contract_hashes']=receipt['new_contract_hashes']
        for key in receipt['added_slices']:
            after['slices'][key]={'status':'pending','corrective_passes_used':0,'evidence':{},'reason':None}
        after['updated_at']=stamp()
        after['history'].append({'at':stamp(),'command':'explicit_council_contract_migration',
                                 'migration_id':receipt['migration_id'],'owner':owner,
                                 'receipt':receipt_name,'receipt_sha256':digest(receipt_path),
                                 'reason':receipt['authority'],'active':None})
        if apply: atomic_json(state_path,after)
        return {'status':'applied' if apply else 'checked_no_mutation','migration_id':receipt['migration_id'],
                'added_slices':receipt['added_slices'],'preserved_existing_slices':list(state['slices']),
                'owner_schedule_pause_history_preserved':True}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--receipt',required=True);parser.add_argument('--owner',required=True)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    try: print(json.dumps(migrate(args.root.resolve(),args.receipt,args.owner,args.apply),indent=2))
    except (LoopError,OSError,ValueError,KeyError,TypeError) as exc: parser.exit(2,str(exc)+'\n')

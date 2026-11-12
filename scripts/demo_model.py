"""Actual-source replay proposal, explicitly builder-authored (no application LLM)."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from credit_monitor.store import Store
from credit_monitor.model_boundary import ProposalService,ReplayBackend
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
s=Store(a.out/'store');s.import_manifest(Path('corpora/local/geo-web-excerpts/manifest.json'));docs=[d for d in s.documents('0000923796') if d['role'] in {'predecessor','amendment'}]
ctx={'schema_version':'model-context.v1','issuer_id':'0000923796','document_ids':[d['document_id'] for d in docs],'calculation_refs':[],
     'family_id':docs[0]['family_id'],'facility_id':'geo-revolver','request':'Inspect amendment evidence and propose unresolved analyst questions','max_steps':6}
events=[{'type':'tool','name':'read_document','args':{'document_id':d['document_id'],'start':0,'length':1000}} for d in docs]
events.append({'type':'proposal','proposal':{'claims':[{'text':'Which amended definitions and financial inputs need analyst review?','kind':'question','evidence':[],'contrary_evidence':[],'calculation_refs':[]}],'unresolved':['Original agreement coverage and qualified interpretation pending']}})
for name,obj in [('context.json',ctx),('replay.json',events)]: (a.out/name).write_text(json.dumps(obj,indent=2)+'\n')
service=ProposalService(s);r=service.run(ctx,ReplayBackend(events));assert r['status']=='completed';assert service.run(ctx,ReplayBackend(events))==r
(a.out/'run.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'status':r['status'],'backend':r['backend'],'steps':len(r['steps']),'proposal_status':r['proposal']['status'],'live_model_performance':r['live_model_performance']},indent=2))

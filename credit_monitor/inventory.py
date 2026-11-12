"""Complete deterministic change inventory, transparent ranking and local review history."""
from contextlib import closing
from difflib import SequenceMatcher
import json
from .evidence import CreditError, canonical, eligible, fingerprint, now, timestamp
from .term_store import local_subject


def source_span(doc,text,start,end):
    return None if start==end else {'document_id':doc['document_id'],'text_sha256':doc['text_sha256'],'start_char':start,'end_char':end,'quote':text[start:end]}


def build_inventory(store,before,after,as_of,mode,impact=None):
    cut=timestamp(as_of)
    if mode not in {'source_available','system_known'}:raise CreditError('invalid_mode','Explicit cutoff mode required')
    docs={d['document_id']:d for d in store.documents(after['issuer_id'])}
    if before and any(before[k]!=after[k] for k in ['issuer_id','family_id','source_kind']):raise CreditError('cross_scope_inventory','Issuer/family/origin mismatch')
    for doc in [d for d in [before,after] if d]:
        ok,reason=eligible(doc,cut,mode)
        if not ok:raise CreditError('inventory_cutoff',reason)
    old=store.text(before) if before else '';new=store.text(after)
    items=[];gaps=[]
    if before is None:gaps.append('predecessor_not_selected')
    if before and before['accession'] not in after['predecessors']:gaps.append('explicit_predecessor_link_not_established')
    for doc in [d for d in [before,after] if d]:
        if doc['ingest_status']!='ready' or doc['coverage']!='complete_document':gaps.append('partial_source:'+doc['document_id'])
        if any(a not in {d['accession'] for d in docs.values()} for a in doc['predecessors']):gaps.append('missing_predecessor:'+doc['document_id'])
    if max(len(old),len(new))>1000000 or max(len(old.splitlines()),len(new.splitlines()))>20000:
        gaps.append('comparison_resource_limit_full_source_review_required')
    else:
        a,b=old.splitlines(keepends=True),new.splitlines(keepends=True)
        def offsets(lines):
            out=[0]
            for line in lines:out.append(out[-1]+len(line))
            return out
        ao,bo=offsets(a),offsets(b)
        for op,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
            if op=='equal':continue
            item={'kind':'source_change','operation':op,'before':source_span(before,old,ao[i],ao[j]) if before else None,
                  'after':source_span(after,new,bo[k],bo[l]),'unresolved':['semantic_importance_unreviewed']}
            item['id']=fingerprint(item);items.append(item)
    for gap in sorted(set(gaps)):
        item={'kind':'coverage_gap','reason':gap,'before':None,'after':None,'unresolved':[gap]};item['id']=fingerprint(item);items.append(item)
    if not items:
        item={'kind':'no_text_change','before':None,'after':None,'unresolved':['source_semantics_still_unreviewed']};item['id']=fingerprint(item);items.append(item)
    return {'schema_version':'change-inventory.v1','issuer_id':after['issuer_id'],'family_id':after['family_id'],'source_kind':after['source_kind'],
            'before_document':before,'after_document':after,'as_of':cut.isoformat(),'mode':mode,'items':items,
            'impact_reference':impact,'candidate_universe':'all normalized changed blocks plus explicit coverage questions; not independently exhaustive materiality labels',
            'human_validation':'pending'}


def ranked(frame,overrides=(),method='dependency',query='credit commitment maturity covenant debt'):
    if method not in {'B0','B1','dependency'}:raise CreditError('invalid_ranking','Unknown ranking method')
    latest={r['item_id']:r for r in overrides};output=[]
    impact=frame.get('impact_reference');changed_spans=[]
    if impact:
        for draft in impact['drafts'].values():
            for node in draft['minimal_evidence'].values():
                for side in ['before','after']:
                    if node[side]:changed_spans.extend(node[side]['evidence'])
    for item in frame['items']:
        text=' '.join((item.get(s) or {}).get('quote','') for s in ['before','after']).lower();reasons=[]
        score=0
        if item['kind']=='coverage_gap':score=100;reasons.append('coverage_gap_requires_review')
        else:
            hits=[w for w in ['commitment','covenant','leverage','maturity','ebitda','interest'] if w in text]
            score=len(hits);reasons.extend('keyword:'+w for w in hits)
        if method=='B1':score+=len(set(query.lower().split())&set(text.split()));reasons.append('lexical_retrieval_extractive_summary_proxy_not_model_summary')
        elif method=='dependency':
            for evidence in changed_spans:
                if any(s and s['document_id']==evidence['document_id'] and max(s['start_char'],evidence['start_char'])<min(s['end_char'],evidence['end_char']) for s in [item.get('before'),item.get('after')]):
                    score+=10;reasons.append('changed_formula_dependency');break
        override=latest.get(item['id'])
        if override:score=override['priority']*1000+score;reasons.append('local_reviewer_override:'+override['disposition'])
        output.append({**item,'rank_score':score,'rank_reasons':reasons or ['unranked_source_change_retained'],
                       'override':override,'summary':text[:240],'score_meaning':'review_order_heuristic_not_risk_probability'})
    return sorted(output,key=lambda x:(-x['rank_score'],x['id']))


def metrics(frame,labels,ordering,budget):
    ids={x['id'] for x in frame['items']};marked={r['item_id']:r for r in labels['labels']}
    if set(marked)!=ids:raise CreditError('incomplete_labels','Label the frozen full candidate universe including low-ranked items')
    if type(budget) is not int or budget<0:raise CreditError('invalid_budget','Nonnegative fixed review budget required')
    important={k for k,v in marked.items() if v['important']};omissions=[f"omission:{i}" for i,x in enumerate(labels['omissions']) if x['important']]
    selected=[x['id'] for x in ordering[:budget]];hits=set(selected)&important;denominator=len(important)+len(omissions)
    misses=sorted(important-set(selected))+omissions
    return {'label_status':'developer_evaluated_only' if labels['label_kind']=='synthetic' else 'external_attestation_not_independently_verified',
            'candidate_count':len(ids),'reviewed_count':len(selected),'review_budget':budget,'important_total_including_omissions':denominator,
            'high_impact_recall':len(hits)/denominator if denominator else None,'hits':len(hits),'misses':misses,
            'unsupported_claim_rate':sum(marked[k]['unsupported'] for k in selected)/len(selected) if selected else None,
            'issuer_id':frame['issuer_id'],'family_id':frame['family_id'],'human_validation':'pending'}


class InventoryService:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db:db.executescript('''
            CREATE TABLE IF NOT EXISTS change_inventories(id TEXT PRIMARY KEY,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS inventory_overrides(id INTEGER PRIMARY KEY,frame_id TEXT NOT NULL,revision INTEGER NOT NULL,data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS inventory_labels(id TEXT PRIMARY KEY,frame_id TEXT NOT NULL,data TEXT NOT NULL);''')

    def create(self,before,after,as_of,mode,impact_id=None):
        with closing(self.store.connect()) as db:rows=db.execute('SELECT data FROM documents').fetchall()
        docs={d['document_id']:d for d in [json.loads(r[0]) for r in rows]}
        if after not in docs or (before is not None and before not in docs):raise CreditError('missing_inventory_source','Source ID not found')
        impact=None
        if impact_id:
            from .dependencies import GraphService
            graphs=GraphService(self.store);old=graphs.impact(impact_id)
            impact=graphs.compare(old['before_graph_id'],old['after_graph_id'])
            g=graphs.get(old['after_graph_id']);scope=g['proposal']
            if scope['issuer_id']!=docs[after]['issuer_id'] or scope['family_id']!=docs[after]['family_id'] or scope['source_kind']!=docs[after]['source_kind']:
                raise CreditError('cross_scope_impact','Impact does not belong to source family')
            source_ids={d['document_id'] for d in g['documents']}
            if not {x for x in [before,after] if x}<=source_ids:raise CreditError('unbound_impact_sources','Sources absent from impact graph')
        frame=build_inventory(self.store,docs.get(before),docs[after],as_of,mode,impact);key=fingerprint(frame)
        with closing(self.store.connect()) as db,db:db.execute('INSERT OR IGNORE INTO change_inventories VALUES(?,?)',(key,canonical(frame)))
        return {'inventory_id':key,**frame}

    def get(self,key):
        with closing(self.store.connect()) as db:row=db.execute('SELECT data FROM change_inventories WHERE id=?',(key,)).fetchone()
        if not row:raise CreditError('unknown_inventory','No inventory')
        frame=json.loads(row[0])
        if fingerprint(frame)!=key:raise CreditError('corrupt_inventory','Frozen universe changed')
        for d in [frame['before_document'],frame['after_document']]:
            if d:self.store.blob(d['sha256']);self.store.blob(d['text_sha256'])
        return {'inventory_id':key,**frame}

    def history(self,key):
        self.get(key)
        with closing(self.store.connect()) as db:return [json.loads(r[0]) for r in db.execute('SELECT data FROM inventory_overrides WHERE frame_id=? ORDER BY revision',(key,))]

    def override(self,key,item_id,priority,disposition,reason,expected_revision):
        frame=self.get(key)
        if item_id not in {i['id'] for i in frame['items']} or type(priority) is not int or not 0<=priority<=5 or disposition not in {'keep','investigate','dismiss'} or not isinstance(reason,str) or not 1<=len(reason.strip())<=1000:raise CreditError('invalid_override','Bound item, priority, disposition and reason required')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');revision=db.execute('SELECT count(*) FROM inventory_overrides WHERE frame_id=?',(key,)).fetchone()[0]
            if type(expected_revision) is not int or revision!=expected_revision:raise CreditError('revision_conflict','Reload review history')
            record={'item_id':item_id,'priority':priority,'disposition':disposition,'reason':reason,'subject':local_subject(),'revision':revision+1,'recorded_at':now()}
            db.execute('INSERT INTO inventory_overrides(frame_id,revision,data) VALUES(?,?,?)',(key,revision+1,canonical(record)))
        return record

    def import_labels(self,key,value):
        frame=self.get(key);required={'schema_version','inventory_id','label_kind','annotator','qualification','blind_to_outputs','independence_receipt','labels','omissions'}
        try:
            if set(value)!=required or value['schema_version']!='importance-labels.v1' or value['inventory_id']!=key:raise ValueError('schema/binding')
            if value['label_kind'] not in {'synthetic','external_attested'} or type(value['blind_to_outputs']) is not bool:raise ValueError('provenance')
            if not all(isinstance(value[k],str) and 1<=len(value[k])<=1000 for k in ['annotator','qualification']):raise ValueError('annotator')
            if value['label_kind']=='external_attested' and (not value['blind_to_outputs'] or not isinstance(value['independence_receipt'],str) or len(value['independence_receipt'])<20 or any(x in value['annotator'].lower() for x in ['gpt','builder','synthetic','model'])):raise ValueError('external evidence missing or machine authored')
            if len(value['labels'])!=len(frame['items']) or len({r['item_id'] for r in value['labels']})!=len(value['labels']):raise ValueError('incomplete or duplicate labels')
            for row in value['labels']:
                if set(row)!={'item_id','important','unsupported'} or type(row['important']) is not bool or type(row['unsupported']) is not bool:raise ValueError('label shape')
            if set(r['item_id'] for r in value['labels'])!={i['id'] for i in frame['items']}:raise ValueError('wrong universe')
            texts={d['document_id']:self.store.text(d) for d in [frame['before_document'],frame['after_document']] if d}
            if len(value['omissions'])>100:raise ValueError('omissions bound')
            for row in value['omissions']:
                if set(row)!={'description','important','evidence'} or type(row['important']) is not bool or not isinstance(row['description'],str) or not 1<=len(row['description'])<=1000:raise ValueError('omission shape')
                e=row['evidence'];text=texts[e['document_id']]
                if type(e['start_char']) is not int or type(e['end_char']) is not int or not 0<=e['start_char']<e['end_char']<=len(text) or text[e['start_char']:e['end_char']]!=e['quote']:raise ValueError('omission source')
        except (KeyError,TypeError,ValueError) as exc:raise CreditError('invalid_importance_labels',str(exc))
        label_id=fingerprint(value)
        with closing(self.store.connect()) as db,db:db.execute('INSERT OR IGNORE INTO inventory_labels VALUES(?,?,?)',(label_id,key,canonical(value)))
        return {'label_id':label_id,'label_status':'developer_evaluated_only' if value['label_kind']=='synthetic' else 'external_attestation_not_independently_verified'}

    def rank(self,key,method='dependency',label_id=None,budget=10):
        frame=self.get(key);overrides=self.history(key);order=ranked(frame,overrides,method)
        result={'inventory_id':key,'method':method,'revision':len(overrides),'items':order,'metrics':{'status':'not_evaluated','reason':'independent labels unavailable'},'human_validation':'pending'}
        if label_id:
            with closing(self.store.connect()) as db:row=db.execute('SELECT frame_id,data FROM inventory_labels WHERE id=?',(label_id,)).fetchone()
            if not row or row[0]!=key:raise CreditError('wrong_label_inventory','Label set not bound to inventory')
            labels=json.loads(row[1])
            if fingerprint(labels)!=label_id:raise CreditError('corrupt_labels','Labels changed')
            result['metrics']=metrics(frame,labels,order,budget)
        return result

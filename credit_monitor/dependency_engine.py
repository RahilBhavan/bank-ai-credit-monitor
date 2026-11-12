"""Pure dependency projection and impact comparison over source-bound S2 term snapshots."""
from datetime import date
from .evidence import CreditError, availability, fingerprint, timestamp
from .terms import OPS, evaluate

ENGINE='formula-dependency.v1'


def closure(nodes,root):
    seen=set()
    def walk(key):
        if key in seen:return
        seen.add(key)
        if key in nodes:
            for ref in nodes[key]['dependencies']:walk(ref)
    walk(root)
    return sorted(seen)


def graph_issues(proposal):
    terms={t['term_id']:t for t in proposal['terms']};issues=[];active=set();done=set()
    def walk(key):
        if key in active:issues.append('cyclic_definition:'+key);return
        if key in done:return
        if key not in terms:issues.append('missing_definition:'+key);return
        active.add(key);t=terms[key]
        issues.extend('unresolved:'+key+':'+x for x in t['unresolved'])
        if not t['evidence']:issues.append('missing_evidence:'+key)
        def scan(node):
            if node is None:issues.append('missing_formula:'+key);return
            if 'op' in node:
                if node['op'] not in OPS:issues.append('unsupported_operator:'+node['op'])
                for arg in node['args']:scan(arg)
        if t['kind']=='definition':scan(t['formula'])
        for ref in t['definition_refs']:walk(ref)
        active.remove(key);done.add(key)
    for key in terms:walk(key)
    return sorted(set(issues))


def nodes_for(proposal,documents):
    docs={d['document_id']:d for d in documents};nodes={}
    scope={k:proposal[k] for k in ['issuer_id','family_id','facility_id','borrower_names','consolidation_scope']}
    for term in proposal['terms']:
        source_ids=sorted({e['document_id'] for e in term['evidence']})
        sources=[{k:docs[x][k] for k in ['document_id','sha256','text_sha256','filed_date','captured_at']} for x in source_ids if x in docs]
        content={'term':term,'scope':scope,'effective_interval':[proposal['effective_from'],proposal['effective_to']],
                 'measurement_period':proposal['measurement_period'],'source_versions':sources}
        nodes[term['term_id']]={'version_hash':fingerprint(content),'content':content,
                              'dependencies':sorted(term['definition_refs']),
                              'available_from':max((availability(d).isoformat() for d in sources),default=None),'available_to':None,
                              'review_status':'bound_to_snapshot_review','evidence':term['evidence']}
    return nodes


def temporal_state(snapshot,day,cutoff,mode):
    if any(availability(d)>cutoff for d in snapshot['documents']):return 'source_unavailable'
    if mode=='system_known':
        stamps=[snapshot['recorded_at'],snapshot['term_created_at']]+[d['captured_at'] for d in snapshot['documents']]
        if snapshot['decision']:stamps.append(snapshot['decision']['recorded_at'])
        if any(timestamp(s)>cutoff for s in stamps):return 'not_system_known'
    p=snapshot['proposal']
    if p['effective_from'] is None:return 'unknown_effectiveness'
    if day<p['effective_from']:return 'visible_not_yet_effective'
    if p['effective_to'] is not None and day>p['effective_to']:return 'expired'
    return 'applicable'


def project(snapshot,day,as_of,mode,current_issues=()):
    try:day=date.fromisoformat(day).isoformat()
    except (TypeError,ValueError):raise CreditError('invalid_testing_date','Expected ISO testing date')
    cutoff=timestamp(as_of)
    if mode not in {'source_available','system_known'}:raise CreditError('invalid_mode','Use an explicit cutoff mode')
    state=temporal_state(snapshot,day,cutoff,mode);issues=sorted(set(snapshot['issues'])|set(current_issues))
    if state!='applicable':issues.append(state)
    drafts={};nodes=snapshot['nodes'];proposal=snapshot['proposal']
    for root in sorted(t['term_id'] for t in proposal['terms'] if t['kind']=='definition' and t['unit']=='ratio'):
        dependencies=closure(nodes,root)
        binding={key:nodes[key]['version_hash'] if key in nodes else None for key in dependencies}
        data_hash=fingerprint({'scope':snapshot['family_key'],'root':root,'testing_date':day,'nodes':binding})
        result={'status':'uncomputed','value':None,'missing':issues} if issues else evaluate({**proposal,'root_term':root},day)
        # This is a draft projection; threshold/headroom from an unrelated root must not escape.
        drafts[root]={'root':root,'status':'computed_draft' if result['status']=='computed' else 'uncomputed',
                      'value':result.get('value'),'issues':result.get('missing',[]),
                      'data_hash':data_hash,'dependency_versions':binding,'trace':result.get('formula_trace',[]),
                      'draft_claim_id':'draft-claim:'+root,'review_obligation_id':'review-formula:'+root,
                      'notice':'Draft arithmetic projection; no transfer of approval or legal conclusion'}
    return {'status':'computed_draft' if drafts and all(d['status']=='computed_draft' for d in drafts.values()) else 'uncomputed',
            'temporal_state':state,'drafts':drafts,'issues':issues,'mode':mode,'as_of':cutoff.isoformat(),
            'testing_date':day,'basis':'retrospective_source_available_reconstruction' if mode=='source_available' else 'actual_system_knowledge'}


def minimal_slice(nodes,root,changed):
    memo={};active=set()
    def walk(key):
        if key in active:return set()
        if key in memo:return memo[key]
        active.add(key);result={key} if key in changed else set()
        for ref in nodes.get(key,{}).get('dependencies',[]):
            child=walk(ref)
            if child:result|={key}|child
        active.remove(key);memo[key]=result
        return result
    return sorted(walk(root))


def compare(before,after):
    if before['family_key']!=after['family_key'] or before['source_kind']!=after['source_kind']:
        raise CreditError('cross_scope_graph_comparison','Graphs must share issuer, borrower/facility and origin')
    if any(before['proposal'][k]!=after['proposal'][k] for k in ['borrower_names','consolidation_scope']):
        raise CreditError('cross_scope_graph_comparison','Borrower and consolidation scope must match')
    if any(before['initial_projection'][k]!=after['initial_projection'][k] for k in ['testing_date','as_of','mode']):
        raise CreditError('incomparable_replay_context','Freeze testing date, cutoff and mode before comparing impacts')
    left,right=before['nodes'],after['nodes'];changed={k for k in set(left)|set(right) if left.get(k,{}).get('version_hash')!=right.get(k,{}).get('version_hash')}
    causes={}
    for key in sorted(changed):
        a=left.get(key,{}).get('content');b=right.get(key,{}).get('content');why=[]
        if not a or not b:why=['definition']
        else:
            x,y=a['term'],b['term']
            if any(x[k]!=y[k] for k in ['formula','definition_refs','kind','unit','unresolved','cap','eligibility_period','name']):why.append('definition')
            if x['value']!=y['value']:why.append('input_value')
            if x['period']!=y['period'] or a['effective_interval']!=b['effective_interval'] or a['measurement_period']!=b['measurement_period']:why.append('applicability_interval')
            if x['evidence']!=y['evidence'] or a['source_versions']!=b['source_versions']:why.append('source_revision')
            if a['scope']!=b['scope']:why.append('scope_changed')
        causes[key]=why or ['definition_metadata']
    global_causes=[]
    if before['decision']!=after['decision']:global_causes.append('reviewer_approval')
    if before['source_inventory_hash']!=after['source_inventory_hash']:global_causes.append('source_revision')
    roots=sorted(set(before['initial_projection']['drafts'])|set(after['initial_projection']['drafts']));drafts={};affected=[]
    for root in roots:
        a=before['initial_projection']['drafts'].get(root);b=after['initial_projection']['drafts'].get(root)
        dependencies=set(closure(left,root))|set(closure(right,root));hit=bool(dependencies&changed)
        if hit:affected.append(root)
        slice_keys=set(minimal_slice(left,root,changed))|set(minimal_slice(right,root,changed))
        numeric_changed=(a or {}).get('value')!=(b or {}).get('value')
        drafts[root]={'before':a,'after':b,'data_hash_retained':bool(a and b and a['data_hash']==b['data_hash']),
                      'invalidated':hit,'numeric_value_changed':numeric_changed,
                      'minimal_dependency_slice':sorted(slice_keys),
                      'minimal_evidence':{k:{'before':left.get(k),'after':right.get(k)} for k in sorted(slice_keys)},
                      'unchanged_value_reason':None if numeric_changed else ('dependency_changed_same_numeric_value' if hit else 'irrelevant_to_this_dependency_closure'),
                      'draft_claim_invalidated':hit,'review_obligation':'review_dependency_change' if hit else ('refresh_whole_review_authority' if global_causes else 'unchanged')}
    return {'schema_version':'amendment-impact.v1','family_key':before['family_key'],'issuer_id':before['issuer_id'],
            'source_kind':before['source_kind'],'changed_nodes':sorted(changed),'causes':causes,'global_causes':global_causes,
            'affected_roots':affected,'unaffected_roots':[r for r in roots if r not in affected],'drafts':drafts,
            'old_whole_review_authority_invalidated':before['term_version_id']!=after['term_version_id'] or before['decision']!=after['decision'] or before['source_inventory_hash']!=after['source_inventory_hash'],
            'notice':'Comparison of immutable captured draft states; current authority checked separately. Synthetic transformations are not real amendments.',
            'human_validation':'pending'}

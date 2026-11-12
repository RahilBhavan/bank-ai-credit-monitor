"""Local evaluation/study protocols. Attestations are not independently authenticated."""
from fractions import Fraction
from math import isfinite
from statistics import mean
import argparse,json,random
from pathlib import Path
from .evidence import CreditError,canonical,fingerprint,read_json

def require(condition,code,message):
    if not condition:raise CreditError(code,message)
def ratio(n,d):return n/d if d else None

def validate_split(manifest):
    require(set(manifest)=={'schema_version','cases'} and manifest['schema_version']=='evaluation-cases.v1','invalid_eval_manifest','Closed version required')
    cases=manifest['cases'];require(isinstance(cases,list) and len(cases)<=100000,'invalid_eval_manifest','Bounded cases required')
    ids=set();parent={}
    def root(x):
        parent.setdefault(x,x)
        if parent[x]!=x:parent[x]=root(parent[x])
        return parent[x]
    for c in cases:
        require(set(c)=={'id','issuer','family','split','exposed'} and all(isinstance(c[k],str) and c[k] for k in ['id','issuer','family','split']) and type(c['exposed']) is bool,'invalid_eval_case','Closed case identity required')
        require(c['id'] not in ids and c['split'] in {'development','validation','sealed','forward_time'},'invalid_eval_case','Unique case and known split required');ids.add(c['id'])
        if c['split'] in {'validation','sealed'}:require(not c['exposed'],'exposure_leak','Exposed case cannot be uninspected validation/sealed')
        a,b=root('issuer:'+c['issuer']),root('family:'+c['family']);parent[a]=b
    groups={}
    for c in cases:groups.setdefault(root('issuer:'+c['issuer']),[]).append(c)
    for group in groups.values():
        splits={c['split'] for c in group}-{'forward_time'}
        require(len(splits)<=1,'component_leak','Connected issuer/family component crosses splits')
        if any(c['split']=='forward_time' for c in group):require(splits=={'development'},'invalid_temporal_split','Forward time only reports development issuer generalization')
    return {'status':'split_checked','components':len(groups),'cases':len(cases),'manifest_hash':fingerprint(manifest),'foundation_model_contamination':'unknown','human_validation':'pending'}

def score(target,prediction):
    require(set(target)==set(prediction)=={'fields','spans','semantic','numeric'},'invalid_metric_packet','Separate metric panels required')
    fields=target['fields'];pred=prediction['fields'];correct=sum(k in fields and v==fields[k] for k,v in pred.items())
    spans=set(target['spans']);retrieved=set(prediction['spans']);semantic=target['semantic'];emitted=prediction['semantic']
    numeric=target['numeric'];attempts=correct_attempts=eligible=unanswerable=abstentions=false_abstentions=0
    require(set(prediction['numeric'])<=set(numeric),'unknown_metric_case','Unknown numeric predictions')
    for key,gold in numeric.items():
        candidate=prediction['numeric'].get(key,{'status':'missing'});attempt=candidate['status']=='computed';attempts+=attempt
        if gold['eligible']:
            eligible+=1;false_abstentions+=candidate['status']=='uncomputed'
            if attempt:
                try:ok=Fraction(candidate['value'])==Fraction(gold['value']) and all(candidate[k]==gold[k] for k in ['issuer','period','unit','definition','as_of','sign','tier'])
                except (KeyError,ValueError,ZeroDivisionError):ok=False
                correct_attempts+=ok
        else:unanswerable+=1;abstentions+=candidate['status']=='uncomputed'
    return {'fields':{'correct':correct,'predicted':len(pred),'gold':len(fields),'precision':ratio(correct,len(pred)),'recall':ratio(correct,len(fields))},
      'spans':{'retrieved_gold':len(spans&retrieved),'gold':len(spans),'recall':ratio(len(spans&retrieved),len(spans))},
      'semantic':{'emitted':len(emitted),'supported':sum(semantic.get(k)=='supported' for k in emitted),'contradicted':sum(semantic.get(k)=='contradicted' for k in emitted),'unverifiable':sum(semantic.get(k) not in {'supported','contradicted'} for k in emitted),'support_rate':ratio(sum(semantic.get(k)=='supported' for k in emitted),len(emitted)),'provenance':'provided labels, not automatic entailment'},
      'numeric':{'total_requests':len(numeric),'attempted':attempts,'correct_attempts':correct_attempts,'accuracy_attempted':ratio(correct_attempts,attempts),'eligible':eligible,'ineligible':unanswerable,'correct_abstentions':abstentions,'correct_abstention_rate':ratio(abstentions,unanswerable),'false_abstentions':false_abstentions,'missing_predictions':len(set(numeric)-set(prediction['numeric']))},'human_validation':'pending'}

def adjudicate(ratings,decisions,builder_ids):
    require(len(ratings)==2 and len({r.get('reviewer') for r in ratings})==2,'reviewers_required','Two distinct independent attestations required')
    for r in ratings:
        require(set(r)=={'reviewer','origin','qualifications','blinded_receipt','labels'} and r['origin']=='external_attested' and r['reviewer'] not in builder_ids and r['reviewer'].lower() not in {'model','agent','builder'} and r['qualifications'] and r['blinded_receipt'],'invalid_independence','Builder/model ratings cannot be independent review')
    a,b=[r['labels'] for r in ratings];require(set(a)==set(b),'incomplete_review','Same full review universe required');unresolved=[];labels={}
    for key in a:
        if a[key]==b[key]:labels[key]=a[key]
        elif key in decisions:
            d=decisions[key];require(set(d)=={'value','reason','adjudicator','receipt'} and d['reason'] and d['receipt'] and d['adjudicator'] not in builder_ids,'invalid_adjudication','Reason, independent attestation and receipt required');labels[key]=d['value']
        else:unresolved.append(key)
    require(set(decisions)<=set(a),'unknown_adjudication','Unknown label decision')
    return {'labels':labels,'unresolved':unresolved,'original_ratings':ratings,'adjudication':decisions,'agreement':ratio(sum(a[k]==b[k] for k in a),len(a)),'identity_verification':'external attestation, not authenticated by this tool','human_validation':'pending'}

def study_packet(cases,participants):
    require(len(cases)>=2 and len(set(cases))==len(cases) and len(set(participants))==len(participants),'invalid_study_design','Two distinct cases and unique pseudonyms required')
    return {'schema_version':'paired-study.v1','conditions':{'A':'manual source/spreadsheet','B':'local credit workbench'},'assignments':[{'participant':p,'sequence':'AB' if i%2==0 else 'BA','case_pair':cases[i%len(cases):]+cases[:i%len(cases)]} for i,p in enumerate(participants)],'observations':[], 'notice':'Blank consented human study packet; no observed savings or domain approval','human_validation':'pending'}

def analyze_study(packet,observations):
    require(packet.get('schema_version')=='paired-study.v1','invalid_study','Version required')
    if not observations:return {'status':'not_evaluated','participants':0,'reason':'No consented human observations','human_validation':'pending'}
    assignments={r['participant']:r for r in packet['assignments']};pairs={}
    for row in observations:
        require(set(row)=={'participant','condition','case','seconds','errors','origin','consent_receipt','completion_receipt'} and row['origin']=='human_observed' and row['consent_receipt'] and row['completion_receipt'],'invalid_observation','Actual human/consent/completion provenance required')
        require(row['participant'] in assignments and row['condition'] in {'A','B'} and type(row['seconds']) in {int,float} and isfinite(row['seconds']) and 0<row['seconds']<86400 and type(row['errors']) is int and row['errors']>=0,'invalid_observation','Assigned paired timings/errors required')
        a=assignments[row['participant']];index=a['sequence'].index(row['condition']);require(row['case']==a['case_pair'][index],'wrong_case_assignment','Counterbalanced case assignment differs')
        p=pairs.setdefault(row['participant'],{});require(row['condition'] not in p,'duplicate_observation','No repeated condition per person');p[row['condition']]=row
    complete={p:r for p,r in pairs.items() if set(r)=={'A','B'}}
    if len(complete)<2 or {assignments[p]['sequence'] for p in complete}!={'AB','BA'}:return {'status':'not_evaluated','reason':'Complete pairs in both sequence groups required','incomplete_participants':sorted(set(pairs)-set(complete)),'human_validation':'pending'}
    deltas=[r['A']['seconds']-r['B']['seconds'] for r in complete.values()];rng=random.Random(0);samples=sorted(mean(rng.choices(deltas,k=len(deltas))) for _ in range(2000))
    return {'status':'descriptive_only','complete_participants':len(complete),'paired_seconds_saved_mean':mean(deltas),'bootstrap_percentile_95':[samples[49],samples[1949]],'paired_errors_delta_mean':mean(r['B']['errors']-r['A']['errors'] for r in complete.values()),'incomplete_participants':sorted(set(pairs)-set(complete)),'causal_or_power_claim':'none; case equivalence, practice effects, consent and sample adequacy need independent review','human_validation':'pending'}

def compare_methods(manifest,targets,predictions):
    validate_split(manifest);ids={c['id'] for c in manifest['cases']};require(set(targets)==ids,'incomplete_targets','Full case universe required')
    results={}
    for method,cases in predictions.items():
        require(set(cases)==ids,'method_case_mismatch','Every method must retain all supported/unsupported cases')
        results[method]={k:score(targets[k],cases[k]) for k in sorted(ids)}
    return {'case_universe_hash':fingerprint(manifest),'methods':results,'model_comparison':'only supplied predictions; no provider calls','human_validation':'pending'}

def aggregate_ranking(rows):
    # Per-occasion omissions remain observable; no zero-denominator success.
    required={'issuer_id','family_id','important_total','important_retrieved','unsupported_selected','selected','misses'}
    require(all(set(r)==required and all(type(r[k]) is int and r[k]>=0 for k in ['important_total','important_retrieved','unsupported_selected','selected']) and r['important_retrieved']<=r['important_total'] and r['unsupported_selected']<=r['selected'] for r in rows),'invalid_ranking_metrics','Explicit counts and every miss required')
    def macro(key):
        groups={}
        for r in rows:
            a=groups.setdefault(r[key],[0,0]);a[0]+=r['important_retrieved'];a[1]+=r['important_total']
        rates=[ratio(*v) for v in groups.values() if v[1]]
        return mean(rates) if rates else None
    return {'micro_recall':ratio(sum(r['important_retrieved'] for r in rows),sum(r['important_total'] for r in rows)),'issuer_macro_recall':macro('issuer_id'),'family_macro_recall':macro('family_id'),'unsupported_selected_rate':ratio(sum(r['unsupported_selected'] for r in rows),sum(r['selected'] for r in rows)),'occasions':rows,'human_validation':'pending'}

def main():
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['split','score','adjudicate','study-packet','study-analyze','compare']);p.add_argument('packet',type=Path);a=p.parse_args();v=read_json(a.packet)
    try:
        r={'split':lambda:validate_split(v),'score':lambda:score(v['target'],v['prediction']),'adjudicate':lambda:adjudicate(v['ratings'],v['decisions'],v['builder_ids']),'study-packet':lambda:study_packet(v['cases'],v['participants']),'study-analyze':lambda:analyze_study(v['design'],v['observations']),'compare':lambda:compare_methods(v['manifest'],v['targets'],v['predictions'])}[a.operation]();print(canonical(r))
    except CreditError as e:print(canonical({'error':e.code,'message':str(e)}));raise SystemExit(2)
if __name__=='__main__':main()

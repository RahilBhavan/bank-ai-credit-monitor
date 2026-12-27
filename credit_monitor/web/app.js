'use strict';
const token='__TOKEN__';
const $=id=>document.getElementById(id);let catalog={};
const groups={sources:[['import','Load evidence',['manifest']],['reconcile','Check source integrity',[]]],terms:[['extract-terms','Inspect extraction candidates',['document']],['propose-terms','Save proposed terms',['proposal','expected-revision','key']],['terms','Inspect term version',['version']],['decide-terms','Record local term decision',['version','proposal-hash','expected-revision','decision','scope','reason','key','attest-reviewed']],['term-history','View term history',['version']],['calculate-contract','Calculate reviewed contract draft',['version','testing-date','as-of','mode']]],financials:[['published-reconstruct','Reconstruct published ratio',['fixture','as-of','mode']],['import-metrics','Load pinned accounting snapshot',['root']],['fact-history','Inspect facts and revisions',[]],['calculate-fcf','Calculate accounting free cash flow',['issuer','start','end','as-of','mode','source-kind']]],changes:[['inventory-create','Freeze change inventory',['before','after','as-of','mode','impact']],['inventory-rank','Show complete change queue',['id','method','budget']],['inventory-override','Record priority override',['id','item','priority','disposition','reason','expected-revision']],['dependency-capture','Capture formula dependencies',['version','testing-date','as-of','mode']],['dependency-compare','Compare dependency impact',['before','after']]],memo:[['model-run','Run local proposal replay',['context','replay']],['memo-from-run','Create claim review memo',['run','as-of','mode','title']],['memo','Inspect memo and validity',['id']],['memo-change','Review or edit an atomic claim',['id','expected-revision','action','payload']],['memo-history','View review history',['id']]],replay:[['memo-export','Export complete memo replay',['id','out']],['memo-verify','Verify offline bundle',['bundle']]]};
const choices={mode:['source_available','system_known'],decision:['approve','reject'],scope:['synthetic_test','human_review'],method:['dependency','B0','B1'],disposition:['keep','investigate','dismiss'],action:['review_claim','dispose_unknown','edit_claim','refresh_sources'],'source-kind':['real_source','synthetic']};
const defaults={'as-of':'2027-01-01T00:00:00Z','testing-date':'2025-06-30','expected-revision':'0',budget:'10',priority:'3',root:'corpora/local/metrics-pinned',fixture:'fixtures/source-backed/telus-2024q1/manifest.json',manifest:'corpora/local/geo-web-excerpts/manifest.json'};

// Forms live in memory for this page only. No draft evidence goes into browser storage.
const panels=new Map();let activeTab='',sourceRequest=0,catalogRequest=0,operationSequence=0;
let visibleOperation=0;const busy=new Set();
const labels={'as-of':'Evidence cutoff (UTC)','testing-date':'Testing date','expected-revision':'Expected record revision','proposal-hash':'Proposal fingerprint','attest-reviewed':'I reviewed the complete evidence for this exact proposal','source-kind':'Evidence origin',id:'Record ID',key:'Retry key',out:'Local export folder',root:'Local accounting snapshot folder',before:'Previous record ID',after:'Current record ID',document:'Source document',version:'Term version',run:'Proposal run',fixture:'Published-ratio manifest'};
const hints={'as-of':'Demo cutoff is prefilled. Choose the UTC instant for your review; later evidence must remain excluded.','testing-date':'Calendar date, YYYY-MM-DD. This is distinct from the evidence cutoff.','expected-revision':'Revision of the record you inspected. A conflict requires inspecting it again.',mode:'Source available uses publication time; system known uses local ingestion time.',scope:'Synthetic test is for authored fixtures. Human review requires competence and complete operative evidence.',key:'Reuse this key only when retrying the same unchanged request.',method:'Dependency uses affected definitions; B0 and B1 are evaluation baselines.',decision:'Choose deliberately. A local decision does not authenticate professional competence.',manifest:'Path to an existing local source manifest. The prefilled path is a development example.',proposal:'Term proposal JSON or a local JSON file. Source definitions and unresolved inputs remain subject to review.',context:'Scoped model-context.v1 JSON or a local JSON file. Only local replay is enabled.',replay:'Builder-authored event-list JSON or a local JSON file; this does not call a live model.',payload:'JSON for the selected claim action or a local JSON file. Include the exact claim or open-item ID.'};
const optionLabels={source_available:'Available in published sources',system_known:'Known to this local system',synthetic_test:'Synthetic test fixture',human_review:'Qualified human review',real_source:'Actual source evidence',synthetic:'Synthetic fixture',review_claim:'Review a claim',dispose_unknown:'Resolve an open investigation',edit_claim:'Edit a claim',refresh_sources:'Refresh source bindings',B0:'B0 · evaluation baseline',B1:'B1 · evaluation baseline'};
function node(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
async function api(path,body){
 const r=await fetch(path,{headers:{'Content-Type':'application/json','X-Credit-Token':token},...(body?{method:'POST',body:JSON.stringify(body)}:{})});
 let data;try{data=await r.json();}catch{throw new Error('The local service returned an unreadable response. Keep your draft and inspect local service availability before retrying.');}
 if(!r.ok){const error=new Error(JSON.stringify(data,null,2));error.code=data.result?.code||data.code||data.error;throw error;}return data;
}
function clearEvidence(){sourceRequest++;$('source-text').textContent='No source selected.';$('coverage').textContent='Choose a source to inspect provenance and exact text.';}
async function selectEvidence(){
 const id=$('sources').value,request=++sourceRequest;
 if(!id){clearEvidence();return;}
 $('coverage').textContent='Loading selected source…';$('source-text').textContent='';
 try{const data=await api('/api/document?id='+encodeURIComponent(id));if(request!==sourceRequest||$('sources').value!==id)return;
 $('source-text').textContent=data.text;$('coverage').textContent=JSON.stringify(data.document,null,2);
 const input=$('extract-terms-document');if(input)input.value=data.document.document_id;
 }catch(error){if(request!==sourceRequest)return;$('coverage').textContent='Cannot load this source. Try refreshing evidence.';$('source-text').textContent=error.message;}
}
function suggestions(){
 for(const [kind,values] of Object.entries({documents:(catalog.documents||[]).map(d=>({id:d.document_id,label:`${d.issuer_id} · ${d.role} · ${d.coverage}`})),versions:catalog.versions,memos:catalog.memos,runs:catalog.runs,inventories:catalog.inventories})){
 const list=$('choices-'+kind);if(!list)continue;list.replaceChildren();for(const v of values||[]){const o=node('option');o.value=typeof v==='string'?v:v.id;o.label=typeof v==='string'?kind+' · '+v.slice(0,12):v.label;list.append(o);}}
}
async function reload(){
 const request=++catalogRequest;const data=await api('/api/catalog');if(request!==catalogRequest)return;
 catalog=data;const select=$('sources'),selected=select.value;select.replaceChildren(node('option','Choose a source'));select.firstChild.value='';
 for(const d of catalog.documents){const o=node('option',`${d.issuer_id} · ${d.role} · ${d.filed_date} · ${d.coverage}`);o.value=d.document_id;select.append(o);}
 if(catalog.documents.some(d=>d.document_id===selected))select.value=selected;else{select.value='';clearEvidence();}
 $('records').textContent=JSON.stringify({versions:catalog.versions,memos:catalog.memos,runs:catalog.runs,inventories:catalog.inventories},null,2);suggestions();
 const message=catalog.documents.length?`${catalog.documents.length} sources loaded. Select evidence or continue a workflow.`:'No evidence loaded. Load a local source manifest to begin.';
 $('catalog-status').textContent=message;if(!operationSequence)$('status').textContent=message;
}
function outcome(value){
 // Show server words only: no inference from an absent status or a null value.
 const bits=[];for(const key of ['status','current_validity','reason','missing','unresolved','notice'])if(value&&value[key]!==undefined)bits.push(`${key.replaceAll('_',' ')}: ${typeof value[key]==='string'?value[key]:JSON.stringify(value[key])}`);
 return bits.length?bits.join(' · '):'Response received. Inspect the full record and source evidence before review.';
}
function recordList(command,field){
 if(field==='document')return'documents';if(field==='version')return'versions';if(field==='run')return'runs';
 if(field==='id')return command.startsWith('memo')?'memos':command.startsWith('inventory')?'inventories':null;return null;
}
// Keep the evidence and the draft together. Changing any input retires the preview.
function showBridge(panel, result) {
 panel.replaceChildren();
 if(result.status!=='reproduced'){
  const reasons={filed_after_cutoff:'The filing was unavailable at this cutoff.',not_system_known:'This store had not yet received the evidence.'};
  panel.append(node('p',reasons[result.reasons?.[0]]||'The inputs could not be reconciled. Inspect the evidence.'));
  return;
 }
 panel.append(node('h3','TELUS International (Cda) Inc.'),
  node('p','Exhibit 99.2, page 18 · Developer transcription · USD millions'),
  node('p',result.as_of+' · '+optionLabels[result.mode]));
 for(const p of result.periods){
  const inputs=Object.fromEntries(p.field_spans.map(span=>span.quote.split(' ')));
  panel.append(node('h3',p.period+' · '+p.display+'× reported leverage'),
   node('p',`Net debt ${p.net_debt_millions} includes facility ${inputs.credit}, contingent use ${inputs.contingent} and put liability ${inputs.put_liability}, less cash ${inputs.cash_offset} (cap 150).`),
   node('p',`Trailing EBITDA ${inputs.base_ebitda} with agreement adjustment ${inputs.agreement_adjustment} gives a denominator of ${p.adjusted_denominator_millions}.`));
 }
 const source=node('a','Read Exhibit 99.2 on SEC.gov');
 source.href=result.periods[0].source_url;source.target='_blank';source.rel='noopener noreferrer';
 panel.append(source,
  node('p','Compliance and headroom remain uncomputed. The agreement needs qualified review.'));
 const button=node('button','Open review memo'), response=node('div');
 button.type='button';button.className='primary';response.setAttribute('role','status');
 panel.append(button,response);
 button.onclick=async()=>{
  button.disabled=true;response.textContent='Checking the saved evidence…';
  try{
   const {result:m}=await api('/api/command',{command:'memo-published',args:{id:result.calculation_id,'as-of':result.as_of,mode:result.mode}});
   if(!panel.contains(button))return;
   response.replaceChildren(node('h3',m.body.title),node('p',m.status+' · Revision '+m.revision));
   for(const c of m.body.claims)response.append(node('p',c.review_state+' · '+c.text));
   response.append(node('h3','Review questions'));
   for(const item of m.body.open_items)response.append(node('p',(item.disposition||'Unresolved')+' · '+item.question));
   const inspect=node('button','Inspect memo and review history');inspect.type='button';
   inspect.onclick=()=>{
    show('memo');
    const field=$('memo-id');field.value=m.memo_id;field.focus();field.form.requestSubmit();
    if(!$('memo-history-id').value)$('memo-history-id').value=m.memo_id;
   };
   response.append(inspect);
   await reload().catch(()=>response.append(node('p','Refresh evidence to update the records list.')));
  }catch{response.textContent='Memo unavailable. Check the stored source and reconstruct the ratio again.';}
  finally{button.disabled=false;}
 };
}

function makeForm(command,title,fields){
 const form=node('form');form.dataset.command=command;form.append(node('h2',title));
 if(command==='decide-terms')form.append(node('p','Local operator attestation only. Do not approve real interpretations without relevant competence and complete evidence.'));
 for(const field of fields){
 const id=command+'-'+field,label=node('label',labels[field]||field.replaceAll('-',' '));label.htmlFor=id;let input;
 if(choices[field]){input=node('select');if(['decision','scope','disposition'].includes(field)){const blank=node('option','Choose…');blank.value='';input.append(blank);}for(const v of choices[field]){const o=node('option',optionLabels[v]||v);o.value=v;input.append(o);}}
 else if(['proposal','context','replay','payload'].includes(field)){input=node('textarea');input.placeholder='JSON object or project-relative JSON file path';}
 else{input=node('input');input.type=field==='attest-reviewed'?'checkbox':'text';input.value=defaults[field]||'';}
 if(command==='published-reconstruct'&&field==='as-of')input.value='2024-06-01T00:00:00Z';
 input.id=id;input.name=field;
 if(!['impact','title','attest-reviewed'].includes(field)&&!(field==='before'&&command==='inventory-create'))input.required=true;
 if(input.type!=='checkbox'){label.append(document.createTextNode(input.required?' · required':' · optional'));input.autocapitalize='off';input.setAttribute('autocorrect','off');input.spellcheck=false;}
 if(['expected-revision','budget','priority'].includes(field))input.inputMode='numeric';
 const list=recordList(command,field);if(list)input.setAttribute('list','choices-'+list);
 if(input.type==='checkbox'){label.className='check-row';label.prepend(input);form.append(label);}else form.append(label,input);
 if(hints[field]){const hint=node('p',hints[field]);hint.id=id+'-hint';hint.className='field-help';input.setAttribute('aria-describedby',hint.id);form.append(hint);}
 }
 if(command==='decide-terms')form.addEventListener('input',e=>{if(e.target.name!=='attest-reviewed')form.elements.namedItem('attest-reviewed').checked=false;});
 const submit=node('button',title);submit.type='submit';if(command==='import')submit.className='primary';form.append(submit);
 const status=node('p');status.className='form-status';status.setAttribute('role','status');status.setAttribute('aria-live','polite');form.append(status);
 const resultLink=node('a','View full operation result');resultLink.href='#operation-result';resultLink.hidden=true;form.append(resultLink);
 resultLink.addEventListener('click',()=>{const pre=$('result');if(form.lastResult!==undefined){pre.textContent=form.lastResult;$('result-summary').textContent=form.lastSummary;visibleOperation=form.lastOperation;}const details=$('raw-result');details.open=true;requestAnimationFrame(()=>pre.focus());});
 const bridge=node('div');let generation=0;
 if(command==='published-reconstruct'){
  bridge.id='ratio-bridge';
  form.addEventListener('input',()=>{
   generation++;bridge.replaceChildren();resultLink.hidden=true;
   status.textContent='Reconstruct to apply changed inputs.';
   if(visibleOperation===form.lastOperation||busy.has(command)){
    $('result').textContent='';$('result-summary').textContent=status.textContent;
    $('status').textContent=status.textContent;
   }
  });
 }
 form.addEventListener('submit',async e=>{
 e.preventDefault();if(busy.has(command))return;busy.add(command);submit.disabled=true;form.setAttribute('aria-busy','true');
 const submitted=generation;bridge.replaceChildren();
 const sequence=++operationSequence;visibleOperation=sequence;status.textContent='Working locally…';$('status').textContent='Working locally…';resultLink.hidden=true;
 try{
 const args={};for(const field of fields){const n=form.elements.namedItem(field);if(n.type==='checkbox')args[field]=n.checked;else if(n.value)args[field]=['proposal','context','replay','payload'].includes(field)&&/^[\[{]/.test(n.value.trim())?JSON.parse(n.value):n.value;}
 const data=await api('/api/command',{command,args});const summary=outcome(data.result);
 if(submitted!==generation)return;
 if(bridge.id)showBridge(bridge,data.result);
 form.lastResult=JSON.stringify(data.result,null,2);form.lastSummary=summary;form.lastOperation=sequence;status.textContent='Operation completed. '+summary;
 if(visibleOperation===sequence){$('result').textContent=form.lastResult;$('result-summary').textContent=summary;$('status').textContent='Operation completed. '+summary;}
 resultLink.hidden=false;
 try{await reload();}catch{status.textContent+=' Records could not refresh; the operation completed. Refresh evidence before retrying a write.';$('catalog-status').textContent='Record refresh unavailable. Use Refresh evidence to try again.';}
 }catch(error){
 const message='Operation failed. Your input is retained. '+(error instanceof SyntaxError?'Check the JSON syntax, then try again.':error.code==='revision_conflict'?'This record changed. Inspect its latest revision before reviewing again.':'Inspect the details before retrying.');
 status.textContent=message;form.lastResult=error.message;form.lastSummary=message;form.lastOperation=sequence;resultLink.hidden=false;
 if(visibleOperation===sequence){$('status').textContent=message;$('result').textContent=error.message;$('result-summary').textContent=message;}
 }finally{busy.delete(command);submit.disabled=false;form.setAttribute('aria-busy','false');}
 });if(!bridge.id)return form;
 const section=node('section');section.append(form,bridge);return section;
}
function show(tab){
 if(!groups[tab]||activeTab===tab)return;activeTab=tab;
 for(const b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-current',b.dataset.tab===tab?'true':'false');
 for(const [key,panel]of panels)panel.hidden=key!==tab;
 if(!panels.has(tab)){const panel=node('div');panel.setAttribute('role','region');panel.setAttribute('aria-label',tab+' workflow');for(const row of groups[tab])panel.append(makeForm(...row));$('forms').append(panel);panels.set(tab,panel);}
 const selected=$('sources').value,input=$('extract-terms-document');if(tab==='terms'&&selected&&input&&!input.value)input.value=selected;
 suggestions();
}
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>show(b.dataset.tab);
$('reload').onclick=async()=>{const button=$('reload');if(button.disabled)return;button.disabled=true;try{await reload();}catch{$('catalog-status').textContent='Cannot refresh evidence. Existing drafts and source selection are retained.';}finally{button.disabled=false;}};
$('sources').onchange=selectEvidence;
$('open-evidence').onclick=()=>{$('evidence-panel').scrollIntoView();$('sources').focus();};
$('return-workflow').onclick=()=>{const b=document.querySelector(`[data-tab="${activeTab}"]`);b.scrollIntoView();b.focus();};
show('sources');reload().catch(()=>{$('status').textContent='Cannot load evidence. Check the local service, then refresh evidence.';});

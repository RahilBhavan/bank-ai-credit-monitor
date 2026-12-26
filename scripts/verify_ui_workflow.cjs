/* End-to-end form interactions in fresh stores, at desktop and phone widths.
 * Run through workload_budget.py. Real sources stay unapproved; only C05
 * receives a synthetic_test decision. No provider or external service calls.
 */
'use strict';
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.CREDIT_PLAYWRIGHT || '/home/rahil/scratch/idme-verify-fail-map/browser/node_modules/playwright');
const out = process.argv[2];
if (!out) throw Error('Fresh output path required');
fs.mkdirSync(out, {recursive:true});
const observations = [];
const save = () => fs.writeFileSync(path.join(out, 'observations.json'), JSON.stringify(observations, null, 2));

async function workflow(browser, width) {
  const dir = path.join(out, String(width));
  fs.mkdirSync(dir, {recursive:true});
  const server = spawn('python3', ['-m', 'credit_monitor.web_server', '--store', path.join(dir, 'store'), '--port', '0']);
  let page;
  try {
    const base = await new Promise((resolve, reject) => {
      let data = '';
      server.stdout.on('data', b => { data += b; const m = data.match(/http:\/\/127.0.0.1:\d+/); if (m) resolve(m[0]); });
      server.once('exit', c => reject(Error('Server exited: '+c)));
      server.once('error', reject);
    });
    page = await browser.newPage({viewport:{width, height:1000}, reducedMotion:'reduce'});
    const pageErrors = [], externalRequests = [];
    page.on('pageerror', e => pageErrors.push(String(e)));
    // Fail any external request; a local standalone workflow has no egress.
    await page.route('**/*', route => {
      if (route.request().url().startsWith(base+'/')) return route.continue();
      externalRequests.push(route.request().url()); return route.abort();
    });
    await page.goto(base);
    await page.locator('#status').filter({hasText:'No evidence loaded'}).waitFor();
    observations.push({width, check:'fresh empty state', status:'passed'}); save();
    await page.route(base+'/api/command', async route => {
      await page.locator('#status').filter({hasText:'Working locally'}).waitFor();
      assert.ok(await page.locator('button:disabled').count());
      observations.push({width,check:'loading status and disabled submitting control',status:'passed'}); save();
      await route.continue();
    }, {times:1});
    async function command(tab, cmd, args, expected=200) {
      await page.getByRole('button', {name:tab, exact:true}).click();
      for (const [key, value] of Object.entries(args)) {
        const field = page.locator('#'+cmd+'-'+key);
        if (typeof value === 'boolean') await field.setChecked(value);
        else if (await field.evaluate(n => n.tagName) === 'SELECT') await field.selectOption(String(value));
        else await field.fill(typeof value === 'object' ? JSON.stringify(value) : String(value));
      }
      const submit = page.locator('#'+cmd+'-'+Object.keys(args)[0]).locator('..').getByRole('button');
      const responsePromise = page.waitForResponse(r => r.url()===base+'/api/command' && r.request().method()==='POST');
      await submit.click();
      const response = await responsePromise;
      const body = await response.json();
      assert.equal(response.status(), expected, JSON.stringify(body));
      await page.waitForFunction(() => ![...document.querySelectorAll('button')].some(b => b.disabled));
      const shown = await page.locator('#result').textContent();
      const result = body.result || body;
      if (expected===200) assert.deepEqual(JSON.parse(shown), result);
      else assert.ok(shown.includes(result.code || result.error));
      observations.push({width, command:cmd, expected_http:expected, result}); save();
      return result;
    }
    const geo = await command('Sources','import',{manifest:'corpora/local/geo-web-excerpts/manifest.json'});
    const retry = await command('Sources','import',{manifest:'corpora/local/geo-web-excerpts/manifest.json'});
    assert.deepEqual(geo.document_ids, retry.document_ids);
    await page.locator('#sources').selectOption(geo.document_ids[0]);
    await page.locator('#coverage').filter({hasText:'partial'}).waitFor();
    assert.ok((await page.locator('#source-text').textContent()).length>100);
    const manifest = JSON.parse(fs.readFileSync('corpora/local/geo-web-excerpts/manifest.json'));
    const amendment = geo.document_ids[manifest.documents.findIndex(d => d.role==='amendment')];
    const predecessor = geo.document_ids[manifest.documents.findIndex(d => d.role==='predecessor')];
    const extracted = await command('Terms','extract-terms',{document:amendment});
    assert.equal(extracted.status,'needs_review');
    await command('Sources','import',{manifest:'evals/fixtures/synthetic-c05/manifest.json'});
    const proposed = await command('Terms','propose-terms',{proposal:'evals/fixtures/synthetic-c05/proposal.json','expected-revision':0,key:'ui-c05'});
    const calcArgs = {version:proposed.version_id,'testing-date':'2025-06-30','as-of':'2026-11-09T23:59:59Z',mode:'source_available'};
    assert.equal((await command('Terms','calculate-contract',calcArgs)).status,'uncomputed');
    const approved = await command('Terms','decide-terms',{version:proposed.version_id,'proposal-hash':proposed.proposal_hash,'expected-revision':proposed.revision,decision:'approve',scope:'synthetic_test',reason:'Synthetic C05 browser engineering check; domain validation pending',key:'ui-approval','attest-reviewed':true});
    const calculated = await command('Terms','calculate-contract',calcArgs);
    assert.equal(calculated.status,'computed'); assert.equal(calculated.value.display_2dp,'3.00');
    const changed = JSON.parse(fs.readFileSync('evals/fixtures/synthetic-c05/proposal.json'));
    changed.unresolved = ['Synthetic proposed definition change requires fresh review'];
    await command('Terms','propose-terms',{proposal:changed,'expected-revision':approved.revision,key:'ui-changed'});
    const stale = await command('Terms','calculate-contract',calcArgs);
    assert.equal(stale.status,'uncomputed'); assert.ok(stale.missing.includes('stale_approval'));
    await command('Financials','import-metrics',{root:'corpora/local/metrics-pinned'});
    const fcf = await command('Financials','calculate-fcf',{issuer:'0000320193',start:'2024-09-29',end:'2025-09-27','as-of':'2025-11-02T00:00:00Z',mode:'source_available','source-kind':'real_source'});
    assert.equal(fcf.value,'98767000000');
    // Exercise the shipped fixture default, rather than hiding a bad default.
    const published = await command('Financials','published-reconstruct',{'as-of':'2024-06-01T00:00:00Z',mode:'source_available'});
    assert.equal(published.evidence_tier,'published_reconstruction'); assert.deepEqual(published.periods.map(p=>p.display),['2.9','2.8']);
    const bridge = page.locator('#ratio-bridge');
    for(const text of ['2.9×','2.8×','-129','-84','465','498','uncomputed'])
      assert.ok((await bridge.innerText()).includes(text), text);
    await bridge.getByRole('button',{name:'Open review memo'}).click();
    await bridge.getByText('Review questions').waitFor();
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await bridge.screenshot({path:path.join(dir,'bridge.png')});
    await bridge.getByRole('button',{name:'Inspect memo and review history'}).click();
    await page.locator('[data-command="memo"] .form-status').filter({hasText:'Operation completed'}).waitFor();
    const draft = JSON.parse(await page.locator('#result').textContent());
    assert.equal(draft.status,'draft'); assert.equal(draft.body.claims[0].review_state,'proposed');
    for (const [cut,mode,reason] of [['2024-05-08','source_available','unavailable'],['2024-06-01','system_known','not yet received']]){
      const unavailable = await command('Financials','published-reconstruct',{'as-of':cut+'T00:00:00Z',mode});
      assert.equal(unavailable.status,'unresolved');
      assert.ok((await bridge.innerText()).includes(reason));
      assert.equal(await bridge.locator('button').count(),0);
      assert.ok(!(await bridge.innerText()).includes('2.9'));
    }
    const inventory = await command('Changes','inventory-create',{before:predecessor,after:amendment,'as-of':'2025-07-18T12:00:00Z',mode:'source_available'});
    const queue = await command('Changes','inventory-rank',{id:inventory.inventory_id,method:'B0',budget:1});
    assert.equal(queue.items.length,inventory.items.length); assert.ok(queue.items.some(i=>i.kind==='coverage_gap'));
    const docs = [predecessor,amendment];
    const context = {schema_version:'model-context.v1',issuer_id:manifest.issuer.cik,document_ids:docs,calculation_refs:[],family_id:manifest.family_id,facility_id:'geo-revolver',request:'Propose unresolved analyst questions',max_steps:6};
    const replay = docs.map(document_id=>({type:'tool',name:'read_document',args:{document_id,start:0,length:1000}}));
    replay.push({type:'proposal',proposal:{claims:[{text:'Which missing operative definitions need qualified review?',kind:'question',evidence:[],contrary_evidence:[],calculation_refs:[]}],unresolved:['Partial sources and qualified interpretation pending']}});
    const run = await command('Memo','model-run',{context,replay});
    assert.equal(run.status,'completed');
    const memo = await command('Memo','memo-from-run',{run:run.run_id,'as-of':'2027-01-01T00:00:00Z',mode:'source_available',title:'Actual GEO excerpts; builder replay; unresolved'});
    assert.equal(memo.status,'draft'); assert.ok(memo.body.open_items.length);
    const reviewArgs = {id:memo.memo_id,'expected-revision':memo.revision,action:'review_claim',payload:{claim_id:memo.body.claims[0].claim_id,decision:'approved',reason:'Local question disposition only; domain pending'}};
    await command('Memo','memo-change',reviewArgs);
    const conflict = await command('Memo','memo-change',reviewArgs,400);
    assert.equal(conflict.code,'revision_conflict');
    assert.equal(await page.locator('#memo-change-id').inputValue(),memo.memo_id);
    const inspected = await command('Memo','memo',{id:memo.memo_id});
    assert.equal(inspected.status,'draft');
    const disposition = await command('Memo','memo-change',{id:memo.memo_id,'expected-revision':inspected.revision,action:'dispose_unknown',payload:{item_id:inspected.body.open_items[0].item_id,disposition:'investigate',reason:'Keep the missing contract evidence in the investigation queue'}});
    assert.equal(disposition.status,'draft');
    await command('Memo','memo-history',{id:memo.memo_id});
    const bundle = path.join(dir,'bundle');
    await command('Replay','memo-export',{id:memo.memo_id,out:bundle});
    const verified = await command('Replay','memo-verify',{bundle});
    assert.equal(verified.human_validation,'pending');
    await page.reload();
    await page.getByText('Saved records',{exact:true}).click();
    await page.locator('#records').filter({hasText:memo.memo_id}).waitFor();
    await command('Memo','memo',{id:memo.memo_id});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.keyboard.press('Tab');
    assert.notEqual(await page.evaluate(()=>document.activeElement.tagName),'BODY');
    assert.deepEqual(pageErrors,[]);
    assert.deepEqual(externalRequests,[]);
    await page.screenshot({path:path.join(dir,'workflow.png'),fullPage:true});
    observations.push({width,check:'persisted reload, no overflow, keyboard focus, reduced motion, no page errors',status:'passed'});save();
  } finally {
    if (page) await page.close();
    if (server.exitCode===null && server.signalCode===null) {
      const ended = new Promise(resolve=>server.once('exit',resolve)); server.kill(); await ended;
    }
  }
}
(async()=>{
  const browser = await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
  try {for (const width of [1440,390]) await workflow(browser,width);}
  finally {await browser.close();}
  fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({status:'passed',widths:[1440,390],human_validation:'pending',model:'builder_authored_replay',operative_contract_validity:'pending'},null,2));
  console.log('Full UI workflow passed at desktop and phone widths');
})().catch(e=>{console.error(e);process.exitCode=1;});

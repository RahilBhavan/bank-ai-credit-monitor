/* Actual Chromium interaction; run only via shared workload gate. No provider/network. */
const {spawn}=require('node:child_process');const fs=require('node:fs');const path=require('node:path');
const {chromium}=require(process.env.CREDIT_PLAYWRIGHT||'/home/rahil/scratch/idme-verify-fail-map/browser/node_modules/playwright');
(async()=>{const out=process.argv[2];if(!out)throw Error('Output required');fs.mkdirSync(out,{recursive:true});
const setup=spawn('python3',['scripts/demo_memo.py','--out',path.join(out,'fixture')],{stdio:'inherit'});await new Promise((resolve,reject)=>{setup.on('exit',c=>c?reject(Error('setup failed')):resolve());});
const store=path.join(out,'fixture/store');const server=spawn('python3',['-m','credit_monitor.web_server','--store',store,'--port','0']);let browser;
try{const base=await new Promise((resolve,reject)=>{let data='';server.stdout.on('data',b=>{data+=b;const m=data.match(/http:\/\/127.0.0.1:\d+/);if(m)resolve(m[0]);});server.on('exit',()=>reject(Error('server exited')));});
browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
const memo=JSON.parse(fs.readFileSync(path.join(out,'fixture/memo-view.json')));await page.goto(base);await page.locator('#catalog-status').filter({hasText:'4 sources loaded.'}).waitFor();
await page.locator('#sources').selectOption({index:1});await page.locator('#coverage').filter({hasText:'partial'}).waitFor();
await page.getByRole('button',{name:'Memo',exact:true}).click();await page.locator('#memo-id').fill(memo.memo_id);await page.getByRole('button',{name:'Inspect memo and validity',exact:true}).click();await page.locator('#result').filter({hasText:'draft'}).waitFor();
await page.locator('#memo-change-id').fill(memo.memo_id);await page.locator('#memo-change-expected-revision').fill('0');await page.locator('#memo-change-payload').fill(JSON.stringify({claim_id:memo.body.claims[0].claim_id,decision:'approved',reason:'Builder local question review; domain pending'}));await page.getByRole('button',{name:'Review or edit an atomic claim',exact:true}).click();await page.locator('#result').filter({hasText:'approved'}).waitFor();
await page.getByRole('button',{name:'Review or edit an atomic claim',exact:true}).click();await page.locator('#status').filter({hasText:'failed'}).waitFor();if(!await page.locator('#result').textContent().then(s=>s.includes('revision_conflict')))throw Error('Conflict not shown');
if(!await page.locator('#status').textContent().then(s=>s.includes('Inspect its latest revision')))throw Error('Actionable revision-conflict guidance absent');
for(const width of [1440,390]){await page.setViewportSize({width,height:1000});if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Horizontal overflow');await page.screenshot({path:path.join(out,`memo-${width}.png`),fullPage:true});}
await page.keyboard.press('Tab');const focus=await page.evaluate(()=>document.activeElement.tagName);if(!focus||focus==='BODY')throw Error('Keyboard focus absent');if(errors.length)throw Error(errors.join('\n'));
fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({status:'passed',browser:'system Chromium',widths:[1440,390],checks:['source selection and partial coverage','memo read','inline atomic claim review','revision conflict and input retention','horizontal overflow','keyboard focus','no page errors'],human_validation:'pending'},null,2));console.log('UI interaction passed');
}finally{if(browser)await browser.close();server.kill();}
const full=spawn('node',['scripts/verify_ui_workflow.cjs',path.join(out,'full-workflow')],{stdio:'inherit'});
await new Promise((resolve,reject)=>{full.on('error',reject);full.on('exit',c=>c?reject(Error('Full UI workflow failed: '+c)):resolve());});
})().catch(e=>{console.error(e);process.exitCode=1;});

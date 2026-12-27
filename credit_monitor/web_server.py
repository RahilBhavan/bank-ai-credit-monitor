"""Loopback-only, token-protected local operator UI. No external/service capability."""
from contextlib import closing
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import json,os,secrets,subprocess,sys,tempfile
from urllib.parse import urlsplit,parse_qs
from .evidence import CreditError,canonical,read_json
# Closed CLI bridge: flag names/types are parsed again by the existing CLI.
COMMANDS={
'import':['manifest'],'extract-terms':['document'],'propose-terms':['proposal','expected-revision','key'],
 'terms':['version'],'term-history':['version'],'decide-terms':['version','proposal-hash','expected-revision','decision','scope','reason','key','attest-reviewed'],
 'calculate-contract':['version','testing-date','as-of','mode'],'fact-history':[], 'import-metrics':['root'],
 'calculate-fcf':['issuer','start','end','as-of','mode','source-kind'],'published-reconstruct':['fixture','as-of','mode'],
 'inventory-create':['before','after','as-of','mode','impact'],'inventory-rank':['id','method','budget'],
 'inventory-override':['id','item','priority','disposition','reason','expected-revision'],
 'dependency-capture':['version','testing-date','as-of','mode'],'dependency-compare':['before','after'],'dependency-impact':['id'],
 'model-run':['context','replay'],'model-run-record':['id'],'memo-from-run':['run','as-of','mode','title'],
 'memo-published':['id','as-of','mode'],'memo':['id'],'memo-history':['id'],'memo-change':['id','expected-revision','action','payload'],'memo-export':['id','out'],'memo-verify':['bundle'],'reconcile':[]}
PATH_ARGS={'manifest','proposal','root','fixture','context','replay','payload','out','bundle'}
def make_server(store,port=8765,workspace=None):
    workspace=Path(workspace or Path.cwd()).resolve()
    def documents():
        with closing(store.connect()) as db:issuers=[r[0] for r in db.execute('SELECT cik FROM issuers ORDER BY cik')]
        return [d for issuer in issuers for d in store.documents(issuer)]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass # no source or token logs
        def reply(self,status,value,kind='application/json'):
            raw=(canonical(value) if kind=='application/json' else value).encode();self.send_response(status)
            for k,v in {'Content-Type':kind+'; charset=utf-8','Content-Length':str(len(raw)),'X-Content-Type-Options':'nosniff','Cache-Control':'no-store', 'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(raw)
        def allowed(self):
            host=self.headers.get('Host','');valid={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            return host in valid and self.headers.get('Origin','http://'+host)=='http://'+host
        def do_GET(self):
            if not self.allowed():return self.reply(403,{'error':'local_origin_required'})
            url=urlsplit(self.path)
            try:
                if url.path in {'/','/app.js','/style.css'}:
                    name={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}[url.path]
                    value=(Path(__file__).parent/'web'/name).read_text().replace('__TOKEN__',self.server.token)
                    return self.reply(200,value,{'index.html':'text/html','app.js':'text/javascript','style.css':'text/css'}[name])
                if url.path=='/api/catalog':
                    with closing(store.connect()) as db:
                        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")};data={}
                        for key,table,column in [('versions','term_versions','id'),('memos','memos','id'),('runs','model_runs','id'),('inventories','change_inventories','id')]:
                            data[key]=[r[0] for r in db.execute(f'SELECT {column} FROM {table}')] if table in tables else []
                    data['documents']=documents();data['commands']=COMMANDS
                    return self.reply(200,data)
                if url.path=='/api/document':
                    key=parse_qs(url.query).get('id',[''])[0];doc=next((d for d in documents() if d['document_id']==key),None)
                    if not doc:raise CreditError('unknown_document','Unknown source')
                    return self.reply(200,{'document':doc,'text':store.text(doc)})
                self.reply(404,{'error':'not_found'})
            except (CreditError,ValueError,KeyError) as e:self.reply(400,{'error':getattr(e,'code','invalid_request'),'message':str(e)})
        def do_POST(self):
            if not self.allowed() or not secrets.compare_digest(self.headers.get('X-Credit-Token',''),self.server.token):return self.reply(403,{'error':'local_token_required'})
            temporary=[]
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=262144:raise CreditError('request_size','Bounded request required')
                value=json.loads(self.rfile.read(length))
                if not isinstance(value,dict):raise CreditError('invalid_request','Object required')
                command=value.get('command');args=value.get('args')
                if self.path!='/api/command' or set(value)!={'command','args'} or command not in COMMANDS or not isinstance(args,dict) or not set(args)<=set(COMMANDS[command]):raise CreditError('command_denied','Closed local command required')
                argv=[sys.executable,'-m','credit_monitor','--store',str(store.directory),command]
                for key,val in args.items():
                    if key=='attest-reviewed':
                        if val is True:argv.append('--attest-reviewed')
                        elif val is not False:raise CreditError('invalid_flag','Boolean required')
                        continue
                    if key in {'proposal','context','replay','payload'} and isinstance(val,(dict,list)):
                        input_dir=workspace/'artifacts'/'ui-inputs';input_dir.mkdir(parents=True,exist_ok=True)
                        with tempfile.NamedTemporaryFile(mode='w',suffix='.json',dir=input_dir,delete=False) as handle:handle.write(canonical(val));temporary.append(Path(handle.name));val=handle.name
                    if not isinstance(val,(str,int)) or isinstance(val,bool) or len(str(val))>16000:raise CreditError('invalid_argument','Bounded scalar required')
                    if key in PATH_ARGS:
                        path=(workspace/str(val)).resolve()
                        if not path.is_relative_to(workspace):raise CreditError('path_scope','Paths remain inside project workspace')
                        val=str(path)
                    if command=='memo-verify' and key=='bundle':argv.append(str(val))
                    else:argv.extend(['--'+key,str(val)])
                done=subprocess.run(argv,cwd=workspace,capture_output=True,text=True,timeout=60,env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parents[1])})
                try:result=json.loads(done.stdout)
                except ValueError:result={'error':'invalid_command_arguments','message':done.stderr[-4000:]}
                self.reply(200 if done.returncode==0 else 400,{'exit_code':done.returncode,'result':result})
            except (CreditError,ValueError,TypeError,subprocess.TimeoutExpired) as e:self.reply(400,{'error':getattr(e,'code','invalid_request'),'message':str(e)})
            finally:
                for path in temporary:path.unlink(missing_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler);server.token=secrets.token_urlsafe(32);return server

def main():
    import argparse
    from .store import Store
    p=argparse.ArgumentParser();p.add_argument('--store',type=Path,default=Path('artifacts/credit-data'));p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    with make_server(Store(a.store),a.port) as server:
        print(f'Local credit desk: http://127.0.0.1:{server.server_port}',flush=True);server.serve_forever()
if __name__=='__main__':main()

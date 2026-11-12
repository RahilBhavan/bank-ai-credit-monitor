"""Local HTTP boundary checks; browser interaction is a separate gated check."""
import json,threading,urllib.request,urllib.error
from test_formula_dependencies import ImpactFixture
from credit_monitor.web_server import make_server
class Web(ImpactFixture):
    def setUp(self):
        super().setUp();self.server=make_server(self.store,0,self.root);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.addCleanup(self.stop)
    def stop(self):self.server.shutdown();self.server.server_close();self.thread.join()
    def request(self,path,body=None,token=True,origin=None):
        req=urllib.request.Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json',**({'X-Credit-Token':self.server.token} if token else {}),**({'Origin':origin} if origin else {})})
        try:
            with urllib.request.urlopen(req) as r:return r.status,json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e:return e.code,json.loads(e.read())
    @property
    def base(self):return 'http://127.0.0.1:'+str(self.server.server_address[1])
    def test_sources_and_real_command(self):
        code,data=self.request('/api/catalog');self.assertEqual(code,200);self.assertEqual(len(data['documents']),1)
        code,data=self.request('/api/command',{'command':'terms','args':{'version':self.version['version_id']}});self.assertEqual(code,200);self.assertEqual(data['result']['version_id'],self.version['version_id'])
    def test_cross_origin_missing_token_and_arbitrary_command_denied(self):
        body={'command':'reconcile','args':{}}
        self.assertEqual(self.request('/api/command',body,False)[0],403)
        self.assertEqual(self.request('/api/command',body,origin='https://evil.invalid')[0],403)
        self.assertEqual(self.request('/api/command',{'command':'fetch','args':{}})[0],400)
        self.assertEqual(self.request('/api/command',{'command':'import','args':{'manifest':'/etc/passwd'}})[0],400)
    def test_html_and_source_are_separate_inert_bytes(self):
        with urllib.request.urlopen(self.base) as r:html=r.read().decode()
        self.assertIn('Credit evidence desk',html);self.assertNotIn('innerHTML',html)
        doc=self.store.documents(self.proposal['issuer_id'])[0]
        code,data=self.request('/api/document?id='+doc['document_id']);self.assertEqual(code,200);self.assertIn('SYNTHETIC',data['text'])

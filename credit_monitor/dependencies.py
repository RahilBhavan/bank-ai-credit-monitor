"""Atomic immutable graph captures and current S2 authority checks. No new approval API."""
from contextlib import closing
import json
from .dependency_engine import ENGINE, compare, graph_issues, nodes_for, project
from .evidence import CreditError, canonical, fingerprint, now, timestamp
from .term_store import TermService


class GraphService:
    def __init__(self,store):
        self.store=store;self.terms=TermService(store)
        with closing(store.connect()) as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS dependency_graphs(id TEXT PRIMARY KEY,data_hash TEXT NOT NULL,data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS dependency_impacts(id TEXT PRIMARY KEY,data_hash TEXT NOT NULL,data TEXT NOT NULL);''')

    def authority_issues(self,view,decision_id=None):
        issues=list(view['issues'])
        if not view['is_current']:issues.append('stale_or_superseded_term_version')
        if not view['decision'] or view['decision']['decision']!='approve':issues.append('approved_term_version_required')
        if decision_id is not None and (not view['decision'] or view['decision']['decision_id']!=decision_id):issues.append('stale_approval_receipt')
        return sorted(set(issues))

    def capture(self,version_id,testing_date,as_of,mode):
        cutoff=timestamp(as_of).isoformat()
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            view=self.terms.view(db,version_id);p=view['proposal'];docs=self.terms.documents(db,p)
            if view['approval_state']=='superseded':
                raise CreditError('superseded_term_version','Use historical graph lookup; superseded terms cannot create a fresh normative capture')
            request={'engine':ENGINE,'version':version_id,'decision':view['decision'],
                     'live_source_binding':self.terms.binding(p,docs),'testing_date':testing_date,'as_of':cutoff,'mode':mode}
            key=fingerprint(request)
            existing=db.execute('SELECT data_hash,data FROM dependency_graphs WHERE id=?',(key,)).fetchone()
            if existing:return self._decode(key,existing)
            snapshot={'schema_version':ENGINE,'issuer_id':p['issuer_id'],'family_key':view['family_key'],
                      'family_id':p['family_id'],'facility_id':p['facility_id'],'source_kind':p['source_kind'],
                      'term_version_id':version_id,'term_created_at':view['created_at'],'recorded_at':now(),
                      'proposal':p,'decision':view['decision'],'documents':docs,
                      'source_inventory_hash':fingerprint(docs),'nodes':nodes_for(p,docs),
                      'issues':sorted(set(self.authority_issues(view)+graph_issues(p))),
                      'review_provenance':view['review_provenance'],'human_validation':'pending'}
            for node in snapshot['nodes'].values():node['review_state']=view['approval_state']
            snapshot['initial_projection']=project(snapshot,testing_date,cutoff,mode)
            db.execute('INSERT INTO dependency_graphs VALUES(?,?,?)',(key,fingerprint(snapshot),canonical(snapshot)))
            return {'graph_id':key,**snapshot,'drafts':snapshot['initial_projection']['drafts']}

    def _decode(self,key,row):
        data=json.loads(row[1])
        if fingerprint(data)!=row[0]:raise CreditError('corrupt_dependency_record','Dependency snapshot hash mismatch')
        for doc in data['documents']:
            self.store.blob(doc['sha256']);self.store.blob(doc['text_sha256'])
        return {'graph_id':key,**data,'drafts':data['initial_projection']['drafts']}

    def get(self,key):
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT data_hash,data FROM dependency_graphs WHERE id=?',(key,)).fetchone()
        if not row:raise CreditError('unknown_dependency_graph','Unknown graph snapshot')
        return self._decode(key,row)

    def replay(self,key,testing_date,as_of,mode):
        # Serialize current authority/source read with imports/decisions and snapshot integrity.
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT data_hash,data FROM dependency_graphs WHERE id=?',(key,)).fetchone()
            if not row:raise CreditError('unknown_dependency_graph','Unknown graph snapshot')
            snapshot=self._decode(key,row);view=self.terms.view(db,snapshot['term_version_id'])
            issues=self.authority_issues(view,snapshot['decision']['decision_id'] if snapshot['decision'] else -1)
            result=project(snapshot,testing_date,as_of,mode,issues)
            return {'graph_id':key,**result,'current_authority':'eligible_local_review' if not issues else 'invalidated_or_unapproved',
                    'source_kind':snapshot['source_kind'],'human_validation':'pending'}

    def compare(self,before,after):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            snapshots=[]
            for key in [before,after]:
                row=db.execute('SELECT data_hash,data FROM dependency_graphs WHERE id=?',(key,)).fetchone()
                if not row:raise CreditError('unknown_dependency_graph','Unknown graph snapshot')
                snapshots.append(self._decode(key,row))
            report=compare(*snapshots)
            report.update(before_graph_id=before,after_graph_id=after)
            report['current_authority']={}
            for key,s in zip([before,after],snapshots):
                view=self.terms.view(db,s['term_version_id']);decision=s['decision']
                issues=self.authority_issues(view,decision['decision_id'] if decision else -1)
                report['current_authority'][key]={'status':'eligible_local_review' if not issues else 'invalidated_or_unapproved','issues':issues}
            identity=fingerprint(report)
            db.execute('INSERT OR IGNORE INTO dependency_impacts VALUES(?,?,?)',(identity,fingerprint(report),canonical(report)))
            return {'impact_id':identity,**report}

    def impact(self,key):
        with closing(self.store.connect()) as db:row=db.execute('SELECT data_hash,data FROM dependency_impacts WHERE id=?',(key,)).fetchone()
        if not row:raise CreditError('unknown_dependency_impact','Unknown stored impact')
        report=json.loads(row[1])
        if fingerprint(report)!=row[0] or fingerprint(report)!=key:raise CreditError('corrupt_dependency_record','Impact hash mismatch')
        return {'impact_id':key,**report,'authority_notice':'Recorded authority state; request a fresh comparison/replay for current eligibility'}

"""Bounded public author-source development acquisition. No model/install/submission."""
from datetime import datetime,timezone
from hashlib import sha1,sha256
import json
from pathlib import Path
import urllib.request
import zipfile

BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'corpora/local/benchmarks'
EVIDENCE=BASE/'artifacts/loop/CREDIT-E1/attempt-1'
REPOS={'FinQA':'0f16e2867befa6840783e58be38c9efb9229d742','ConvFinQA':'cf3eed2d5984960bf06bb8145bcea5e80b0222a6'}
records=[]
for name,commit in REPOS.items():
    meta=json.loads((EVIDENCE/(name+'-file-metadata.json')).read_text())
    assert meta['size']<20*1024*1024
    target=OUT/name/('dev.json' if name=='FinQA' else 'data.zip');target.parent.mkdir(parents=True,exist_ok=True)
    url=meta['download_url'];expected=f'https://raw.githubusercontent.com/czyssrs/{name}/{commit}/'
    assert url.startswith(expected)
    if not target.exists():
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'credit-monitor-bounded-dev-source'}),timeout=30) as response, target.open('xb') as output:
            total=0
            while chunk:=response.read(65536):
                total+=len(chunk)
                if total>meta['size']:raise ValueError('Source exceeded declared size')
                output.write(chunk)
    raw=target.read_bytes()
    assert len(raw)==meta['size'] and sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==meta['sha']
    record={'repository':f'https://github.com/czyssrs/{name}','commit':commit,'url':url,'path':str(target.relative_to(BASE)),
            'bytes':len(raw),'sha256':sha256(raw).hexdigest(),'git_blob_sha1':meta['sha'],
            'acquired_at':datetime.now(timezone.utc).isoformat(),'exposure':'public_development_acquired_by_builder_not_sealed',
            'license':'MIT repository notice retained; underlying report redistribution review pending; local only',
            'source_labels':'External author-published programs/results; builder did not author these answers',
            'resource_scope':'<20MiB each, sequential streaming, stdlib only, no upstream code execution'}
    if name=='ConvFinQA':
        with zipfile.ZipFile(target) as archive:
            names=archive.namelist();record['archive_members']=names
            dev=[f for f in archive.infolist() if f.filename.endswith('/dev.json') or f.filename=='dev.json']
            assert len(dev)==1 and dev[0].file_size<16*1024*1024
            body=archive.read(dev[0]);dest=target.parent/'dev.json';dest.write_bytes(body)
            record['selected_member']={'name':dev[0].filename,'bytes':len(body),'sha256':sha256(body).hexdigest(),'path':str(dest.relative_to(BASE))}
    records.append(record)
(EVIDENCE/'acquisition.json').write_text(json.dumps({'selection_frozen_before_inspection':'FinQA first 12 dev examples, ConvFinQA first 3 dev conversations/all turns; no selection by success. Public development adapter validation, not benchmark generalization.','records':records},indent=2)+'\n')
print(json.dumps(records,indent=2))

import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from servidor.painel import core,keys
from cryptography import x509
from cryptography.hazmat.primitives.serialization import load_pem_private_key,pkcs12,BestAvailableEncryption

def test_credentials():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'vault.db'
        engine=create_engine('sqlite:///'+str(path))
        with patch.multiple(core,DB=path,engine=engine,_ready=False):
            app=FastAPI()
            app.include_router(keys.router)
            app.dependency_overrides[core.account]=lambda:'demo'
            client=TestClient(app)
            pw=' only-local-dummy '
            def create(endpoint,data):
                res=client.post('/keys/'+endpoint,json=data)
                assert res.status_code==200,res.text
                assert pw not in res.text
                return res.json()
            ssh=create('ssh',dict(name='Identity',password=pw))
            assert ssh['metadata']['public'].startswith('ssh-ed25519 ')
            profile=create('profiles',dict(key=ssh['id'],host='example.invalid',user='git'))
            assert client.delete('/keys/profile/'+profile['id']).status_code==200
            base=dict(org='Test',country='BR',algorithm='ECDSA P-256',digest='SHA-256',password=pw)
            ca=create('authorities',dict(base,name='Root',years=10,depth=1))
            sub=create('authorities',dict(base,name='Inter',years=4,depth=0,issuer=ca['id'],issuer_password=pw))
            params=dict(base,name='example.invalid',days=90,use='Site TLS',san='example.invalid',issuer=sub['id'],issuer_password=pw)
            issued=create('certificates',params)
            def cert(x):return x509.load_pem_x509_certificate(x['metadata']['public'].encode())
            cert(issued).verify_directly_issued_by(cert(sub))
            cert(sub).verify_directly_issued_by(cert(ca))
            with core.db() as session:
                secret=session.get(keys.Identity,issued['id']).secret
                key=load_pem_private_key(secret,pw.encode())
            raw=pkcs12.serialize_key_and_certificates(b'x',key,cert(issued),[cert(sub)],BestAvailableEncryption(pw.encode()))
            protected,meta=keys.crypto.import_file(raw,keys.ImportPFX(file='a.pfx',password=pw,protection=pw))
            assert meta['fingerprint']==issued['metadata']['fingerprint']
            assert client.post('/keys/certificates',json=dict(params,issuer_password='wrong')).status_code==422
            assert pw.encode() not in path.read_bytes()
            app.dependency_overrides[core.account]=lambda:'other'
            assert client.get('/keys').json()==[]
            assert client.post('/keys/certificates',json=params).status_code==404
        engine.dispose()

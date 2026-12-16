"""Isolated security API checks. Run from the Configurações repository."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from unittest import TestCase, mock
from tempfile import TemporaryDirectory
from pathlib import Path

from servidor.painel import core,security,power


def rule_lifecycle(client):
    base='/security/firewall'
    data=dict(name='Site',port='8080',proto='TCP')
    res=client.post(base+'/services?version=0',json=data)
    assert res.status_code==200
    service=next(k for k,v in res.json()['services'].items() if v['name']=='Site')
    rules=base+'/rules'
    data.update(service=service,scope='Rede local',dir='Entrada',enabled=True,policy='Permitir')
    url=rules+'?version=1'
    for port in ['0','65536','80-40','80,','a']:
        assert client.post(url,json=dict(data,port=port)).status_code==422
    for port in ['22','8445','8446','8000-9000']:
        assert client.post(url,json=dict(data,port=port,policy='Bloquear')).status_code==422
    res=client.post(url,json=data)
    assert res.status_code==200
    assert client.post(url,json=data).status_code==409
    url=rules+'/'+next(iter(res.json()['rules']))
    assert client.put(url+'?version=2',json=dict(data,dir='Saída')).status_code==200
    assert len(client.get('/security/events').json())==3
    client.app.dependency_overrides[core.account]=lambda:'bob'
    assert client.get(base).json()['rules']=={}
    assert not client.get('/security/events').json()
    client.app.dependency_overrides[core.account]=lambda:'alice'
    assert client.delete(url+'?version=3').json()['rules']=={}


def probes(client):
    from subprocess import CompletedProcess
    def run(*args,**kwargs):
        return CompletedProcess(args,0,'Status: Enabled\nroot sshd 100 3 tcp4 *:22 *:*\nroot python 101 4 tcp4 127.0.0.1:8445 *:*')
    with mock.patch.object(security.native,'run',run), mock.patch.object(security.native.sys,'platform','freebsd'):
        status=client.get('/security/status').json()
    assert status['pf'] and status['ssh'] and not status['web']
    assert client.post('/security/scan',json={'folder':'../../etc'}).status_code==422
    with mock.patch.object(security.grp,'getgrnam',side_effect=KeyError):
        assert client.post('/security/integrity/packages').status_code==403


class SecurityTest(TestCase):
    def test_api(self):
        with TemporaryDirectory() as root:
            path=Path(root)/'private'/'test.db'
            engine=create_engine('sqlite:///'+str(path))
            app=FastAPI()
            app.include_router(security.router)
            app.include_router(power.router)
            app.dependency_overrides[core.account]=lambda:'alice'
            with mock.patch.multiple(core, engine=engine, DB=path, _ready=False), TestClient(app) as client:
                rule_lifecycle(client)
                probes(client)
                route='/lock/appearance'
                assert client.get(route).json()['account'] is None
                assert client.put(route,json={'blur':21}).status_code==422
                assert client.put(route,json={'idle_minutes':600}).status_code==422
                assert client.put(route,json={'show_account':True,'wallpaper':'dark'}).json()['account']=='alice'
                assert client.get(route).json()['wallpaper']=='dark'
                app.dependency_overrides[core.account]=lambda:'bob'
                assert client.get(route).json()['wallpaper']=='tribo'
            engine.dispose()

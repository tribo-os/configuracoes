"""No real accounts or programs are invoked."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from servidor.painel import core, profiles


class StartupTests(TestCase):
    def test_once_per_session(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/'profiles.sqlite'
            marker=Path(directory)/'active'
            engine=create_engine('sqlite:///'+str(path))
            try:
                with mock.patch.multiple(core, DB=path, engine=engine, _ready=False), \
                     mock.patch.object(profiles,'_active',marker), \
                     mock.patch.object(profiles,'catalog',return_value={'loja':'Loja','terminal':'Terminal'}):
                    self.exercise(marker)
            finally:
                engine.dispose()

    def exercise(self,marker):
        app=FastAPI()
        app.include_router(profiles.router)
        app.dependency_overrides[core.account]=lambda:'alice'
        client=TestClient(app,client=('127.0.0.1',1234))
        path='/profiles/startup'
        launch=path+'/claim'
        item={'id':'loja','delay':3,'active':True}
        self.assertEqual(client.put(path,json={'items':[item,item]}).status_code,422)
        self.assertEqual(client.put(path,json={'items':[dict(item,id='missing')]}).status_code,409)
        self.assertEqual(client.put(path,json={'items':[dict(item,delay=-1)]}).status_code,422)
        self.assertEqual(client.put(path,json={'items':[item,dict(item,id='terminal',active=False)]}).status_code,200)
        self.assertEqual(client.post(launch).status_code,409)
        marker.touch()
        self.assertEqual(TestClient(app,base_url='https://example.org').post(launch).status_code,403)
        self.assertEqual(client.post(launch).json()['items'],[item])
        self.assertEqual(client.post(launch).json()['items'],[])
        marker.write_text('new')
        self.assertEqual(client.post(launch).json()['items'],[item])
        app.dependency_overrides[core.account]=lambda:'bob'
        self.assertEqual(client.get(path).json()['items'],[])

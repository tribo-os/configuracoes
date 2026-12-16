"""Testes em SQLite descartável e servidor SFTP efêmero em loopback."""
import contextlib
import hashlib
import base64
import os
from pathlib import Path
import socket
import tempfile
import threading
from unittest import TestCase, mock
from datetime import datetime

import paramiko
from sqlalchemy import create_engine
from fastapi import FastAPI
from fastapi.testclient import TestClient

from servidor.painel import backup, backup_schedule as schedule, backup_worker as worker, core
from servidor.painel.keys_crypto import ssh
from servidor.painel.keys_schema import SSHKey
from servidor.painel.backup_schema import Plan


class ScheduleTests(TestCase):
    def test_missing_profile_preserves_local(self):
        plan=Plan(folders=['Music'],remote=dict(profile='a'*32,fingerprint='SHA256:'+'A'*43,directory='/'))
        state=backup.Summary(plan=plan,snapshots=[])
        stats=dict(files=1,skipped=0,entries=1,bytes=10,sha256='c'*64)
        with mock.patch.object(backup,'summary',return_value=state), \
             mock.patch.object(backup,'worker',return_value=stats), \
             mock.patch.object(backup,'audit'), \
             mock.patch.object(backup,'persist') as persist, \
             mock.patch.object(backup,'connection',side_effect=backup.HTTPException(404)):
            item=backup.create(backup.Password(password='senha-local-de-teste'),'alice')
            assert not item.replicated
            persist.assert_called_once_with('alice',[item])

    def test_periods(self):
        after=datetime(2026,12,31,23).timestamp()
        for period,date in [('monthly',1),('weekly',4),('daily',1)]:
            cfg=Plan(frequency=period,folders=['Music'])
            self.assertEqual(schedule.next_run(cfg,after),datetime(2027,1,date,21).timestamp())

    def test_schedule(self):
        app=FastAPI()
        app.include_router(backup.router)
        app.dependency_overrides[core.account]=lambda:'test'
        client=TestClient(app)
        secret='Senha descartável de teste'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.db'
            engine=create_engine('sqlite:///'+str(path))
            with mock.patch.multiple(core,DB=path,engine=engine,_ready=False):
                response=client.put('/backup/plan',json=dict(folders=['Music'],frequency='daily',password=secret))
                assert response.status_code==200,response.text
                assert secret not in response.text
                assert secret not in client.get('/backup').text
                r=core.read('test','backup.schedule')
                assert secret not in str(r)
                assert (path.parent/'backup.key').stat().st_mode&0o777==0o600
                action=mock.Mock(return_value=mock.Mock(remote=None))
                schedule.tick(r['next']+60,action,backup.lock)
                schedule.tick(r['next']+90,action,backup.lock)
                assert action.call_count==1
                self.assertEqual(action.call_args.args[0].password.get_secret_value(),secret)
                self.assertEqual(backup.summary('test').status,'Concluída')
                assert client.put('/backup/plan',json=dict(folders=['Music'])).status_code==200
                assert not core.read('test','backup.schedule')['sealed']
            engine.dispose()


class Auth(paramiko.ServerInterface):
    def check_auth_publickey(self,user,key):
        return paramiko.AUTH_SUCCESSFUL if user=='test' and key.asbytes()==self.expected else paramiko.AUTH_FAILED
    def check_channel_request(self,kind,chanid):
        return paramiko.OPEN_SUCCEEDED if kind=='session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED


class Files(paramiko.SFTPServerInterface):
    def stat(self,path):
        return paramiko.SFTPAttributes.from_stat(os.stat('server'))
    def open(self,path,flags,attr):
        assert path=='/server/sample.tribo'
        handle=paramiko.SFTPHandle(flags)
        stream=os.fdopen(os.open('server/sample.tribo',flags,0o600),'wb' if flags&os.O_WRONLY else 'rb')
        handle.readfile=handle.writefile=stream
        handle.stat=lambda:paramiko.SFTPAttributes.from_stat(os.fstat(stream.fileno()))
        return handle


class RemoteTests(TestCase):
    def test_replica(self):
        if os.geteuid()==0:self.skipTest('Conta sem privilégios necessária')
        with tempfile.TemporaryDirectory() as tmp,contextlib.chdir(tmp),socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            sock.listen()
            host=paramiko.RSAKey.generate(2048)
            secret='senha descartável ssh'
            key,meta=ssh(SSHKey(name='cliente',password=secret))
            auth=Auth()
            auth.expected=base64.b64decode(meta['public'].split()[1])
            def serve():
                for index in range(4):
                    client,_=sock.accept()
                    with paramiko.Transport(client) as t:
                        t.add_server_key(host)
                        t.set_subsystem_handler('sftp',paramiko.SFTPServer,Files)
                        try:
                            t.start_server(server=auth)
                        except (ConnectionResetError,EOFError,paramiko.SSHException):
                            if index==0:continue
                            raise
                        t.join(timeout=10)
            thread=threading.Thread(target=serve,daemon=True)
            thread.start()
            fp='SHA256:'+base64.b64encode(hashlib.sha256(host.asbytes()).digest()).decode().rstrip('=')
            profile=dict(host='127.0.0.1',port=sock.getsockname()[1],user='test',algorithm='Ed25519',
                         private=key.decode(),passphrase=secret,fingerprint=fp,directory='/server')
            Path('server').mkdir()
            Path('Music').mkdir()
            Path('Music/a').write_text('arquivo')
            data=dict(name='sample.tribo',folders=['Music'],password='senha da cópia de teste')
            prior=os.umask(0o077)
            try:
                created=worker.run(dict(data,operation='create'))
                transfer=dict(data,sha256=created['sha256'],connection=profile)
                with self.assertRaisesRegex(ValueError,'Impressão'):
                    worker.run(dict(transfer,operation='probe',connection=dict(profile,fingerprint='errada')))
                assert worker.run(dict(transfer,operation='upload',password=None))['verified']
                Path('Backups/sample.tribo').unlink()
                restored=worker.run(dict(transfer,operation='remote-restore'))
                assert (Path(restored['folder'])/'Music/a').read_text()=='arquivo'
                Path('server/sample.tribo').write_bytes(b'alterado')
                with self.assertRaisesRegex(ValueError,'SHA-256'):
                    worker.run(dict(transfer,operation='remote-verify',password=None))
            finally:
                os.umask(prior)

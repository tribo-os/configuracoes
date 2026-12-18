import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from servidor.painel import core, keys


class GitHub(unittest.TestCase):
    def test_link(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'test.db'
            engine = create_engine('sqlite:///'+str(path))
            with patch.multiple(core, DB=path, engine=engine, _ready=False):
                app = FastAPI()
                app.include_router(keys.router)
                app.dependency_overrides[core.account] = lambda:'demo'
                client = TestClient(app)
                identity = client.post('/keys/ssh', json=dict(name='demo',password='temporary-test-only')).json()
                payload = dict(login='demo',token='fake_test_token',key=identity['id'])
                user = dict(login='demo')
                key = dict(id=42,key=identity['metadata']['public'])
                with patch.object(keys.github,'request',side_effect=[dict(login='other'),user,[],key,user,[key],user,None]) as remote:
                    self.assertEqual(client.post('/keys/github',json=payload).status_code,409)
                    profile = client.post('/keys/github',json=payload).json()
                    self.assertEqual(profile['metadata']['managed'],'yes')
                    self.assertNotIn(payload['token'],client.get('/keys').text)
                    self.assertEqual(client.post('/keys/github',json=payload).json(),profile)
                    del payload['key']
                    response=client.post('/keys/github/'+profile['id']+'/revoke',json=payload)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(remote.call_args.args[1:],('/user/keys/42','DELETE'))
                    self.assertEqual(len(client.get('/keys').json()),1)
            engine.dispose()

    def test_ssh_local(self):
        import io
        import socket
        import threading
        import paramiko
        from fastapi import HTTPException
        from servidor.painel import keys_crypto, keys_schema, keys_github
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        payload = keys_schema.SSHKey(name='test',password='temporary-test-only')
        encrypted, metadata = keys_crypto.ssh(payload)
        host = paramiko.Ed25519Key.from_private_key(io.StringIO(
            keys_crypto.protected(Ed25519PrivateKey.generate(),payload.password,keys_crypto.pem.PrivateFormat.OpenSSH).decode()),
            password=payload.password.get_secret_value())
        authenticated = []

        class Server(paramiko.ServerInterface):
            def check_auth_publickey(self, username, key):
                authenticated.append(username)
                if key.get_base64() == metadata['public'].split()[1]:
                    return paramiko.AUTH_SUCCESSFUL
                return paramiko.AUTH_FAILED

            def check_channel_request(self, kind, chanid):
                return paramiko.OPEN_SUCCEEDED

            def check_channel_shell_request(self, channel):
                channel.send_stderr(b"Hi demo! You've successfully authenticated")
                return True

        def run(pin, name):
            client, server = socket.socketpair()
            def serve():
                with paramiko.Transport(server) as remote:
                    remote.add_server_key(host)
                    remote.start_server(server=Server())
                    channel = remote.accept(4)
                    if channel:
                        channel.settimeout(3)
                        channel.recv(1)
            thread=threading.Thread(target=serve)
            thread.start()
            try:
                with patch.object(keys_github,'ED25519',pin),patch.object(socket,'create_connection',return_value=client):
                    return keys_github.verify_ssh(encrypted,payload.algorithm,payload.password,name)
            finally:
                thread.join(5)
        with self.assertRaises(HTTPException) as reject:
            run('wrong','demo')
        self.assertEqual(reject.exception.status_code,502)
        self.assertEqual(authenticated,[])
        self.assertEqual(run(host.fingerprint,'demo'),'demo')
        with self.assertRaises(HTTPException) as mismatch:
            run(host.fingerprint,'another')
        self.assertEqual(mismatch.exception.status_code,409)

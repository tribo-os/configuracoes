import ssl
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from sqlalchemy import create_engine
from fastapi import HTTPException
from servidor.painel import core,keys,darknode as node


class LocalNode(IsolatedAsyncioTestCase):
    async def test_tls(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'test.sqlite'
            engine=create_engine('sqlite:///'+str(path))
            core.Base.metadata.create_all(engine)
            with patch.object(core,'engine',engine),patch.object(core,'DB',path),patch.object(core,'_ready',True):
                try:
                    await self.exercise()
                finally:
                    await node.stop('ana')
                    engine.dispose()

    async def exercise(self):
        user='ana'
        domain=(await node.identity(user)).domain
        self.assertEqual(domain,(await node.identity(user)).domain)
        password=secrets.token_hex(24)
        data=dict(password=password,org='Tribo',country='BR',algorithm='ECDSA P-256',digest='SHA-256')
        root=keys.authority(keys.Authority(**data,name='Raiz',years=5,depth=1),user)
        sub=keys.authority(keys.Authority(**data,name='Intermediária',years=2,depth=0,
            issuer=root.id,issuer_password=password),user)
        def issue(name):
            leaf=keys.certificate(keys.Issue(**data,name=name,san=name,use='Site TLS',days=90,
                issuer=sub.id,issuer_password=password),user)
            return node.Start(certificate=leaf.id,password=password)
        payload=issue(domain)
        for invalid in [issue('outro.test'),node.Start(certificate=payload.certificate,password=secrets.token_hex(12))]:
            with self.assertRaises(HTTPException):
                await node.start(invalid,user)
            self.assertIsNone((await node.status(user)).port)
        good=await node.start(payload,user)
        self.assertEqual(good.protocol,'TLSv1.3')
        self.assertIsNone((await node.status('bia')).port)
        with self.assertRaises(ssl.SSLCertVerificationError):
            await node.probe(domain,good.port,ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
        self.assertEqual((await node.stop(user)).domain,domain)
        self.assertIsNone((await node.status(user)).port)

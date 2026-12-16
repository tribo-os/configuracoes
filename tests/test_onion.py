import asyncio
import os
from pathlib import Path
import secrets
import shutil
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase,skipUnless
from cryptography.exceptions import InvalidTag
from servidor.painel.onion_service import Onion
from servidor.painel import onion_transfer as transfer


@skipUnless(os.getuid()!=0 and shutil.which('tor'),'Requer Tor e conta de teste comum')
class Service(IsolatedAsyncioTestCase):
    async def test_transfer(self):
        with TemporaryDirectory() as tmp:
            original=Onion(Path(tmp)/'source')
            target=Onion(Path(tmp)/'target')
            try:
                await original.start(offline=True)
                address=original.hostname
                reader,writer=await asyncio.open_unix_connection(str(original.sock))
                writer.write(b'GET / HTTP/1.1\r\n\r\n')
                self.assertIn(b'DarkNode',await reader.read())
                writer.close()
                await original.stop()
                await original.start(offline=True)
                self.assertEqual(original.hostname,address)
                await original.stop()
                password=secrets.token_hex(24)
                package=await asyncio.to_thread(transfer.export,original,password)
                with self.assertRaises(InvalidTag):
                    await asyncio.to_thread(transfer.restore,target,'incorreta',package)
                self.assertFalse(target.identity.exists())
                await asyncio.to_thread(transfer.restore,target,password,package)
                await target.start(offline=True)
                self.assertEqual(address,target.hostname)
                with self.assertRaises(ValueError):
                    transfer.restore(target,password,package)
            finally:
                await original.stop()
                await target.stop()

    async def test_startup(self):
        from unittest.mock import patch
        from fastapi import FastAPI
        from servidor.painel import onion
        with TemporaryDirectory() as tmp:
            service=Onion(Path(tmp)/'boot')
            start=service.start
            with patch.object(onion,'instances',{'main':service}),patch.object(onion,'config',return_value={'instances':{'main':{'auto':True}}}),patch.object(service,'start',lambda:start(offline=True)):
                app=FastAPI()
                app.include_router(onion.router)
                async with app.router.lifespan_context(app):
                    self.assertTrue(service.active)
                    name=service.hostname
                self.assertFalse(service.active)
                async with app.router.lifespan_context(app):
                    self.assertTrue(service.active)
                    self.assertEqual(name,service.hostname)

import sys
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, patch
from servidor.painel import desktop, security_native as native


class PolicySync(IsolatedAsyncioTestCase):
    async def test_account_scoped_invalidation(self):
        pc, remote, other = AsyncMock(), AsyncMock(), AsyncMock()
        windows = SimpleNamespace(generation=lambda user:user, kiosk={'a':pc},
                                  peers={'a':{remote},'b':{other}})
        with patch.dict(sys.modules, tribo_windows=windows):
            await desktop.notify_policy('a')
        for target in [pc, remote]:
            target.send_json.assert_awaited_once_with({'op':'panel-policy'})
        other.send_json.assert_not_awaited()


class Integrity(TestCase):
    def test_ram(self):
        self.assertTrue(native.memory_sample())

    def test_degraded_pool(self):
        drives = SimpleNamespace(stdout='ada0')
        pool = SimpleNamespace(stdout='data\tDEGRADED\n',returncode=0)
        smart = SimpleNamespace(stdout=': PASSED',returncode=0)
        with patch.object(native.sys,'platform','freebsd'),patch.object(native,'run',side_effect=[drives,pool,smart]):
            report = native.verify('disk')
        self.assertEqual(report.state,'Revisar')
        self.assertIn('DEGRADED',report.detail)

class PrivacyAPI(TestCase):
    def test_reset_persists_for_offline_clients(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from servidor.painel.core import account
        app = FastAPI()
        app.include_router(desktop.router)
        app.dependency_overrides[account] = lambda:'user'
        rows = {}
        def save(user,key,value):
            rows[(user,key)] = value
        def load(user,key,default):
            return rows.get((user,key),default)
        with patch.object(desktop,'write',save), patch.object(desktop,'read',load), patch.object(desktop,'audit'), patch.object(desktop,'notify_policy',new=AsyncMock()) as notify:
            with TestClient(app) as client:
                first = client.post('/privacy/clear').json()['history_revision']
                self.assertTrue(first)
                self.assertEqual(client.get('/privacy').json()['history_revision'],first)
                self.assertEqual(client.put('/privacy',json={'usage':False}).status_code,200)
                state=client.get('/privacy').json()
                self.assertFalse(state['usage'])
                self.assertNotEqual(first,state['history_revision'])
                self.assertEqual(notify.await_count,2)

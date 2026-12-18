from types import SimpleNamespace
from unittest import TestCase, mock
from fastapi import HTTPException
from servidor.painel import profiles, power, backup_schema, backup_worker


class SystemTests(TestCase):
    def test_idle(self):
        self.assertFalse(power.parse_idle('timeout: 0\nDPMS is Enabled').always_on)
        self.assertFalse(power.parse_idle('timeout: 0').always_on)
        self.assertTrue(power.parse_idle('timeout: 0\nServer does not have the DPMS Extension').always_on)
        with self.assertRaises(HTTPException):
            power.parse_idle('')

    def test_restore_screen(self):
        request=SimpleNamespace(url=SimpleNamespace(scheme='http'),client=SimpleNamespace(host='127.0.0.1'))
        controls=mock.Mock()
        controls.user.return_value.pw_name='alice'
        controls.run.side_effect=['timeout: 600\nDPMS is Enabled','','','timeout: 0\nDPMS is Disabled']
        with mock.patch.dict('sys.modules',tribo_controls=controls), mock.patch.object(power,'audit'):
            self.assertTrue(power.keep_awake('alice',request).always_on)
            self.assertEqual([call.args[1:] for call in controls.run.call_args_list],
                             [('q',),('s','off'),('-dpms',),('q',)])
            request.url.scheme='https'
            with self.assertRaises(HTTPException):
                power.keep_awake('alice',request)
            self.assertEqual(controls.run.call_count,4)

    def test_stale(self):
        old=profiles.Startup(items=[dict(id='a'),dict(id='b')])
        with mock.patch.multiple(profiles, catalog=lambda req:{},read=lambda *args:old.model_dump(),
                                 write=mock.DEFAULT,audit=mock.DEFAULT):
            one=profiles.Startup(items=[dict(id='a')])
            self.assertEqual(profiles.configure('alice',None,one).items,one.items)
            one.items[0].delay=3
            with self.assertRaises(HTTPException):
                profiles.configure('alice',None,one)

    def test_backup_selection(self):
        plan=backup_schema.Plan(folders=sorted(backup_worker.FOLDERS))
        self.assertEqual(len(plan.folders),9)

    def test_display_name(self):
        auth=dict(target='alice',admin_user='admin',administrator='test')
        with self.assertRaises(ValueError):
            profiles.DisplayName(**auth,name='a:b')
        name=profiles.DisplayName(**auth,name='Ana')
        request=SimpleNamespace(url=SimpleNamespace(scheme='http'),client=SimpleNamespace(host='127.0.0.1'))
        system=mock.Mock(user_lock=mock.MagicMock())
        system.accounts.return_value={'users':[dict(user='alice',name='Ana',admin=False)]}
        with mock.patch.dict('sys.modules',system_settings=system),mock.patch.object(profiles,'audit'),\
             mock.patch.object(profiles.pwd,'getpwnam',return_value=SimpleNamespace(pw_gecos='A,room,phone')),\
             mock.patch.object(profiles.subprocess,'run') as run:
            system.authenticate.return_value=False
            with self.assertRaises(HTTPException):
                profiles.change_name('alice',request,name)
            run.assert_not_called()
            system.authenticate.return_value=True
            profiles.change_name('alice',request,name)
            self.assertEqual(run.call_args.args[0][-1],'Ana,room,phone')

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from servidor.painel import pf_guard as g
from servidor.painel.firewall import compile_pf
from servidor.painel.security import Draft, Rule


class Firewall(unittest.TestCase):
    def test_rules(self):
        data=dict(name='site',dir='Entrada',policy='Bloquear',scope='Rede local',
                  enabled=True,port='65431,65433-65435',proto='TCP + UDP')
        rules={'one':Rule(**data),'two':Rule(**dict(data,dir='Saída',scope='192.168.15.6')),
               'off':Rule(**dict(data,enabled=False,port='3333'))}
        text=compile_pf(Draft(version=0,rules=rules,services={}),['re0'])
        self.assertIn('from { (re0:network) } to (self)',text)
        self.assertIn('from (self) to 192.168.15.6/32',text)
        self.assertNotIn('3333',text)
        self.assertIn('65433:65435',text)
        self.assertLess(text.index('8445'),text.index('block drop'))

    def exercise(self,signal,health):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            with patch.multiple(g,RUN=path,HASH=path/'hash',RC=path/'rc',RULES=path/'conf'),                  patch.object(g,'snapshot',return_value='old'),patch.object(g,'pf',return_value='Status: Enabled'),                  patch.object(g,'healthy',side_effect=health):
                (path/'test').write_text(signal)
                g.supervise(dict(token='test',owner='alice',version=9,rules='new'))
                return g.state()['phase'],g.RULES.read_text()

    def test_lost_access_even_with_confirmation(self):
        self.assertEqual(self.exercise('confirm',[True,False]),('reverted','old'))

    def test_confirm(self):
        self.assertEqual(self.exercise('confirm',[True,True]),('confirmed','new'))

    def test_cancel(self):
        self.assertEqual(self.exercise('rollback',[True,True]),('reverted','old'))

from unittest import TestCase
from servidor.painel.desktop import required_access,MUSIC
from fastapi import HTTPException

class Permissions(TestCase):
    def test_resources(self):
        self.assertEqual(required_access('saci','GET','musica/audio'),(MUSIC,{'api','files'}))
        self.assertEqual(required_access('saci','POST','musica/criacoes'),(MUSIC,{'api','files','network','write'}))
        self.assertEqual(required_access('saci','GET','pastas'),('saci',{'api','files'}))
        for path,query,body in [('remotos','',''),('item','path=%40remote%2Fa',''),('edit','',br'{"path":"\u0040remote/a"}')]:
            self.assertIn('network',required_access('saci','POST',path,query,body)[1])
        with self.assertRaises(HTTPException):
            required_access('saci','GET','musica/../item')

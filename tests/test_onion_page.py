from unittest import IsolatedAsyncioTestCase, mock
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import HTTPException
from servidor.painel import onion
from servidor.painel.onion_service import CSP, PAGE, welcome
from servidor.painel.onion_page import static_page
from servidor.painel.node_nginx import CONFIG


class Page(IsolatedAsyncioTestCase):
    def test_policy(self):
        self.assertIn(CSP, CONFIG)
        for bad in ['<script>1</script>', '<h1 onclick="f()">x</h1>', '<meta http-equiv="refresh">','<p>', '<img src="/">']:
            with self.assertRaises(HTTPException):
                static_page(bad)
        self.assertIn(b'&lt;script&gt;',static_page('<p>&lt;script&gt;</p>'))

    async def test_response(self):
        reader=mock.AsyncMock()
        reader.readuntil.return_value=b'GET / HTTP/1.1\r\n\r\n'
        writer=mock.Mock(drain=mock.AsyncMock())
        await welcome(reader,writer,static_page('<p>Teste!</p>'))
        response=writer.write.call_args.args[0]
        self.assertIn(CSP.encode(),response)
        self.assertIn(b'<p>Teste!</p>',response)

    async def test_persistence(self):
        db={'owner':'local','instances':{'a':dict(auto=False,name='Alpha',container=False),
                                         'b':dict(auto=False,name='Beta',container=True)}}
        request=mock.Mock()
        payload=onion.Destination(administrator='placeholder',html='<p>Teste!</p>')
        with TemporaryDirectory() as root, mock.patch.multiple(onion,base=Path(root),instances={},
                config=lambda:db,local_admin=mock.DEFAULT,audit=mock.DEFAULT,write=mock.DEFAULT):
            state=await onion.set_destination('a',payload,request,'local')
            self.assertNotIn('html',state['instances'][0])
            onion.instances.clear()
            self.assertIn(b'Teste!',onion.lookup('local','a')[2].page)
            self.assertEqual(onion.lookup('local','b')[2].page,PAGE)
            await onion.set_destination('b',payload,request,'local')
            self.assertIn(b'Teste!',onion.lookup('local','b')[2].web.page)
            with self.assertRaises(HTTPException):
                await onion.destination('a','other')
            db['instances']['a']['auto']=True
            with self.assertRaises(HTTPException):
                await onion.set_destination('a',payload,request,'local')

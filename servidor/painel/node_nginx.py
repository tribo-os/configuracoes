"""Servidor de uma instância. O container recebe só a página e o socket de entrega."""
import asyncio
import os
import shutil
from .onion_service import PAGE

IMAGE='nginx@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce'
CONFIG="""worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr;
events {}
http {
 access_log off;
 server_tokens off;
 client_body_temp_path /tmp/body;
 proxy_temp_path /tmp/proxy;
 fastcgi_temp_path /tmp/fastcgi;
 uwsgi_temp_path /tmp/uwsgi;
 scgi_temp_path /tmp/scgi;
 server {
  listen unix:/run/site/site.sock;
  root /www;
  default_type text/html;
  location = / { try_files /index.html =404; }
  location / { return 404; }
 }
}
"""


def docker():
    return shutil.which('docker',path='/usr/bin:/usr/local/bin')


async def command(*args):
    proc=await asyncio.create_subprocess_exec(docker(),*args,stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,env={'PATH':'/usr/bin:/usr/local/bin:/bin'})
    try:
        out,_=await asyncio.wait_for(proc.communicate(),90)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    if proc.returncode:
        raise RuntimeError('Docker indisponível ou imagem ausente.')
    return out.decode().strip()


class Nginx:
    def __init__(self,root):
        self.root=root
        self.sock=root/'run'/'site.sock'
        self.cid=None

    async def start(self):
        www=self.root/'www'
        www.mkdir(parents=True,exist_ok=True)
        self.sock.parent.mkdir(exist_ok=True)
        (www/'nginx.conf').write_text(CONFIG)
        if not (www/'index.html').exists():
            (www/'index.html').write_bytes(PAGE)
        uid=os.getuid() or 65534
        if not os.getuid():
            os.chown(self.sock.parent,uid,uid)
        for path in (www/'nginx.conf',www/'index.html'):
            path.chmod(0o644)
        www.chmod(0o755)
        self.cid=await command('run','-d','--rm','--network','none','--read-only',
            '--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit','32','--memory','64m',
            '--user',f'{uid}:{uid}','--tmpfs','/tmp:rw,nosuid,nodev,size=8m',
            '-v',f'{www}:/www:ro','-v',f'{self.sock.parent}:/run/site:rw',
            '--entrypoint','nginx',IMAGE,'-c','/www/nginx.conf','-g','daemon off;')
        for _ in range(60):
            if self.sock.is_socket():
                try:
                    reader,writer=await asyncio.open_unix_connection(str(self.sock))
                    writer.write(b'GET / HTTP/1.0\r\n\r\n')
                    response=await asyncio.wait_for(reader.readline(),3)
                    writer.close()
                    if b' 200 ' in response:
                        return
                except ConnectionRefusedError:
                    pass
            await asyncio.sleep(.1)
        raise RuntimeError('Nginx não respondeu.')

    async def stop(self):
        if self.cid:
            try:
                await command('stop','-t','3',self.cid)
            finally:
                self.cid=None

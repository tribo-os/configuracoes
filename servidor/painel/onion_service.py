"""Serviço público restrito a uma página de teste. Socket privado, sem proxy para o desktop."""
import asyncio
import os
from pathlib import Path
import pwd
import re
import shutil
import stat

PAGE='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Tribo · DarkNode</title><body style="background:#101924;color:#eef6ff;font:22px system-ui;padding:12vw"><small style="color:#65e6bc">TRIBO OS</small><h1>DarkNode</h1><p>Conexão estabelecida pela rede Tor.</p></body></html>'.encode()


async def welcome(reader,writer):
    try:
        async with asyncio.timeout(5):
            request=await reader.readuntil(b'\r\n\r\n')
            ok=request.split(b'\r\n',1)[0] in (b'GET / HTTP/1.1',b'GET / HTTP/1.0')
            code='200 OK' if ok else '404 Not Found'
            body=PAGE if ok else b''
            writer.write((f'HTTP/1.1 {code}\r\nContent-Type: text/html; charset=utf-8\r\n'
                "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'\r\n"
                f'Content-Length: {len(body)}\r\nConnection: close\r\n\r\n').encode()+body)
            await writer.drain()
    except (OSError,TimeoutError,asyncio.IncompleteReadError,asyncio.LimitOverrunError):
        pass
    finally:
        writer.close()


class Onion:
    def __init__(self,folder,web=None):
        self.web=web
        self.base=Path(folder)
        self.identity=self.base/'identity'
        self.sock=web.sock if web else self.base/'site.sock'
        self.process=None
        self.site=None
        self.progress=0
        self.log=None

    @property
    def hostname(self):
        file=self.identity/'hostname'
        if not file.exists():
            return ''
        value=file.read_text().strip()
        if not re.fullmatch('[a-z2-7]{56}\\.onion',value):
            raise ValueError('Domínio inválido')
        return value

    @property
    def active(self):
        return self.process is not None and self.process.returncode is None

    async def logs(self):
        async for line in self.process.stdout:
            match=re.search(rb'Bootstrapped (\d+)%',line)
            if match:
                self.progress=int(match[1])

    async def start(self,offline=False):
        if self.active:
            return
        await self.stop()
        binary=shutil.which('tor',path='/usr/local/bin:/usr/bin')
        if not binary:
            raise FileNotFoundError('Tor')
        options={}
        if os.geteuid()==0:
            account=pwd.getpwnam('_tor')
            options=dict(user=account.pw_uid,group=account.pw_gid,extra_groups=[])
        self.base.mkdir(mode=0o700,exist_ok=True)
        if self.base.is_symlink() or self.base.resolve()!=self.base:
            raise ValueError()
        if options:
            os.chown(self.base,options['user'],options['group'])
        if self.sock.exists() and stat.S_ISSOCK(self.sock.lstat().st_mode):
            self.sock.unlink()
        try:
            if self.web:
                await self.web.start()
            else:
                self.site=await asyncio.start_unix_server(welcome,path=str(self.sock),limit=8192)
            if options and not self.web:
                os.chown(self.sock,options['user'],options['group'],follow_symlinks=False)
            self.progress=0
            self.process=await asyncio.create_subprocess_exec(binary,'-f','-',
                '--DataDirectory',str(self.base/'data'),'--SocksPort','0',
                '--HiddenServiceDir',str(self.identity),'--HiddenServicePort','80 unix:'+str(self.sock),
                '--DisableNetwork',str(int(offline)),'--Log','notice stdout',
                '--__OwningControllerProcess',str(os.getpid()),
                stdin=asyncio.subprocess.DEVNULL,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT,
                env={'PATH':'/usr/local/bin:/usr/bin:/bin'},**options)
            self.log=asyncio.create_task(self.logs())
            for _ in range(100):
                await asyncio.sleep(.1)
                if not self.active:
                    break
                if self.hostname:
                    return
            raise RuntimeError('Tor não inicializou')
        except BaseException:
            await self.stop()
            raise

    async def stop(self):
        if self.active:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(),8)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()
        if self.log:
            await self.log
        if self.site:
            self.site.close()
            await self.site.wait_closed()
        if self.web:
            await self.web.stop()
        self.progress=0

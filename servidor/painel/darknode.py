"""Nó HTTPS local do Tribo. Sem publicação, resolução externa ou confiança global."""
import asyncio
import hashlib
import ssl
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr
from .core import User, audit, db, read, write
from .keys import find

router=APIRouter(prefix='/darknode',tags=['DarkNode local'])
running={}
lock=asyncio.Lock()


class Start(BaseModel):
    certificate:str=Field(pattern=r'^[a-f0-9]{32}$')
    password:SecretStr=Field(min_length=12,max_length=256)


class Status(BaseModel):
    domain:str=''
    port:int|None=None
    fingerprint:str=''
    certificate:str=''
    protocol:str=''


@router.get('',summary='Consultar identidade e estado do nó local da conta')
async def status(user:User)->Status:
    if user in running:
        return running[user][1]
    return Status(domain=read(user,'darknode.domain',''))


@router.post('/identity',summary='Reservar nome de teste persistente antes da emissão')
async def identity(user:User)->Status:
    async with lock:
        domain=read(user,'darknode.domain','')
        if not domain:
            domain=uuid.uuid4().hex+'.darknode.test'
            write(user,'darknode.domain',domain)
            audit(user,'darknode.identity',domain)
        return await status(user)


def contexts(user,domain,payload):
    with db() as session:
        leaf=find(session,user,payload.certificate,'certificate')
        public=leaf.info['public']
        chain=leaf.info['chain']
        secret=leaf.secret
    root=chain[chain.rindex('-----BEGIN CERTIFICATE-----'):]
    client=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.hostname_checks_common_name=False
    client.load_verify_locations(cadata=root)
    server=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.minimum_version=ssl.TLSVersion.TLSv1_3
    with tempfile.TemporaryDirectory() as folder:
        bundle=Path(folder)/'bundle.pem'
        bundle.write_bytes((public+chain).encode()+secret)
        server.load_cert_chain(bundle,password=payload.password.get_secret_value())
    return server,client


async def respond(reader,writer):
    try:
        async with asyncio.timeout(3):
            request=await reader.readuntil(b'\r\n\r\n')
            if request.split(b'\r\n',1)[0]==b'GET /health HTTP/1.1':
                writer.write(b'HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: 11\r\n\r\n{"ok":true}')
                await writer.drain()
    except (TimeoutError,ConnectionError,asyncio.IncompleteReadError,asyncio.LimitOverrunError):
        pass
    finally:
        writer.close()


async def probe(domain,port,context):
    async with asyncio.timeout(5):
        reader,writer=await asyncio.open_connection('127.0.0.1',port,ssl=context,server_hostname=domain)
        try:
            tls=writer.get_extra_info('ssl_object')
            writer.write(f'GET /health HTTP/1.1\r\nHost: {domain}\r\n\r\n'.encode())
            await writer.drain()
            if not (await reader.read()).endswith(b'\r\n\r\n{"ok":true}'):
                raise ValueError()
            return tls.version(),hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()
        finally:
            writer.close()


@router.post('/start',summary='Iniciar nó em loopback e validar nome e cadeia TLS')
async def start(payload:Start,user:User)->Status:
    async with lock:
        domain=read(user,'darknode.domain','')
        if not domain or user in running:
            raise HTTPException(409,'Crie a identidade ou pare o nó atual.')
        listener=None
        try:
            server,client=await asyncio.to_thread(contexts,user,domain,payload)
            listener=await asyncio.start_server(respond,'127.0.0.1',0,ssl=server,ssl_handshake_timeout=3,limit=4096)
            port=listener.sockets[0].getsockname()[1]
            protocol,fingerprint=await probe(domain,port,client)
            result=Status(domain=domain,port=port,certificate=payload.certificate,
                          protocol=protocol,fingerprint=fingerprint)
            audit(user,'darknode.start',fingerprint)
            running[user]=(listener,result)
            return result
        except (ValueError,OSError,TimeoutError,KeyError) as exc:
            raise HTTPException(422,'Confira senha, cadeia, validade e nome DNS do certificado.') from exc
        finally:
            if listener and user not in running:
                listener.close()
                await listener.wait_closed()


@router.post('/stop',summary='Encerrar o nó e preservar a identidade da conta')
async def stop(user:User)->Status:
    async with lock:
        if user in running:
            listener,_=running.pop(user)
            listener.close()
            await listener.wait_closed()
            audit(user,'darknode.stop')
        return await status(user)

"""Um serviço Tor por computador. A publicação exige confirmação local."""
import asyncio
import logging
import shutil
from pathlib import Path
from uuid import uuid4
from .node_nginx import Nginx,docker
from cryptography.exceptions import InvalidTag
from fastapi import APIRouter,HTTPException,Request
from pydantic import Field,SecretStr
from .security_native import PKG
from .core import User,read,write,audit
from .keys_access import local_admin
from .keys_schema import Confirmation
from .onion_service import Onion
from . import onion_transfer as transfer

router=APIRouter(prefix='/darknode/tor',tags=['DarkNode · Tor'])
base=Path('/var/db')
instances={}

class Create(Confirmation):
    name:str=Field(min_length=1,max_length=48,pattern=r'^[\w][\w .-]*$')
    container:bool=False

lock=asyncio.Lock()
key='darknode.tor'
installation={'busy':False,'lines':[]}


class Migration(Confirmation):
    password:SecretStr=Field(min_length=16,max_length=256)


class Import(Migration):
    package:SecretStr=Field(min_length=100,max_length=512)


def config():
    return read('@system',key,{})


def owned(user):
    if config().get('owner',user)!=user:
        raise HTTPException(403,'O serviço pertence a outra conta.')


def registry():
    record=config()
    if 'instances' not in record:
        record['instances']={}
        if (base/'tribo-onion'/'identity'/'hostname').is_file():
            record['instances']['main']=dict(name='Principal',auto=record.get('auto',False),container=False)
    return record


def instance(ident,item):
    if ident not in instances:
        folder='tribo-onion' if ident=='main' else 'tribo-onion-'+ident
        web=Nginx(base/('tribo-web-'+ident)) if item['container'] else None
        instances[ident]=Onion(base/folder,web)
    return instances[ident]


@router.get('',summary='Listar instâncias, identidades públicas e progresso')
async def state(user:User):
    record=registry()
    if record.get('owner',user)!=user:
        return {'other':True}
    rows=[]
    for ident,item in record['instances'].items():
        service=instance(ident,item)
        rows.append(dict(**item,ref=ident,domain=service.hostname,active=service.active,progress=service.progress))
    return dict(instances=rows,installation=installation,docker=bool(docker()),
                installed=bool(shutil.which('tor',path='/usr/local/bin:/usr/bin')))


@router.post('/install',summary='Instalar o pacote Tor pelo gerenciador do FreeBSD')
async def install(payload:Confirmation,request:Request,user:User):
    local_admin(request,user,payload)
    async with lock:
        owned(user)
        if not Path(PKG).is_file():
            raise HTTPException(503,'Gerenciador de pacotes indisponível.')
        installation.update(busy=True,lines=['Solicitando o pacote Tor'])
        try:
            process=await asyncio.create_subprocess_exec(PKG,'install','-Uy','tor',
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
            async for line in process.stdout:
                installation['lines']=(installation['lines']+[line.decode(errors='replace').strip()[:250]])[-8:]
            if await process.wait():
                raise HTTPException(503,'Falha ao instalar Tor. Consulte o log.')
            audit(user,key,'Tor instalado')
        finally:
            installation['busy']=False
        return await state(user)


async def boot():
    for ident,item in registry()['instances'].items():
        if item['auto']:
            try:
                await instance(ident,item).start()
            except Exception:
                logging.exception('DarkNode indisponível na inicialização')


async def shutdown():
    await asyncio.gather(*(service.stop() for service in instances.values()),return_exceptions=True)


router.add_event_handler('startup',boot)
router.add_event_handler('shutdown',shutdown)


async def provision(user,name,container,package=None):
    owned(user)
    record=registry()
    rows=record['instances']
    if any(x['name'].casefold()==name.casefold() for x in rows.values()):
        raise HTTPException(409,'Escolha outro nome.')
    if container and not docker():
        raise HTTPException(409,'Docker indisponível.')
    ident=uuid4().hex[:16]
    item=dict(name=name,auto=False,container=container)
    service=instance(ident,item)
    try:
        if package:
            restored=await asyncio.to_thread(transfer.restore,service,*package)
            if any(instance(i,x).hostname==restored for i,x in rows.items()):
                raise HTTPException(409,'Este endereço já está cadastrado.')
        else:
            await service.start(offline=True)
            await service.stop()
        rows[ident]=item
        record['owner']=user
        write('@system',key,record)
    except (ValueError,InvalidTag) as exc:
        raise HTTPException(422,'Confira a senha e o pacote de migração.') from exc
    except (OSError,RuntimeError,KeyError) as exc:
        raise HTTPException(503,'Confira o Tor e o servidor selecionado.') from exc
    finally:
        if ident not in rows:
            instances.pop(ident,None)
            shutil.rmtree(service.base,ignore_errors=True)
    audit(user,key,'Identidade criada '+ident)
    return await state(user)


@router.post('/create',summary='Criar endereço sem publicar na rede')
async def create(payload:Create,request:Request,user:User):
    local_admin(request,user,payload)
    async with lock:
        return await provision(user,payload.name,payload.container)


@router.post('/import',summary='Migrar uma identidade cifrada para uma instância parada')
async def restore(payload:Import,request:Request,user:User):
    local_admin(request,user,payload)
    async with lock:
        return await provision(user,'Migrado '+uuid4().hex[:6],False,
            (payload.password.get_secret_value(),payload.package.get_secret_value().strip()))


def lookup(user,ident):
    owned(user)
    record=registry()
    item=record['instances'].get(ident)
    if not item:
        raise HTTPException(404,'Nó não encontrado.')
    return record,item,instance(ident,item)


@router.post('/{ident}/export',summary='Exportar a identidade cifrada de um nó parado')
async def export(ident:str,payload:Migration,request:Request,user:User):
    local_admin(request,user,payload)
    async with lock:
        _,item,service=lookup(user,ident)
        if service.active or item['auto']:
            raise HTTPException(409,'Pare o nó antes de exportar.')
        package=await asyncio.to_thread(transfer.export,service,payload.password.get_secret_value())
        audit(user,key,'Exportação cifrada '+ident)
        return {'package':package}


from typing import Literal


@router.post('/{ident}/{operation}',summary='Publicar ou parar uma instância e salvar a opção de inicialização')
async def switch(ident:str,operation:Literal['publish','stop'],payload:Confirmation,request:Request,user:User):
    local_admin(request,user,payload)
    async with lock:
        record,item,service=lookup(user,ident)
        enabled=operation=='publish'
        try:
            if enabled:
                await service.start()
            else:
                await service.stop()
            item['auto']=enabled
            write('@system',key,record)
        except Exception as exc:
            await service.stop()
            raise HTTPException(503,'Verifique o servidor da instância e o Tor.') from exc
        audit(user,key,operation+' '+ident)
        return await state(user)

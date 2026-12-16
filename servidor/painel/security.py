"""Authenticated security inventory and per-account PF drafts. No live PF mutations."""
import grp
import pwd
from ipaddress import ip_network
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import security_native as native
from .core import User, read, write, audit, audit_rows

router = APIRouter(prefix='/security', tags=['Segurança · Firewall e proteção'])
lock = Lock()
probe = Lock()
KEY = 'security.firewall.v1'
PROTECTED = {22, 8000, 8001, 8443, 8445, 8446}


class Service(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=90)
    proto: Literal['TCP', 'UDP', 'TCP + UDP']
    port: str = Field(max_length=90, pattern=r'^[0-9,-]+$')
    desc: str = Field(default='', max_length=180)

    @field_validator('port')
    @classmethod
    def validate_ranges(cls, value):
        for part in value.split(','):
            pair = part.split('-')
            if len(pair)>2 or not all(v and len(v)<=5 for v in pair):
                raise ValueError('Porta ou intervalo inválido.')
            if not 1 <= int(pair[0]) <= int(pair[-1]) <= 65535:
                raise ValueError('Porta fora dos limites.')
        return value


class Rule(Service):
    dir: Literal['Entrada', 'Saída']
    policy: Literal['Permitir', 'Bloquear']
    scope: str = Field(min_length=1, max_length=90)
    enabled: bool = Field(strict=True)
    service: str = Field(default='',max_length=40)

    @field_validator('scope')
    @classmethod
    def validate_scope(cls, value):
        if value in ('Rede local','Qualquer rede'):
            return value
        return str(ip_network(value, strict=True))

    @model_validator(mode='after')
    def preserve_management(self):
        if self.policy=='Bloquear' and self.proto!='UDP':
            for segment in self.port.split(','):
                pair=segment.split('-')
                if any(int(pair[0])<=p<=int(pair[-1]) for p in PROTECTED):
                    raise ValueError('As portas de administração estão protegidas.')
        return self


class Draft(BaseModel):
    version: int = Field(ge=0)
    services: dict[str, Service]
    rules: dict[str, Rule]


class Event(BaseModel):
    at: str
    event: str
    detail: str


class Scan(BaseModel):
    folder: Literal['Downloads','Documents','Pictures','Music','Videos']


def load(user):
    return Draft.model_validate(read(user,KEY,{
        'version':0,
        'services':{
            'ssh':dict(name='SSH',proto='TCP',port='22'),
            'web':dict(name='Desktop remoto',proto='TCP',port='8445,8446'),
            'mdns':dict(name='Bonjour',proto='UDP',port='5353'),
            'files':dict(name='Compartilhamento SMB',proto='TCP',port='445'),
        }, 'rules':{}}))


@router.get('/status', summary='Consultar estado local do PF, ClamAV e portas de serviços')
def status(user:User)->native.HostStatus:
    return native.status()


@router.get('/firewall', summary='Consultar o catálogo e regras em rascunho')
def drafts(user:User)->Draft:
    return load(user)


def change(user,version,kind,value=None,key=None):
    with lock:
        data=load(user)
        if version!=data.version:
            raise HTTPException(409,'Recarregue o painel. Outra janela alterou as regras.')
        items=data.services if kind=='service' else data.rules
        if key is not None and key not in items:
            raise HTTPException(404,'Registro não encontrado.')
        if value is None:
            removed=items.pop(key)
            detail='Removido · '+removed.name
        else:
            if len(items)>=256 and not key:
                raise HTTPException(409,'Limite de 256 registros atingido.')
            if kind=='service' and any(x.name.casefold()==value.name.casefold() for x in items.values()):
                raise HTTPException(409,'Serviço já cadastrado.')
            if kind=='rule' and value.service and value.service not in data.services:
                raise HTTPException(422,'Serviço inválido.')
            items[key or uuid4().hex]=value
            detail=f'{value.name} · {value.proto} {value.port}'
            if kind=='rule':
                detail+=f' · {value.dir} · {value.policy} · {value.scope}'
        data.version+=1
        write(user,KEY,data.model_dump())
        audit(user,'firewall.'+kind,detail)
        return data


@router.post('/firewall/services',summary='Cadastrar serviço sem iniciar processos')
def create_service(user:User,version:int,item:Service)->Draft:
    return change(user,version,'service',item)


@router.post('/firewall/rules',summary='Preparar regra de entrada ou saída')
def create_rule(user:User,version:int,item:Rule)->Draft:
    return change(user,version,'rule',item)


@router.put('/firewall/rules/{key}',summary='Editar uma regra em rascunho')
def update_rule(user:User,version:int,key:str,item:Rule)->Draft:
    return change(user,version,'rule',item,key)


@router.delete('/firewall/rules/{key}',summary='Remover uma regra em rascunho')
def delete_rule(user:User,version:int,key:str)->Draft:
    return change(user,version,'rule',None,key)


@router.get('/events',summary='Consultar auditoria da conta')
def events(user:User)->list[Event]:
    return [Event.model_validate(row) for row in audit_rows(user)]


def require_admin(user):
    try:
        wheel = grp.getgrnam('wheel')
        if user in wheel.gr_mem or wheel.gr_gid == pwd.getpwnam(user).pw_gid:
            return
    except KeyError:
        pass
    raise HTTPException(403, 'Verificação de sistema reservada a administradores.')


def perform(user,kind,fn,*args):
    if not probe.acquire(False):
        raise HTTPException(409,'Aguarde a verificação em andamento.')
    try:
        result=fn(*args)
        audit(user,'security.'+kind,result.state)
        write(user,'security.report.'+kind,result.model_dump())
        return result
    except HTTPException as exc:
        audit(user,'security.'+kind,'Falha · '+str(exc.status_code))
        raise
    finally:
        probe.release()


@router.post('/integrity/{kind}',summary='Verificar pacotes, avisos locais, discos ou memória')
def verify(user:User,kind:Literal['packages','audit','memory','disk'])->native.Result:
    if kind!='memory':
        require_admin(user)
    return perform(user,kind,native.verify,kind)


@router.post('/scan',summary='Verificar pasta do Workspace com ClamAV sem modificar arquivos')
def scan(user:User,item:Scan)->native.Result:
    return perform(user,'scan',native.scan,user,item.folder)


@router.get('/reports',summary='Ler o último resultado de cada verificação')
def reports(user:User)->dict[str,native.Result]:
    return {kind:row for kind in ('packages','audit','memory','disk','scan')
            if (row:=read(user,'security.report.'+kind,{}))}

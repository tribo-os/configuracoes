"""Aplicação transacional de regras PF no host."""
import grp
import json
from pathlib import Path
import pwd
import secrets
import socket
import subprocess
import sys
import threading
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import pf_guard as guard
from .core import User, audit
from .security import load, lock, PROTECTED

router=APIRouter(prefix='/security/firewall',tags=['Firewall PF'])


class Revision(BaseModel):
    version:int=Field(ge=0)


class Decision(BaseModel):
    token:str=Field(pattern='^[0-9a-f]{32}$')


class Result(BaseModel):
    phase:str
    token:str=''
    expires:int=0
    version:int=-1


def admin(user):
    wheel=grp.getgrnam('wheel')
    if user not in wheel.gr_mem and pwd.getpwnam(user).pw_gid!=wheel.gr_gid:
        raise HTTPException(403,'Somente administradores podem aplicar regras.')


def compile_pf(draft, interfaces):
    ports=', '.join(map(str,sorted(PROTECTED)))
    lines=[guard.MARK.rstrip(),'set skip on lo0',
           'pass in quick proto tcp to (self) port { '+ports+' } flags any no state',
           'pass out quick proto tcp from (self) port { '+ports+' } flags any no state']
    for rule in draft.rules.values():
        if not rule.enabled:
            continue
        direction='in' if rule.dir=='Entrada' else 'out'
        action='pass' if rule.policy=='Permitir' else 'block drop'
        proto={'TCP':'tcp','UDP':'udp','TCP + UDP':'{ tcp udp }'}[rule.proto]
        scope=rule.scope
        if scope=='Rede local':
            if not interfaces:
                raise HTTPException(409,'Nenhuma interface de rede disponível.')
            scope='{ '+' '.join('('+i+':network)' for i in interfaces)+' }'
        elif scope=='Qualquer rede':
            scope='any'
        src,dst=(scope,'(self)') if direction=='in' else ('(self)',scope)
        ranges=[]
        for item in rule.port.split(','):
            pair=list(map(int,item.split('-')))
            ranges.append(str(pair[0]) if pair[0]==pair[-1] else f'{pair[0]}:{pair[-1]}')
        ports=', '.join(ranges)
        lines.append(f'{action} {direction} quick proto {proto} from {src} to {dst} port {{ {ports} }}')
    return '\n'.join(lines+['pass all no state',''])


@router.get('/live',summary='Consultar teste de regras e prazo de confirmação')
def live(user:User)->Result:
    state=guard.state()
    if state.get('owner')!=user:
        return Result(phase='busy' if state['phase'] in ('checking','pending') else 'idle')
    return Result(**state)


def wait_for(job,process):
    process.wait()
    result=guard.state()
    if result.get('token')==job['token']:
        audit(job['owner'],'firewall.'+result['phase'],'Revisão '+str(job['version']))


@router.post('/apply',summary='Testar no PF por 60 segundos com reversão independente')
def apply(user:User, revision:Revision)->Result:
    admin(user)
    with lock:
        draft=load(user)
        if revision.version!=draft.version:
            raise HTTPException(409,'Recarregue o painel antes de testar.')
        if not sys.platform.startswith('freebsd'):
            raise HTTPException(503,'PF requer FreeBSD.')
        import re
        interfaces=[i for _,i in socket.if_nameindex() if re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,14}',i) and not i.startswith('lo')]
        job=dict(owner=user,token=secrets.token_hex(16),version=draft.version,rules=compile_pf(draft,interfaces))
        proc=subprocess.Popen([sys.executable,'-IB',str(Path(guard.__file__).resolve())],
            stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        proc.stdin.write(json.dumps(job).encode())
        proc.stdin.close()
        threading.Thread(target=wait_for,args=(job,proc),daemon=True).start()
        for _ in range(120):
            result=live(user)
            if result.token==job['token'] and result.phase!='checking':
                return result
            if proc.poll() is not None:
                break
            time.sleep(.05)
        raise HTTPException(409,'Verifique o estado do PF. Testes sem confirmação são revertidos.')


def decide(user,value,action):
    admin(user)
    with lock:
        current=live(user)
        if current.phase!='pending' or current.token!=value.token or current.expires<=time.time():
            raise HTTPException(409,'Teste encerrado. Atualize o painel.')
        if action=='confirm' and load(user).version!=current.version:
            raise HTTPException(409,'As regras mudaram. Reverta e teste novamente.')
        path=guard.RUN/current.token
        if path.exists():
            raise HTTPException(409,'Decisão já enviada.')
        guard.atomic(path,action)
    for _ in range(80):
        time.sleep(.05)
        result=live(user)
        if result.phase!='pending':
            return result
    return result


@router.post('/confirm',summary='Confirmar teste e gravar regras no boot do FreeBSD')
def confirm(user:User,value:Decision)->Result:
    return decide(user,value,'confirm')


@router.post('/rollback',summary='Restaurar política anterior imediatamente')
def rollback(user:User,value:Decision)->Result:
    return decide(user,value,'rollback')

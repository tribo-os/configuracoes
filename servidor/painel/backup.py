"""Backup manual local do Workspace. Nunca substitui os originais."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys
import threading
import uuid
from fastapi import APIRouter,HTTPException
from .core import User,read,write,audit
from .backup_schema import Plan,Password,Restore,Snapshot,Summary,Destination

router=APIRouter(prefix='/backup',tags=['Backups e restauração'])
lock=threading.Lock()

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def worker(user,operation,name,folders,password=None,digest=None):
    account=pwd.getpwnam(user)
    workspace=Path('/home')/user/'Workspace'
    if not account.pw_uid or workspace.resolve()!=workspace or not workspace.is_dir():
        raise HTTPException(409,'Workspace indisponível.')
    if password:
        password=password.get_secret_value()
    payload=dict(operation=operation,name=name,folders=folders,password=password,sha256=digest)
    try:
        result=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve().with_name('backup_worker.py'))],
            cwd=workspace,user=account.pw_uid,group=account.pw_gid,extra_groups=[],
            env={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':account.pw_dir,'LANG':'C.UTF-8'},
            input=json.dumps(payload).encode(),capture_output=True,timeout=1800,check=True)
        data=json.loads(result.stdout)
    except (ValueError,subprocess.SubprocessError,OSError) as exc:
        raise HTTPException(503,'Serviço de cópia indisponível. Confira a instalação e o espaço livre.') from exc
    if 'error' in data:
        raise HTTPException(422,data['error'])
    return data

@router.get('',summary='Consultar plano e histórico de cópias desta conta')
def summary(user:User)->Summary:
    return Summary(plan=read(user,'backup.plan',dict(folders=['Documents'])),
                   snapshots=read(user,'backup.snapshots',{}).get('items',[]))

@router.put('/plan',summary='Escolher pastas e proteção da próxima cópia manual')
def plan(payload:Plan,user:User)->Plan:
    write(user,'backup.plan',payload.model_dump())
    audit(user,'backup.plan','Plano local atualizado')
    return payload

def persist(user,items):
    write(user,'backup.snapshots',{'items':[x.model_dump() for x in items]})

def check_password(encrypted,password):
    if bool(password)!=encrypted:
        raise HTTPException(422,'Revise a senha e a opção de criptografia.')

@router.post('',summary='Criar cópia local manual em Workspace/Backups')
def create(payload:Password,user:User)->Snapshot:
    with lock:
        state=summary(user)
        check_password(state.plan.encrypted,payload.password)
        name=uuid.uuid4().hex+('.tribo' if state.plan.encrypted else '.zip')
        stats=worker(user,'create',name,state.plan.folders,payload.password)
        item=Snapshot(**state.plan.model_dump(),name=name,created=now(),**stats)
        persist(user,[item,*state.snapshots])
        audit(user,'backup.create',name)
        return item

def find(items,name):
    for item in items:
        if item.name==name:
            return item
    raise HTTPException(404,'Cópia não encontrada.')

@router.post('/{name}/verify',summary='Validar SHA-256 da cópia local')
def verify(name:str,user:User)->Snapshot:
    with lock:
        items=summary(user).snapshots
        item=find(items,name)
        worker(user,'verify',name,item.folders,digest=item.sha256)
        item.checked=now()
        persist(user,items)
        audit(user,'backup.verify',name)
        return item

@router.post('/{name}/restore',summary='Restaurar pastas selecionadas em nova pasta do Workspace')
def restore(name:str,payload:Restore,user:User)->Destination:
    with lock:
        item=find(summary(user).snapshots,name)
        check_password(item.encrypted,payload.password)
        if not set(payload.folders).issubset(item.folders):
            raise HTTPException(422,'Pasta ausente nesta cópia.')
        result=worker(user,'restore',name,payload.folders,payload.password,item.sha256)
        audit(user,'backup.restore',name)
        return Destination(**result)

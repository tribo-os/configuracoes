"""Operações do ClamAV no FreeBSD. A interface pode ser fechada durante um trabalho."""
from datetime import datetime, timezone
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import sys
from threading import Thread, Lock, Timer
import time
import tempfile
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .core import User, audit, read, write
from .security import require_admin, probe
from .security_native import CLAM, PKG

router=APIRouter(prefix='/security/clamav',tags=['Proteção · ClamAV'])
FRESH='/usr/local/bin/freshclam'
DATA=Path('/var/db/clamav')
WORKSPACE='@workspace'
KEY='clamav.last'
gate=Lock()
running=None
folders={'Documents','Downloads','Music','Videos','Pictures','Projects','Books','Desktop','Models3D'}


class Command(BaseModel):
    model_config=ConfigDict(extra='forbid')
    operation:Literal['install','update','scan']
    path:str=Field(default='',max_length=1024)

    @model_validator(mode='after')
    def check_path(self):
        if self.operation=='scan':
            if self.path==WORKSPACE:
                return self
            parts=self.path.split('/')
            if (parts[0] not in folders or any(not x or x.startswith('.') for x in parts)
                or not self.path.isprintable()):
                raise ValueError('Selecione um item do Workspace.')
        elif self.path:
            raise ValueError('Caminho não permitido.')
        return self


class Job(BaseModel):
    id:str
    operation:str
    path:str
    state:Literal['running','done','error','found','interrupted']='running'
    step:str='Aguardando'
    completed:int=0
    total:int
    lines:list[str]=Field(default_factory=list)
    detections:list[str]=Field(default_factory=list)
    started:str


class Status(BaseModel):
    installed:bool
    signatures:list[str]
    busy:bool
    job:Job|None
    scan:Job|None


def installed():
    return all(os.access(path,os.X_OK) for path in (CLAM,FRESH))


def signatures():
    return [f.name for f in DATA.glob('*') if f.suffix in ('.cvd','.cld') and f.is_file() and f.stat().st_size]


def ready():
    names={n.split('.')[0] for n in signatures()}
    return {'daily','main'}<=names


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def workspace_volumes(root):
    # Volumes ZFS criados pelo instalador sob a conta, nunca mídias externas.
    mounts=subprocess.run(['/sbin/mount','-p'],capture_output=True,text=True,
                          check=True,timeout=10).stdout.splitlines()
    result=[]
    for row in mounts:
        fields=row.split()
        if len(fields)<3 or fields[2]!='zfs':
            continue
        path=Path(fields[1])
        if path.parent!=root or path.name not in folders:
            continue
        if path.resolve()!=path or not path.is_dir():
            raise RuntimeError('Não foi possível validar um volume do Workspace.')
        result.append(path)
    return result


class Task:
    def __init__(self,user,item):
        self.user=user
        self.job=Job(id=uuid4().hex,operation=item.operation,path=item.path,
                     total={'install':5,'update':2,'scan':3}[item.operation],started=now())
        self.last=0

    def save(self):
        write(self.user,KEY,self.job.model_dump())
        self.last=time.monotonic()

    def line(self,text):
        safe=re.sub(r'[\x00-\x1f\x7f]',' ',text.strip())[:500]
        safe=re.sub(r'https?://[^ ]+', '[servidor]',safe)
        if not safe:return
        self.job.lines.append(time.strftime('%H:%M:%S')+'  '+safe)
        self.job.lines=self.job.lines[-240:]
        if time.monotonic()-self.last>.4:self.save()

    def stage(self,n,label):
        self.job.step=label
        self.job.completed=n
        self.line(label)
        self.save()

    def execute(self,args,identity=None,timeout=900,scan=False):
        kwargs={}
        if identity:
            if identity.pw_uid==0:raise RuntimeError('Conta de execução inválida.')
            kwargs=dict(user=identity.pw_uid,group=identity.pw_gid,extra_groups=[])
        env=dict(PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
                 HOME=identity.pw_dir if identity else '/root',LC_ALL='C.UTF-8')
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                cwd='/',stdin=subprocess.DEVNULL,env=env,text=True,errors='replace',**kwargs) as proc:
            timer=Timer(timeout,proc.kill)
            timer.start()
            try:
                for raw in proc.stdout:
                    text=raw.strip().replace('/home/'+self.user+'/Workspace/','')
                    if scan and text.endswith(' FOUND') and len(self.job.detections)<200:
                        self.job.detections.append(text[:1200])
                    self.line(text)
                code=proc.wait()
            finally:
                timer.cancel()
        if code and not (scan and code==1):
            raise RuntimeError(Path(args[0]).name+' terminou com código '+str(code)+'. Consulte o log.')
        return code

    def install(self):
        self.stage(0,'Conferindo espaço e dependências')
        if shutil.disk_usage('/var').free<1024**3:
            raise RuntimeError('Libere pelo menos 1 GiB antes da instalação.')
        self.execute([PKG,'rquery','-U','%n-%v','clamav'])
        self.stage(1,'Baixando ClamAV e dependências')
        self.execute([PKG,'fetch','-Uyd','clamav'])
        self.stage(2,'Instalando e validando o pacote')
        self.execute([PKG,'install','-Uy','clamav'])
        if not installed():raise RuntimeError('Instalação incompleta.')
        self.execute([CLAM,'--version'])
        self.update(3)

    def update(self,n=0):
        self.stage(n,'Atualizando assinaturas oficiais com FreshClam')
        if not installed():raise RuntimeError('Instale o ClamAV primeiro.')
        account=pwd.getpwnam('clamav')
        if not DATA.exists():
            DATA.mkdir(mode=0o755)
            os.chown(DATA,account.pw_uid,account.pw_gid)
        if DATA.is_symlink() or not DATA.is_dir():raise RuntimeError('Diretório de assinaturas inválido.')
        # Configuração própria para execução avulsa, sem depender do daemon clamd.
        with tempfile.NamedTemporaryFile(mode='w',dir='/var/run',prefix='tribo-freshclam-') as config:
            config.write('DatabaseDirectory /var/db/clamav\nDatabaseOwner clamav\nDatabaseMirror database.clamav.net\n')
            config.flush()
            os.fchmod(config.fileno(),0o644)
            self.execute([FRESH,'--stdout','--config-file='+config.name],account)
        self.stage(n+1,'Conferindo a base de assinaturas')
        if not ready():raise RuntimeError('Assinaturas incompletas. Tente atualizar novamente.')
        self.execute([CLAM,'--version'],account)

    def scan(self):
        self.stage(0,'Validando item do Workspace')
        if not installed() or not ready():raise RuntimeError('Instale e atualize o ClamAV antes da verificação.')
        workspace=Path('/home')/self.user/'Workspace'
        target=workspace if self.job.path==WORKSPACE else workspace/self.job.path
        if target==workspace and not workspace.is_dir():
            raise RuntimeError('Workspace indisponível.')
        self.line('Destino: Workspace inteiro' if target==workspace else 'Destino: '+self.job.path)
        if target.resolve()!=target or not (target.is_file() or target.is_dir()):
            raise RuntimeError('Item indisponível ou link simbólico.')
        targets=[str(target)]
        if target==workspace:
            for volume in workspace_volumes(workspace):
                self.line('Volume ZFS: '+volume.name)
                targets.append(str(volume))
        self.stage(1,'Carregando assinaturas e verificando arquivos')
        code=self.execute([CLAM,'--database='+str(DATA),'--recursive','--infected',
            '--follow-dir-symlinks=0','--follow-file-symlinks=0','--cross-fs=no',
            '--stdout',*targets],pwd.getpwnam(self.user),timeout=3600,scan=True)
        self.stage(2,'Conferindo relatório')
        if not any('Scanned files:' in x for x in self.job.lines):
            raise RuntimeError('Relatório incompleto.')
        if code:self.job.state='found'

    def run(self):
        global running
        try:
            getattr(self,self.job.operation)()
            self.job.completed=self.job.total
            if self.job.state=='running':self.job.state='done'
            self.job.step='Ameaças encontradas' if self.job.state=='found' else 'Concluído'
        except Exception as exc:
            self.job.state='error'
            self.job.step=str(exc)[:300] if isinstance(exc,RuntimeError) else 'Falha na operação · '+type(exc).__name__
        finally:
            try:
                self.line(self.job.step)
                self.save()
                if self.job.operation=='scan':
                    write(self.user,'clamav.scan',self.job.model_dump())
                    write(self.user,'security.report.scan',dict(state=self.job.step,detail='\n'.join(self.job.lines[-16:])))
                audit(self.user,'clamav.'+self.job.operation,self.job.step)
            finally:
                with gate:
                    running=None
                    probe.release()


@router.get('/status',summary='Ler etapas, log da conta, assinaturas e última varredura')
def status(user:User)->Status:
    with gate:
        data=read(user,KEY,None)
        job=Job.model_validate(data) if data else None
        if job and job.state=='running' and running!=job.id:
            job.state='interrupted'
            job.step='Serviço reiniciado. Verifique o estado antes de repetir.'
        return Status(installed=installed(),signatures=signatures(),busy=running is not None,
                      job=job,scan=read(user,'clamav.scan',None))


@router.post('/jobs',status_code=202,summary='Iniciar instalação, atualização ou verificação do Workspace')
def start(user:User,item:Command)->Job:
    global running
    if item.operation!='scan':require_admin(user)
    if not sys.platform.startswith('freebsd'):raise HTTPException(503,'Requer FreeBSD.')
    with gate:
        if not probe.acquire(False):raise HTTPException(409,'Outra verificação está em andamento.')
        try:
            task=Task(user,item)
            running=task.job.id
            task.save()
            result=task.job.model_copy(deep=True)
            Thread(target=task.run,daemon=True).start()
            return result
        except BaseException:
            running=None
            probe.release()
            raise


class VaultItem(BaseModel):
    sha256:str|None=Field(default=None,pattern='^[a-f0-9]{64}$')
    size:int|None=Field(default=None,ge=0)
    key:str=Field(pattern='^[0-9a-f]{32}$')
    path:str
    at:str


class Selection(BaseModel):
    scan_id:str=Field(pattern='^[0-9a-f]{32}$')
    index:int=Field(ge=0,lt=200)


@router.get('/quarantine',summary='Listar itens isolados pela conta')
def vault(user:User)->list[VaultItem]:
    return read(user,'clamav.vault',[])


def transfer(user,item,restore):
    import json
    account=pwd.getpwnam(user)
    if not account.pw_uid:raise HTTPException(403,'Conta inválida.')
    try:
        result=subprocess.run([sys.executable,'-IB',str(Path(__file__).with_name('clam_vault.py'))],
            input=json.dumps(dict(path=item['path'],key=item['key'],restore=restore,expected=item.get('sha256') if restore else None)),text=True,
            capture_output=True,timeout=300,cwd='/',user=account.pw_uid,group=account.pw_gid,extra_groups=[])
    except (OSError,subprocess.TimeoutExpired):
        raise HTTPException(503,'Serviço de quarentena indisponível.')
    if result.returncode==2:raise HTTPException(409,'O destino já existe. Mova ou renomeie o arquivo antes de restaurar.')
    if result.returncode==3:raise HTTPException(409,'A integridade do arquivo mudou. A operação foi cancelada.')
    if result.returncode==4:raise HTTPException(507,'Espaço insuficiente no volume de destino.')
    if result.returncode:
        raise HTTPException(409,'Confira se a origem existe, a pasta permite gravação e o destino está livre.')
    return json.loads(result.stdout)


@router.post('/quarantine',summary='Isolar manualmente um arquivo da última detecção')
def isolate(user:User,value:Selection)->list[VaultItem]:
    with gate:
        last=read(user,'clamav.scan',{})
        if running or last.get('id')!=value.scan_id or value.index>=len(last['detections']):
            raise HTTPException(409,'Verifique novamente a pasta.')
        path=last['detections'][value.index].rsplit(': ',1)[0]
        if not path.isprintable() or any(x in ('','.','..') for x in path.split('/')):
            raise HTTPException(409,'Caminho inválido.')
        if last['path']!=WORKSPACE and path!=last['path'] and not path.startswith(last['path']+'/'):
            raise HTTPException(409,'Detecção fora da seleção.')
        items=vault(user)
        item=dict(path=path,key=uuid4().hex,at=now())
        item.update(transfer(user,item,False))
        audit(user,'clamav.quarantine','Item isolado')
        return write(user,'clamav.vault',[*items,item])


@router.post('/quarantine/{key}/restore',summary='Restaurar sem sobrescrever o destino')
def restore(user:User,key:str)->list[VaultItem]:
    with gate:
        items=vault(user)
        item=next((i for i in items if i['key']==key),None)
        if not item:raise HTTPException(404,'Registro não encontrado.')
        transfer(user,item,True)
        audit(user,'clamav.restore','Item restaurado')
        return write(user,'clamav.vault',[i for i in items if i!=item])

"""Cofre pessoal. Material privado cifrado, sem alterar a confiança do sistema."""
import os
import pwd
import stat
import uuid
from contextlib import contextmanager
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from . import keys_access as access
from .keys_schema import PublicSSH, Confirmation, GrantSSH, TrustSite
from sqlalchemy import JSON, Column, LargeBinary, String, select
from .core import Base, User, audit, db
from .keys_schema import SSHKey, Profile, ImportPFX, Authority, Issue, Entry
from . import keys_crypto as crypto

router=APIRouter(prefix='/keys',tags=['Chaves e credenciais'])

class Identity(Base):
    __tablename__='panel_identities'
    id=Column(String,primary_key=True)
    owner=Column(String,nullable=False,index=True)
    kind=Column(String,nullable=False)
    name=Column(String,nullable=False)
    info=Column(JSON,nullable=False)
    secret=Column(LargeBinary,nullable=True)

def public(item):
    return Entry(id=item.id,kind=item.kind,name=item.name,metadata=item.info)

def find(session,user,ident,kind):
    item=session.get(Identity,ident)
    if not item or item.owner!=user or item.kind!=kind:
        raise HTTPException(404,'Identidade indisponível para esta conta.')
    return item

def save(user,kind,name,data):
    secret,info=data
    item=Identity(id=uuid.uuid4().hex,owner=user,kind=kind,name=name,info=info,secret=secret)
    response=public(item)
    with db() as session:
        session.add(item)
    audit(user,'keys.create',kind+' '+response.id)
    return response

@router.get('',summary='Listar identidades da conta sem expor chaves privadas')
def inventory(user:User)->list[Entry]:
    with db() as session:
        return [public(x) for x in session.scalars(select(Identity).where(Identity.owner==user))]

@router.post('/ssh',summary='Criar identidade SSH cifrada com frase secreta')
def create_key(payload:SSHKey,user:User)->Entry:
    return save(user,'ssh',payload.name,crypto.ssh(payload))

@router.post('/profiles',summary='Associar uma identidade SSH a um destino sem abrir conexão')
def profile(payload:Profile,user:User)->Entry:
    with db() as session:
        key=find(session,user,payload.key,'ssh')
        label=key.name
    return save(user,'profile',payload.host,(None,dict(key=label,key_id=payload.key,user=payload.user,port=str(payload.port))))

@router.delete('/{kind}/{ident}',summary='Remover perfil de saída ou cópia importada do cofre')
def remove(kind:str,ident:str,user:User)->dict[str,bool]:
    if kind not in ('profile','pfx'):
        raise HTTPException(400,'Tipo protegido.')
    with db() as session:
        session.delete(find(session,user,ident,kind))
    audit(user,'keys.remove',kind+' '+ident)
    return {'ok':True}

def issue(payload,user,kind):
    try:
        with db() as session:
            parent=find(session,user,payload.issuer,'ca') if payload.issuer else None
            data=crypto.issue(payload,parent)
    except (TypeError,ValueError,OverflowError) as exc:
        raise HTTPException(422,'Confira senha, nomes, validade e profundidade da cadeia.') from exc
    return save(user,kind,payload.name,data)

@router.post('/authorities',summary='Criar autoridade X.509 raiz ou subordinada privada')
def authority(payload:Authority,user:User)->Entry:
    return issue(payload,user,'ca')

@router.post('/certificates',summary='Emitir certificado X.509 com nova chave no cofre')
def certificate(payload:Issue,user:User)->Entry:
    return issue(payload,user,'certificate')

@contextmanager
def folder(user):
    try:
        uid=pwd.getpwnam(user).pw_uid
        if not uid or '/' in user or user in ('.','..'):
            raise PermissionError()
        path=Path('/home')/user/'Workspace'/'Certificados'
        if path.resolve()!=path:
            raise PermissionError()
        with directory('/home') as home, directory(user,home) as account, directory('Workspace',account) as workspace:
            with directory('Certificados',workspace) as fd:
                yield fd,uid
    except (OSError,KeyError,RuntimeError) as exc:
        raise HTTPException(404,'Crie Workspace / Certificados no Saci e coloque o arquivo PFX nessa pasta.') from exc

@contextmanager
def directory(name,parent=None):
    fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY,dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)

MAX=8*1024*1024
def safe(info,uid):
    return stat.S_ISREG(info.st_mode) and info.st_uid==uid and info.st_nlink==1 and info.st_size<=MAX

@router.get('/pfx',summary='Listar arquivos pessoais PKCS#12 no Workspace, até 8 MiB')
def files(user:User)->list[str]:
    with folder(user) as (fd,uid):
        return sorted(name for name in os.listdir(fd) if not name.startswith('.') and
                      name.endswith(('.pfx','.p12','.PFX','.P12')) and
                      safe(os.stat(name,dir_fd=fd,follow_symlinks=False),uid))

@router.post('/pfx',summary='Importar PKCS#12 para o cofre pessoal com nova senha')
def import_pfx(payload:ImportPFX,user:User)->Entry:
    with folder(user) as (fd,uid):
        if not safe(os.stat(payload.file,dir_fd=fd,follow_symlinks=False),uid):
            raise HTTPException(403,'Arquivo inválido ou maior que 8 MiB.')
        with os.fdopen(os.open(payload.file,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=fd),'rb') as f:
            if not safe(os.fstat(f.fileno()),uid):
                raise HTTPException(403,'Arquivo inválido.')
            data=f.read(MAX+1)
    if len(data)>MAX:
        raise HTTPException(413,'Arquivo maior que 8 MiB.')
    try:
        result=crypto.import_file(data,payload)
    except (ValueError,TypeError):
        raise HTTPException(422,'Confira a senha e se o arquivo inclui certificado e chave privada.') from None
    return save(user,'pfx',payload.file,result)

@router.get('/site',summary='Consultar o certificado público desta instalação do Tribo')
def site(user:User)->dict[str,str]:
    try:
        raw=Path('/var/db/tribo-lan/cert.pem').read_bytes()
        return crypto.describe(crypto.x509.load_pem_x509_certificate(raw))
    except (OSError,ValueError):
        raise HTTPException(404,'Certificado público da instalação indisponível.') from None


@router.post('/ssh/preview',summary='Validar chave pública e calcular a impressão digital SSH')
def preview(payload:PublicSSH,user:User)->dict[str,str]:
    return access.parse_ssh(payload.public)


def grant(user,kind,label,info):
    # Persistir o identificador de revogação antes de tocar no perfil Firefox/SSH.
    record=save(user,kind,label,(None,info))
    try:
        access.apply(user,kind,info)
    except HTTPException as error:
        if error.status_code==409:
            with db() as session:
                session.delete(find(session,user,record.id,kind))
        audit(user,'keys.grant.failed',record.id)
        raise
    audit(user,'keys.grant',record.id)
    return record


@router.post('/ssh/authorize',summary='Autorizar entrada SSH na própria conta local com confirmação PAM')
def authorize(payload:GrantSSH,user:User,request:Request)->Entry:
    meta=access.parse_ssh(payload.public)
    if meta['fingerprint']!=payload.fingerprint:
        raise HTTPException(409,'Confira a impressão digital da chave.')
    access.local_admin(request,user,payload)
    meta['token']=uuid.uuid4().hex
    return grant(user,'ssh_access',meta['fingerprint'],meta)


@router.post('/firefox',summary='Confiar apenas no certificado TLS selecionado para o perfil Firefox desta conta')
def trust(payload:TrustSite,user:User,request:Request)->Entry:
    if payload.certificate=='site':
        meta=site(user)
    else:
        with db() as session:
            meta=find(session,user,payload.certificate,'certificate').info
    access.verify_tls(meta,payload.fingerprint)
    access.local_admin(request,user,payload)
    info=dict(token=uuid.uuid4().hex,public=meta['public'],fingerprint=meta['fingerprint'],profile=payload.profile)
    return grant(user,'firefox',meta['subject'],info)


@router.post('/revoke/{ident}',summary='Revogar somente concessão criada por este painel nesta conta')
def revoke(ident:str,payload:Confirmation,user:User,request:Request)->dict[str,bool]:
    with db() as session:
        item=session.get(Identity,ident)
        if not item or item.owner!=user or item.kind not in ('ssh_access','firefox'):
            raise HTTPException(404,'Concessão indisponível.')
        access.local_admin(request,user,payload)
        access.apply(user,item.kind,item.info,remove=True)
        session.delete(item)
    audit(user,'keys.revoke',ident)
    return {'ok':True}

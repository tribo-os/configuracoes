"""Processo descartável executado com a identidade da conta, nunca como root."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

BLOCK=1024*1024
MAX=2*1024**3
RESERVE=128*BLOCK
MAGIC=b'TRIBO1'
FOLDERS={'Documents','Downloads','Pictures','Music','Projects'}
DIRECTORY=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW

def crypt(password,salt,iv):
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    key=PBKDF2HMAC(algorithm=SHA256(),length=32,salt=salt,iterations=600000).derive(password.encode())
    return Cipher(algorithms.AES(key),modes.GCM(iv))

class Writer:
    def __init__(self,file,password):
        self.file=file
        self.hash=hashlib.sha256()
        self.encrypt=None
        if password:
            salt,iv=os.urandom(16),os.urandom(12)
            self.write(MAGIC+salt+iv)
            self.encrypt=crypt(password,salt,iv).encryptor()

    def write(self,data):
        out=self.encrypt.update(data) if self.encrypt else data
        self.file.write(out)
        self.hash.update(out)
        return len(data)

    def flush(self):
        self.file.flush()

    def finish(self):
        if self.encrypt:
            end=self.encrypt.finalize()+self.encrypt.tag
            self.encrypt=None
            self.write(end)
        self.flush()
        os.fsync(self.file.fileno())
        return self.hash.hexdigest()

def check_space(path,amount):
    if shutil.disk_usage(path).free<amount+RESERVE:
        raise ValueError('Sem espaço para a operação.')

def archive(folder,archive_file,stats):
    top=os.open(folder,DIRECTORY)
    try:
        for path,dirs,files,fd in os.fwalk('.',dir_fd=top,follow_symlinks=False,onerror=fail):
            prefix=Path(folder)/path
            archive_file.writestr(prefix.as_posix()+'/',b'')
            subdirs=set(dirs)
            for item in dirs+files:
                stats['entries']+=1
                if stats['entries']>50000:
                    raise ValueError('Limite de 50 mil itens por cópia.')
                info=os.stat(item,dir_fd=fd,follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    stats['skipped']+=1
                    continue
                if item in subdirs:
                    continue
                if not stat.S_ISREG(info.st_mode):
                    stats['skipped']+=1
                    continue
                if stats['bytes']+info.st_size>MAX:
                    raise ValueError('Limite de 2 GiB por cópia.')
                check_space('.',info.st_size)
                with os.fdopen(os.open(item,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=fd),'rb') as f:
                    opened=os.fstat(f.fileno())
                    if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info,opened):
                        raise ValueError('Mudança durante o backup. Tente novamente.')
                    with archive_file.open((prefix/item).as_posix(),'w',force_zip64=True) as out:
                        while block:=f.read(BLOCK):
                            stats['bytes']+=len(block)
                            if stats['bytes']>MAX:
                                raise ValueError('Limite de 2 GiB por cópia.')
                            out.write(block)
                    if os.fstat(f.fileno()).st_mtime_ns!=info.st_mtime_ns:
                        raise ValueError('Arquivo modificado durante a cópia.')
                stats['files']+=1
    finally:
        os.close(top)

def fail(exc):
    raise exc

def create(name,payload):
    stats=dict(files=0,bytes=0,skipped=0,entries=0)
    Path('Backups').mkdir(mode=0o700,exist_ok=True)
    dest=os.open('Backups',DIRECTORY)
    try:
        with os.fdopen(os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=dest),'wb') as f:
            try:
                stream=Writer(f,payload.get('password'))
                with ZipFile(stream,'w',compression=ZIP_DEFLATED) as z:
                    for folder in payload['folders']:
                        archive(folder,z,stats)
                stats['sha256']=stream.finish()
            except Exception:
                os.unlink(name,dir_fd=dest)
                raise
        os.fsync(dest)
    finally:
        os.close(dest)
    return stats

def verified_copy(name,payload,out):
    dest=os.open('Backups',DIRECTORY)
    try:
        raw=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dest)
    finally:
        os.close(dest)
    with os.fdopen(raw,'rb') as f:
        verified_stream(f,os.fstat(raw),payload,out)


def verified_stream(f,info,payload,out):
    if not stat.S_ISREG(info.st_mode) or info.st_size>MAX+RESERVE:
        raise ValueError('Cópia inválida.')
    if out:
        check_space('.',info.st_size)
    check=hashlib.sha256()
    size=info.st_size
    decrypt=None
    if payload.get('password'):
        header=f.read(34)
        if not header.startswith(MAGIC) or size<50:
            raise ValueError('Formato inválido.')
        check.update(header)
        decrypt=crypt(payload['password'],header[6:22],header[22:34]).decryptor()
        size-=50
    while size:
        block=f.read(min(BLOCK,size))
        if not block:
            raise ValueError('Cópia incompleta.')
        size-=len(block)
        check.update(block)
        if out:
            out.write(decrypt.update(block) if decrypt else block)
    if decrypt:
        tag=f.read(16)
        check.update(tag)
        out.write(decrypt.finalize_with_tag(tag))
    if check.hexdigest()!=payload['sha256']:
        raise ValueError('SHA-256 divergente. Operação cancelada.')

def restore(name,payload):
    with tempfile.TemporaryFile(dir='.') as tmp:
        verified_copy(name,payload,tmp)
        return unpack(tmp,payload)


def unpack(tmp,payload):
    with ZipFile(tmp) as z:
        check_space('.',sum(i.file_size for i in z.infolist()))
        destination=Path(tempfile.mkdtemp(prefix='Restaurado-',dir='.'))
        try:
            for item in z.infolist():
                path=PurePosixPath(item.filename)
                if path.is_absolute() or not path.parts or '..' in path.parts:
                    raise ValueError('Caminho inválido na cópia.')
                if path.parts[0] not in payload['folders']:
                    continue
                target=destination/path
                if item.is_dir():
                    target.mkdir(parents=True,exist_ok=True)
                else:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(item) as src,target.open('xb') as dst:
                        shutil.copyfileobj(src,dst,BLOCK)
        except Exception:
            shutil.rmtree(destination)
            raise
        return {'folder':destination.name}

def remote_transfer(name,payload):
    """Only SFTP. Verify the host before attempting public-key authentication."""
    import base64
    import hmac
    import io
    import socket
    import paramiko
    profile=payload['connection']
    remote_path=profile['directory'].rstrip('/')+'/'+name
    with socket.create_connection((profile['host'],profile['port']),timeout=10) as sock:
        with paramiko.Transport(sock) as link:
            link.auth_timeout=15
            link.start_client(timeout=15)
            host_key=link.get_remote_server_key().asbytes()
            actual='SHA256:'+base64.b64encode(hashlib.sha256(host_key).digest()).decode().rstrip('=')
            if not hmac.compare_digest(actual,profile['fingerprint']):
                raise ValueError('Impressão SHA-256 do servidor SSH divergente.')
            reader=paramiko.Ed25519Key if profile['algorithm']=='Ed25519' else paramiko.RSAKey
            key=reader.from_private_key(io.StringIO(profile['private']),password=profile['passphrase'])
            link.auth_publickey(profile['user'],key)
            with paramiko.SFTPClient.from_transport(link) as sftp:
                sftp.get_channel().settimeout(60)
                sftp.chdir(profile['directory'])
                if payload['operation']=='probe':
                    return {'verified':True}
                if payload['operation']=='upload':
                    # Copy to a private file and verify first to avoid sending an unrelated file.
                    with tempfile.TemporaryFile(dir='.') as local:
                        verified_copy(name,payload,local)
                        local.seek(0)
                        with sftp.open(remote_path,'wx') as dst:
                            dst.set_pipelined(True)
                            shutil.copyfileobj(local,dst,BLOCK)
                with sftp.open(remote_path,'rb') as src:
                    if payload['operation']=='remote-restore':
                        with tempfile.TemporaryFile(dir='.') as tmp:
                            verified_stream(src,src.stat(),payload,tmp)
                            return unpack(tmp,payload)
                    verified_stream(src,src.stat(),payload,None)
                    return {'verified':True}


def run(payload):
    if os.geteuid()==0:
        raise PermissionError()
    os.umask(0o077)
    if not set(payload['folders'])<=FOLDERS:
        raise PermissionError()
    name=payload['name']
    if '/' in name or name.startswith('.'):
        raise PermissionError()
    if payload['operation'] in ('probe','upload','remote-restore','remote-verify'):
        return remote_transfer(name,payload)
    if payload['operation']=='create':
        return create(name,payload)
    if payload['operation']=='verify':
        verified_copy(name,payload,None)
        return {'verified':True}
    return restore(name,payload)

if __name__=='__main__':
    try:
        print(json.dumps(run(json.load(sys.stdin))))
    except FileNotFoundError:
        print(json.dumps({'error':'Arquivo ou pasta ausente. Confira o plano e o Workspace.'}))
    except Exception as exc:
        message='Verifique senha, arquivos e permissões da conta.'
        if type(exc) is ValueError and str(exc).startswith(('Impressão','Limite','SHA-256','Sem espaço','Arquivo modificado','Mudança')):
            message=str(exc)
        print(json.dumps({'error':message}))

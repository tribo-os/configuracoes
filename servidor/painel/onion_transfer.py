"""Transferência cifrada da identidade, sem incluir sessões ou configurações do computador."""
import base64
import hashlib
import os
import pwd
import tempfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

HEADER=b'Tribo-Onion-v1'
FILES=('hs_ed25519_public_key','hs_ed25519_secret_key')


def cipher(password,salt):
    key=Scrypt(salt=salt,length=32,n=2**16,r=8,p=1).derive(password.encode())
    return AESGCM(key)


def domain(public):
    raw=public[32:]
    checksum=hashlib.sha3_256(b'.onion checksum'+raw+b'\x03').digest()[:2]
    return base64.b32encode(raw+checksum+b'\x03').decode().lower()+'.onion'


def export(node,password):
    folder=os.open(node.identity,os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        chunks=[]
        for name,size in zip(FILES,(64,96)):
            with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=folder),'rb') as f:
                data=f.read(size+1)
                if len(data)!=size:
                    raise ValueError()
                chunks.append(data)
    finally:
        os.close(folder)
    if domain(chunks[0])!=node.hostname:
        raise ValueError()
    salt,nonce=os.urandom(16),os.urandom(12)
    data=cipher(password,salt).encrypt(nonce,b''.join(chunks),HEADER)
    return base64.b64encode(HEADER+salt+nonce+data).decode()


def restore(node,password,blob):
    data=base64.b64decode(blob,validate=True)
    if not data.startswith(HEADER) or node.identity.exists():
        raise ValueError()
    raw=data[len(HEADER):]
    pair=cipher(password,raw[:16]).decrypt(raw[16:28],raw[28:],HEADER)
    if len(pair)!=160 or not pair.startswith(b'== ed25519v1-public:') or not pair[64:].startswith(b'== ed25519v1-secret:'):
        raise ValueError()
    name=domain(pair[:64])
    node.base.mkdir(mode=0o700,exist_ok=True)
    if node.base.resolve()!=node.base:
        raise ValueError()
    with tempfile.TemporaryDirectory(dir=node.base.parent) as tmp:
        from pathlib import Path
        dest=Path(tmp)/'identity'
        dest.mkdir(mode=0o700)
        for filename,content in zip((*FILES,'hostname'),(pair[:64],pair[64:],(name+'\n').encode())):
            path=dest/filename
            path.write_bytes(content)
            path.chmod(0o600)
        if not os.geteuid():
            acct=pwd.getpwnam('_tor')
            for path in [*dest.iterdir(),dest]:
                os.chown(path,acct.pw_uid,acct.pw_gid)
        dest.rename(node.identity)
    return name

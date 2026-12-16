"""Isolamento manual. Rodar apenas com UID da conta e sem seguir links."""
from contextlib import ExitStack
import hashlib
import secrets
import json
import os
import pwd
import stat
import sys

FLAGS=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW


class Changed(ValueError):
    """O conteúdo mudou ou o nome foi substituído durante a cópia."""


def signature(st):
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_nlink


def copy_verified(src,dst,size,expected):
    digest=hashlib.sha256()
    left=size
    while left:
        data=os.read(src,min(left,1024*1024))
        if not data:raise Changed()
        digest.update(data)
        left-=len(data)
        view=memoryview(data)
        while view:
            written=os.write(dst,view)
            if not written:raise OSError('Gravação interrompida.')
            view=view[written:]
    value=digest.hexdigest()
    if expected is not None and value!=expected:raise Changed()
    os.fsync(dst)
    before=signature(os.fstat(dst))
    os.lseek(dst,0,os.SEEK_SET)
    check=hashlib.sha256()
    while data:=os.read(dst,1024*1024):
        check.update(data)
    if check.hexdigest()!=value or before!=signature(os.fstat(dst)):raise Changed()
    return value


def publish(a,b,source,destination,expected=None):
    info=os.stat(source,dir_fd=a,follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_uid!=os.getuid():
        raise ValueError()
    temp='.tribo-'+secrets.token_hex(16)
    with ExitStack() as stack:
        src=os.open(source,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW,dir_fd=a)
        stack.callback(os.close,src)
        if signature(info)!=signature(os.fstat(src)):raise Changed()
        dst=os.open(temp,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=b)
        stack.callback(os.close,dst)

        def check(directory,name,descriptor):
            st=os.stat(name,dir_fd=directory,follow_symlinks=False)
            if not os.path.samestat(st,os.fstat(descriptor)):raise Changed()
            return st

        try:
            digest=copy_verified(src,dst,info.st_size,expected)
            copied=check(b,temp,dst)
            if copied.st_nlink!=1 or copied.st_size!=info.st_size:raise Changed()
            # Publicação atômica sem substituição. Ambos os nomes pertencem ao destino.
            os.link(temp,destination,src_dir_fd=b,dst_dir_fd=b,follow_symlinks=False)
            try:
                check(b,destination,dst)
                os.unlink(temp,dir_fd=b)
                temp=None
                os.fsync(b)
                if signature(check(a,source,src))!=signature(info):raise Changed()
                final=check(b,destination,dst)
                if (final.st_nlink!=1 or final.st_size!=copied.st_size or
                        final.st_mtime_ns!=copied.st_mtime_ns):raise Changed()
                os.unlink(source,dir_fd=a)
            except Exception:
                check(b,destination,dst)
                os.unlink(destination,dir_fd=b)
                raise
            os.fsync(a)
            return dict(sha256=digest,size=info.st_size)
        finally:
            if temp:
                check(b,temp,dst)
                os.unlink(temp,dir_fd=b)


def move(home,path,key,restore,expected=None):
    parts=path.split('/')
    if any(x in ('','.','..') for x in parts) or not path.isprintable():
        raise ValueError()
    if len(key)!=32 or any(x not in '0123456789abcdef' for x in key):
        raise ValueError()
    with ExitStack() as stack:
        def directory(name,parent=None):
            fd=os.open(name,FLAGS,dir_fd=parent)
            stack.callback(os.close,fd)
            return fd
        base=directory(home)
        try:os.mkdir('.tribo-quarantine',0o700,dir_fd=base)
        except FileExistsError:pass
        vault=directory('.tribo-quarantine',base)
        if os.fstat(vault).st_uid!=os.getuid():raise ValueError()
        os.fchmod(vault,0o700)
        os.fsync(base)
        current=directory('Workspace',base)
        for name in parts[:-1]:
            current=directory(name,current)
        a,b,source,destination=current,vault,parts[-1],key
        if restore:a,b,source,destination=b,a,destination,source
        return publish(a,b,source,destination,expected)


if __name__=='__main__':
    if not os.getuid():sys.exit(1)
    try:
        result=move('/home/'+pwd.getpwuid(os.getuid()).pw_name,**json.load(sys.stdin))
        print(json.dumps(result))
    except FileExistsError:sys.exit(2)
    except Changed:sys.exit(3)
    except OSError as exc:
        import errno
        if exc.errno in (errno.ENOSPC,errno.EDQUOT):sys.exit(4)
        raise

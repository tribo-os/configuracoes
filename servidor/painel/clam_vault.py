"""Isolamento manual. Rodar apenas com UID da conta e sem seguir links."""
from contextlib import ExitStack
import json
import os
import pwd
import stat
import sys

FLAGS=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW


def move(home,path,key,restore):
    parts=path.split('/')
    if any(not x or x.startswith('.') for x in parts) or not path.isprintable():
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
        os.fchmod(vault,0o700)
        current=directory('Workspace',base)
        for name in parts[:-1]:
            current=directory(name,current)
        a,b,source,destination=current,vault,parts[-1],key
        if restore:a,b,source,destination=b,a,destination,source
        info=os.stat(source,dir_fd=a,follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_uid!=os.getuid():
            raise ValueError()
        os.link(source,destination,src_dir_fd=a,dst_dir_fd=b,follow_symlinks=False)
        if not os.path.samestat(info,os.stat(destination,dir_fd=b,follow_symlinks=False)):
            raise ValueError()
        os.unlink(source,dir_fd=a)


if __name__=='__main__':
    if not os.getuid():sys.exit(1)
    move('/home/'+pwd.getpwuid(os.getuid()).pw_name,**json.load(sys.stdin))

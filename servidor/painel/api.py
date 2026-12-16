"""Painel do Tribo — montado na API autenticada do sistema."""
from importlib import import_module
import logging
from fastapi import APIRouter, Depends
from .core import account,initialize

router=APIRouter(prefix='/api/settings/panel',dependencies=[Depends(account)])
loaded=[]
failed=[]
for name in ('desktop','locale','profiles','security','power','keys','darknode','onion','backup','firewall','antivirus'):
    try:
        module=import_module('.'+name,__package__)
        router.include_router(module.router)
        loaded.append(name)
    except Exception:
        logging.exception('Painel indisponível: %s',name)
        failed.append(name)


@router.get('/status',tags=['Configurações'],summary='Conferir disponibilidade dos módulos e armazenamento')
def status():
    initialize()
    return {'modules':loaded,'unavailable':failed,'database':'SQLite'}

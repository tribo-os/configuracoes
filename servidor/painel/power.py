"""Only presentation metadata crosses into the lock screen, before cookie revocation."""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from .core import User, audit, read, write

router = APIRouter(prefix='/lock', tags=['Bloqueio de tela'])
KEY='lock.appearance'


class Appearance(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    wallpaper: Literal['tribo','desktop','dark']='tribo'
    blur: int=Field(default=0,ge=0,le=20)
    show_clock: bool=True
    show_date: bool=True
    hour12: bool=False
    show_account: bool=False


class LockView(Appearance):
    account: str | None=None


@router.get('/appearance',summary='Ler aparência da tela de bloqueio da conta')
def appearance(user:User)->LockView:
    data=Appearance.model_validate(read(user,KEY,{}))
    return LockView(**data.model_dump(),account=user if data.show_account else None)


@router.put('/appearance',summary='Salvar aparência sem alterar o tempo de bloqueio')
def save_appearance(user:User,data:Appearance)->LockView:
    write(user,KEY,data.model_dump())
    audit(user,'lock.appearance','Aparência atualizada')
    return appearance(user)

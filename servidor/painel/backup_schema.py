"""Contratos de backup do Workspace."""
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,SecretStr,field_validator

Folder=Literal['Documents','Downloads','Pictures','Music','Projects']

class RequestBody(BaseModel):
    model_config=ConfigDict(extra='forbid')

class Selection(RequestBody):
    folders:list[Folder]=Field(min_length=1,max_length=5)

    @field_validator('folders')
    @classmethod
    def unique(cls,value):
        if len(set(value))!=len(value):
            raise ValueError('Pasta repetida.')
        return value

class Plan(Selection):
    encrypted:bool=True

class Password(RequestBody):
    password:SecretStr|None=Field(default=None,min_length=12,max_length=256)

class Restore(Selection,Password):
    pass

class Snapshot(Plan):
    name:str
    created:str
    files:int
    skipped:int
    entries:int
    bytes:int
    sha256:str
    checked:str|None=None

class Summary(BaseModel):
    plan:Plan
    snapshots:list[Snapshot]

class Destination(BaseModel):
    folder:str

"""Contratos de backup do Workspace."""
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,SecretStr,field_validator,model_validator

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

class Remote(RequestBody):
    profile:str=Field(pattern='^[a-f0-9]{32}$')
    fingerprint:str=Field(pattern=r'^SHA256:[a-zA-Z0-9+/]{43}$')
    directory:str=Field(min_length=1,max_length=240,pattern=r"^/[a-zA-Z0-9 _./-]*$")

    @field_validator("directory")
    @classmethod
    def valid_directory(cls,value):
        if any(p in ('.','..') for p in value.split('/')) or '//' in value:
            raise ValueError('Use o caminho absoluto de uma pasta SFTP existente.')
        return value.rstrip('/') or '/'


class Plan(Selection):
    frequency:Literal['manual','daily','weekly','monthly']='manual'
    hour:str=Field(default='21:00',pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    remote:Remote|None=None
    encrypted:bool=True

class Password(RequestBody):
    password:SecretStr|None=Field(default=None,min_length=12,max_length=256)

    ssh_password:SecretStr|None=Field(default=None,min_length=12,max_length=256)

class SavePlan(Plan,Password):
    @model_validator(mode='after')
    def valid(self):
        if self.remote and not self.encrypted:
            raise ValueError('A cópia remota requer criptografia.')
        if bool(self.password)!=(self.encrypted and self.frequency!='manual'):
            raise ValueError('Revise a senha da agenda.')
        if bool(self.ssh_password)!=bool(self.remote):
            raise ValueError('Informe a frase secreta do perfil SSH.')
        return self

class Restore(Selection,Password):
    remote:bool=False

class Snapshot(Plan):
    name:str
    created:str
    files:int
    skipped:int
    entries:int
    bytes:int
    sha256:str
    checked:str|None=None
    replicated:bool=False
    remote_checked:str|None=None

class Summary(BaseModel):
    plan:Plan
    snapshots:list[Snapshot]
    next_run:str|None=None
    status:str|None=None

class Destination(BaseModel):
    folder:str

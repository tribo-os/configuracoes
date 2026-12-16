"""Contratos das identidades privadas do painel."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, SecretStr

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

class SSHKey(Input):
    name: str = Field(min_length=1,max_length=80)
    algorithm: Literal["Ed25519","RSA 4096"]="Ed25519"
    comment: str = Field(default="",max_length=128,pattern=r"^[^\r\n\x00]*$")
    password: SecretStr = Field(min_length=12,max_length=256)

class Profile(Input):
    key: str = Field(pattern=r'^[0-9a-f]{32}$')
    host: str = Field(pattern=r'^[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}$')
    user: str = Field(pattern=r'^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,62}$')
    port: int = Field(default=22,ge=1,le=65535)

class ImportPFX(Input):
    file: str = Field(max_length=240,pattern=r"^[^./\\\x00][^/\\\x00]*\.(pfx|p12|PFX|P12)$")
    password: SecretStr = Field(min_length=1,max_length=256)
    protection: SecretStr = Field(min_length=12,max_length=256)

class Certificate(Input):
    name: str = Field(min_length=1,max_length=128)
    org: str = Field(min_length=1,max_length=64)
    unit: str = Field(default="",max_length=64)
    country: str = Field(pattern=r"^[A-Z]{2}$")
    state: str = Field(default="",max_length=64)
    city: str = Field(default="",max_length=64)
    email: str = Field(default="",max_length=128)
    algorithm: Literal["ECDSA P-256","ECDSA P-384","RSA 3072","RSA 4096"]
    digest: Literal["SHA-256","SHA-384","SHA-512"]
    password: SecretStr = Field(min_length=12,max_length=256)
    issuer: str | None = Field(default=None,pattern=r'^[0-9a-f]{32}$')
    issuer_password: SecretStr | None = Field(default=None,max_length=256)

class Authority(Certificate):
    years: int = Field(ge=1,le=30)
    depth: int = Field(ge=0,le=4)
    crl: str = Field(default="",max_length=256,pattern=r"^(https?://\S+)?$")
    ocsp: str = Field(default="",max_length=256,pattern=r"^(https?://\S+)?$")

class Issue(Certificate):
    issuer: str = Field(pattern=r'^[0-9a-f]{32}$')
    days: int = Field(ge=1,le=10950)
    use: Literal["Site TLS","Cliente","Servidor e cliente"]
    san: str = Field(default="",max_length=512)

class Entry(BaseModel):
    id: str
    kind: str
    name: str
    metadata: dict[str,str]

class Confirmation(Input):
    administrator: SecretStr = Field(min_length=1, max_length=128)

class PublicSSH(Input):
    public: str = Field(min_length=40, max_length=4096, pattern=r'^[^\r\n\x00]+$')

class GrantSSH(Confirmation, PublicSSH):
    fingerprint: str = Field(max_length=64)

class TrustSite(Confirmation):
    profile: Literal['kiosk','curupira']
    certificate: str = Field(pattern=r'^(site|[0-9a-f]{32})$')
    fingerprint: str = Field(max_length=95)

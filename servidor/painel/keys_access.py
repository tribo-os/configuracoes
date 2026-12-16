"""Operações locais com reconfirmação e privilégio da própria conta."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import pwd
from pathlib import Path
import subprocess
import sys

from cryptography.exceptions import UnsupportedAlgorithm
from fastapi import HTTPException
from . import keys_crypto as crypto


def local_admin(request, user, payload):
    if request.url.scheme != 'http' or not request.client or request.client.host != '127.0.0.1':
        raise HTTPException(403, 'Confirme na sessão local do Tribo.')
    from partition_admin import authenticate
    try:
        if authenticate(payload.administrator.get_secret_value(), user):
            return
    except ValueError:
        raise HTTPException(429, 'Aguarde antes de tentar novamente.')
    raise HTTPException(403, 'Confirme a senha da sua conta administrativa.')


def parse_ssh(raw):
    try:
        key = crypto.pem.load_ssh_public_key(raw.encode())
        if not (isinstance(key, crypto.ed25519.Ed25519PublicKey)
                or isinstance(key, crypto.rsa.RSAPublicKey) and 3072 <= key.key_size <= 8192):
            raise ValueError()
        public = key.public_bytes(crypto.pem.Encoding.OpenSSH, crypto.pem.PublicFormat.OpenSSH)
        digest = hashlib.sha256(base64.b64decode(public.split()[1])).digest()
        return dict(public=public.decode(), fingerprint='SHA256:'+base64.b64encode(digest).decode().rstrip('='))
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise HTTPException(422, 'Use uma chave pública OpenSSH Ed25519 ou RSA de 3072 a 8192 bits.') from None


def verify_tls(meta, expected):
    cert = crypto.x509.load_pem_x509_certificate(meta['public'].encode())
    if not (meta['fingerprint'] == expected and
            cert.not_valid_before_utc <= datetime.now(timezone.utc) <= cert.not_valid_after_utc):
        raise HTTPException(409, 'Confira a impressão digital e a validade do certificado.')
    extensions = cert.extensions
    try:
        if extensions.get_extension_for_class(crypto.x509.BasicConstraints).value.ca:
            raise HTTPException(422, 'A confiança de uma autoridade inteira não é permitida aqui.')
    except crypto.x509.ExtensionNotFound:
        pass
    try:
        if crypto.Usage.SERVER_AUTH not in extensions.get_extension_for_class(crypto.x509.ExtendedKeyUsage).value:
            raise HTTPException(422, 'Certificado sem uso TLS de servidor.')
    except crypto.x509.ExtensionNotFound:
        pass


def apply(user, kind, metadata, remove=False):
    account = pwd.getpwnam(user)
    worker = Path(__file__).with_name('keys_worker.py').resolve()
    try:
        cmd = subprocess.run([sys.executable, '-I', '-B', str(worker)], cwd='/',
            user=account.pw_uid, group=account.pw_gid, extra_groups=[],
            input=json.dumps(dict(kind=kind,metadata=metadata,remove=remove)).encode(),
            env={'HOME':account.pw_dir,'LANG':'C','PATH':'/usr/local/bin:/usr/bin:/bin'},
            capture_output=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired):
        raise HTTPException(503,'Não foi possível confirmar a operação.')
    if cmd.returncode == 3:
        raise HTTPException(409,'Verifique o perfil Firefox e certutil ou a pasta SSH da conta.')
    if cmd.returncode == 4:
        raise HTTPException(409,'Entrada preexistente, modificada externamente ou permissões inseguras.')
    if cmd.returncode:
        raise HTTPException(503,'Operação indisponível. Confira permissões e disponibilidade do perfil.')

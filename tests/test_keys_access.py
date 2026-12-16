"""Testa autorizações em home temporária, sem alterar serviços ou perfis reais."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest import SkipTest
from unittest.mock import patch
from types import SimpleNamespace

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ed25519, ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.x509.oid import NameOID
from fastapi import HTTPException
from servidor.painel import keys_worker as worker, keys_access as access, keys_crypto, keys_schema


def test_ssh():
    key = ed25519.Ed25519PrivateKey.generate().public_key()
    raw = key.public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode()
    data = dict(access.parse_ssh(raw+' comment'),token='example')
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        target = home/'.ssh/authorized_keys'
        target.parent.mkdir(mode=0o700)
        before = b'# original\n'
        target.write_bytes(before)
        target.chmod(0o600)
        worker.authorized(home,data,False)
        assert target.read_bytes().startswith(before+b'restrict,pty ssh-ed25519 ')
        try:
            worker.authorized(home,data,False)
            raise AssertionError('duplicate')
        except ValueError:
            pass
        worker.authorized(home,data,True)
        assert target.read_bytes()==before
        target.rename(home/'original')
        target.symlink_to(home/'original')
        try:
            worker.authorized(home,data,False)
            raise AssertionError('link followed')
        except PermissionError:
            pass
        assert target.read_bytes()==before


def test_firefox():
    tool = shutil.which('certutil')
    if not tool:
        raise SkipTest('requires NSS certutil')
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'example.invalid')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().serial_number(1).subject_name(subject).issuer_name(subject)
            .not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1))
            .public_key(key.public_key()).add_extension(x509.BasicConstraints(False,None),True)
            .sign(key,hashes.SHA256()))
    data = dict(keys_crypto.describe(cert),profile='kiosk',token='example')
    access.verify_tls(data,data['fingerprint'])
    with tempfile.TemporaryDirectory() as tmp, patch.object(worker,'CERTUTIL',tool):
        home = Path(tmp)
        profile = home/'.local/share/paje/kiosk/firefox'
        profile.mkdir(mode=0o700,parents=True)
        cmd = [tool,'-d','sql:'+str(profile)]
        subprocess.run(cmd+['-N','--empty-password'],check=True)
        (profile/"cert9.db").chmod(0o600)
        worker.trust(home,data,False)
        assert b'P,,' in subprocess.check_output(cmd+['-L'])
        try:
            worker.trust(home,dict(data,token='duplicate'),False)
            raise AssertionError('replaced')
        except ValueError:
            pass
        worker.trust(home,data,True)
        assert b'tribo-' not in subprocess.check_output(cmd+['-L'])


def test_confirms():
    payload = keys_schema.Confirmation(administrator='dummy')
    request = SimpleNamespace(url=SimpleNamespace(scheme='http'),client=SimpleNamespace(host='127.0.0.1'))
    with patch.dict('sys.modules',partition_admin=SimpleNamespace(authenticate=lambda pw,user:False)):
        try:
            access.local_admin(request,'demo',payload)
            raise AssertionError('granted')
        except HTTPException as exc:
            assert exc.status_code==403

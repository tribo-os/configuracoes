"""Criptografia local. As chaves privadas saem destas funções cifradas."""
import datetime as dt
import ipaddress
import re
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as pem
from cryptography.hazmat.primitives.asymmetric import ec, rsa, ed25519
from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates
from cryptography.x509.oid import ExtendedKeyUsageOID as Usage, NameOID as OID
from .keys_schema import Authority

def protected(key, password, fmt=pem.PrivateFormat.PKCS8):
    return key.private_bytes(pem.Encoding.PEM, fmt, pem.BestAvailableEncryption(password.get_secret_value().encode()))

def generate(algo):
    if algo=='Ed25519':
        return ed25519.Ed25519PrivateKey.generate()
    if algo.startswith('RSA'):
        return rsa.generate_private_key(public_exponent=65537,key_size=int(algo.split()[-1]))
    return ec.generate_private_key(ec.SECP384R1() if algo.endswith('384') else ec.SECP256R1())

def ssh(payload):
    key=generate(payload.algorithm)
    public=key.public_key().public_bytes(pem.Encoding.OpenSSH,pem.PublicFormat.OpenSSH).decode()
    return protected(key,payload.password,pem.PrivateFormat.OpenSSH),dict(
        algorithm=payload.algorithm,public=(public+' '+payload.comment).strip(),comment=payload.comment)

def describe(cert):
    return dict(subject=cert.subject.rfc4514_string(),issuer=cert.issuer.rfc4514_string(),
                serial=format(cert.serial_number,'X'),expires=cert.not_valid_after_utc.isoformat(),
                starts=cert.not_valid_before_utc.isoformat(),fingerprint=cert.fingerprint(hashes.SHA256()).hex(':').upper(),
                signature=cert.signature_algorithm_oid.dotted_string,
                public=cert.public_bytes(pem.Encoding.PEM).decode())

def import_file(data, payload):
    key,cert,chain=load_key_and_certificates(data,payload.password.get_secret_value().encode())
    if key is None or cert is None:
        raise ValueError()
    return protected(key,payload.protection),dict(**describe(cert),chain=''.join(
        c.public_bytes(pem.Encoding.PEM).decode() for c in chain or []))

def subject(p):
    pairs=[(OID.COUNTRY_NAME,p.country),(OID.STATE_OR_PROVINCE_NAME,p.state),
           (OID.LOCALITY_NAME,p.city),(OID.ORGANIZATION_NAME,p.org),(OID.ORGANIZATIONAL_UNIT_NAME,p.unit),
           (OID.COMMON_NAME,p.name),(OID.EMAIL_ADDRESS,p.email)]
    return x509.Name([x509.NameAttribute(oid,v) for oid,v in pairs if v])

def alt_name(raw):
    raw=raw.strip()
    try:
        return x509.IPAddress(ipaddress.ip_address(raw))
    except ValueError:
        dns=raw.encode('idna').decode()
        if len(dns)>253 or not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?',s) for s in dns.split('.')):
            raise ValueError()
        return x509.DNSName(dns)

def issue(p,parent):
    ca=isinstance(p,Authority)
    now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    end=now+dt.timedelta(days=p.years*365 if ca else p.days)
    key=generate(p.algorithm)
    issuer=subject(p)
    signer=key
    chain=''
    if parent:
        cert=x509.load_pem_x509_certificate(parent.info['public'].encode())
        constraints=cert.extensions.get_extension_for_class(x509.BasicConstraints).value
        if not constraints.ca or not (cert.not_valid_before_utc<=now<cert.not_valid_after_utc):
            raise ValueError()
        if ca and constraints.path_length is not None and p.depth>=constraints.path_length:
            raise ValueError()
        if end>cert.not_valid_after_utc:
            raise ValueError()
        if not p.issuer_password:
            raise ValueError()
        signer=pem.load_pem_private_key(parent.secret,p.issuer_password.get_secret_value().encode())
        if signer.public_key().public_numbers()!=cert.public_key().public_numbers():
            raise ValueError()
        issuer=cert.subject
        chain=parent.info['public']+parent.info.get('chain','')
    builder=(x509.CertificateBuilder().subject_name(subject(p)).issuer_name(issuer)
             .public_key(key.public_key()).serial_number(x509.random_serial_number())
             .not_valid_before(now).not_valid_after(end)
             .add_extension(x509.BasicConstraints(ca,p.depth if ca else None),True)
             .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),False)
             .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()),False)
             .add_extension(x509.KeyUsage(not ca,False,False,False,False,ca,ca,False,False),True))
    if ca:
        if p.crl:
            point=x509.DistributionPoint([x509.UniformResourceIdentifier(p.crl)],None,None,None)
            builder=builder.add_extension(x509.CRLDistributionPoints([point]),False)
        if p.ocsp:
            access=x509.AccessDescription(x509.AuthorityInformationAccessOID.OCSP,x509.UniformResourceIdentifier(p.ocsp))
            builder=builder.add_extension(x509.AuthorityInformationAccess([access]),False)
    else:
        usage={'Site TLS':[Usage.SERVER_AUTH],'Cliente':[Usage.CLIENT_AUTH],
               'Servidor e cliente':[Usage.SERVER_AUTH,Usage.CLIENT_AUTH]}[p.use]
        builder=builder.add_extension(x509.ExtendedKeyUsage(usage),False)
        if p.san:
            builder=builder.add_extension(x509.SubjectAlternativeName([alt_name(v) for v in p.san.split(',')]),False)
        elif Usage.SERVER_AUTH in usage:
            raise ValueError()
    digest={'SHA-256':hashes.SHA256,'SHA-384':hashes.SHA384,'SHA-512':hashes.SHA512}[p.digest]()
    cert=builder.sign(signer,digest)
    info=describe(cert)
    info.update(algorithm=p.algorithm,parent=p.issuer or '',use='CA' if ca else p.use,
                depth=str(p.depth) if ca else '',chain=chain,digest=p.digest,
                signature=('RSA' if isinstance(signer,rsa.RSAPrivateKey) else 'ECDSA')+' / '+p.digest)
    return protected(key,p.password),info

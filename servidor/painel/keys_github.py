"""Registro explícito de chave pública. Token utilizado só nesta operação."""
from http.client import HTTPSConnection, HTTPException as TransportError
import json
from fastapi import HTTPException
from pydantic import Field, SecretStr
from .keys_schema import Input


class GitHubAccount(Input):
    login: str = Field(pattern=r'^[a-zA-Z0-9-]{1,39}$')
    token: SecretStr


class GitHubLink(GitHubAccount):
    key: str = Field(pattern=r'^[a-f0-9]{32}$')


def request(account, path, method='GET', data=None):
    token = account.token.get_secret_value().strip()
    if not token.isascii() or not token.replace('_', '').isalnum() or len(token)>255:
        raise HTTPException(400, 'Confira o token do GitHub.')
    headers = {'Authorization': 'Bearer '+token, 'User-Agent': 'Tribo-OS',
               'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'}
    connection = HTTPSConnection('api.github.com', timeout=10)
    try:
        connection.request(method, path, json.dumps(data) if data else None, headers)
        response = connection.getresponse()
        if response.status == 204 or (method == 'DELETE' and response.status == 404):
            return None
        if response.status not in (200, 201):
            raise HTTPException(422, 'GitHub HTTP %d. Confira o token, a permissão Git SSH keys e se a chave já pertence a outra conta.' % response.status)
        return json.loads(response.read(2_000_000))
    except (TransportError, OSError, ValueError):
        raise HTTPException(502, 'Não foi possível consultar o GitHub com segurança.') from None
    finally:
        connection.close()


def check_account(account):
    login = request(account, '/user')['login']
    if login.lower() != account.login.lower():
        raise HTTPException(409, 'O token pertence a outra conta.')
    return login


def register(account, public, name):
    login = check_account(account)
    key = ' '.join(public.split()[:2])
    for page in range(1, 11):
        entries = request(account, f'/user/keys?per_page=100&page={page}')
        for entry in entries:
            if entry['key'].split()[:2] == key.split():
                return login, str(entry['id']), False
        if len(entries) < 100:
            break
    else:
        raise HTTPException(409, 'Confira as chaves da conta no GitHub.')
    entry = request(account, '/user/keys', 'POST', {'title':'Tribo OS · '+name, 'key':key})
    if entry['key'].split()[:2] != key.split():
        raise HTTPException(502, 'O GitHub devolveu outra chave. Confira a conta.')
    return login, str(entry['id']), True


class Unlock(Input):
    password: SecretStr


# https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints
ED25519 = 'SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU'


def verify_ssh(encrypted, algorithm, password, expected):
    import io
    import re
    import socket
    import paramiko
    kind = paramiko.Ed25519Key if algorithm == 'Ed25519' else paramiko.RSAKey
    try:
        identity = kind.from_private_key(io.StringIO(encrypted.decode('ascii')), password=password.get_secret_value())
    except (ValueError, UnicodeError, TypeError, paramiko.SSHException):
        raise HTTPException(422, 'Confira a frase secreta da identidade.') from None
    try:
        with socket.create_connection(('github.com', 22), timeout=8) as sock, paramiko.Transport(sock) as transport:
            transport.get_security_options().key_types = ('ssh-ed25519',)
            transport.auth_timeout = 10
            transport.start_client(timeout=10)
            if transport.get_remote_server_key().fingerprint != ED25519:
                raise HTTPException(502, 'A impressão digital do servidor não confere. Autenticação cancelada.')
            transport.auth_publickey('git', identity)
            if not transport.is_authenticated():
                raise HTTPException(403, 'Autenticação incompleta.')
            with transport.open_session(timeout=8) as channel:
                channel.settimeout(8)
                channel.set_combine_stderr(True)
                channel.invoke_shell()
                message = bytearray()
                while len(message) < 2048:
                    block = channel.recv(1024)
                    if not block:
                        break
                    message.extend(block)
                    if b"successfully authenticated" in message:
                        break
                greeting = re.search(rb"Hi ([a-zA-Z0-9_-]+)! You've successfully authenticated", message)
                if not greeting or greeting[1].decode().lower() != expected.lower():
                    raise HTTPException(409, 'A resposta SSH não confirmou a conta selecionada.')
                return greeting[1].decode()
    except paramiko.AuthenticationException:
        raise HTTPException(403, 'O GitHub recusou esta identidade SSH.') from None
    except (paramiko.SSHException, OSError, EOFError):
        raise HTTPException(502, 'Não foi possível confirmar a conexão SSH com github.com na porta 22.') from None

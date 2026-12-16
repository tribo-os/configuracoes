"""Execute como conta sem privilégios em área descartável."""
import json,os,subprocess,sys,tempfile
from pathlib import Path

def test_backup():
    if os.geteuid()==0:
        raise RuntimeError('Execute sem privilégios.')
    script=Path(__file__).resolve().parents[1]/'servidor/painel/backup_worker.py'
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/'Documents').mkdir()
        (p/'Documents/oi.txt').write_text('teste')
        (p/'Documents/externo').symlink_to('/etc')
        payload=dict(name='test.tribo',folders=['Documents'],password='senha-local-de-teste')
        def run(op):
            result=subprocess.run([sys.executable,'-I',str(script)],input=json.dumps(dict(operation=op,**payload)),
                                  text=True,capture_output=True,check=True,cwd=p)
            return json.loads(result.stdout)
        stats=run('create')
        assert stats['skipped']==1 and stats['files']==1,stats
        payload['sha256']=stats['sha256']
        password=payload.pop('password')
        assert run('verify')['verified']
        payload['password']='errada'
        assert 'error' in run('restore')
        payload['password']=password
        (p/'Documents/oi.txt').write_text('original intacto')
        folder=run('restore')['folder']
        assert (p/folder/'Documents/oi.txt').read_text()=='teste'
        assert (p/'Documents/oi.txt').read_text()=='original intacto'
        (p/'Backups/test.tribo').write_bytes(b'corrompido')
        payload.pop('password')
        assert 'error' in run('verify')

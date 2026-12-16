from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from pydantic import ValidationError
from servidor.painel import antivirus as av, clam_vault


class Antivirus(TestCase):
    def test_path(self):
        for path in ['','@workspace/..','@workspace/etc','@system/etc','Documents/../a','/tmp/x','Music/.config','Music/a\n']:
            with self.assertRaises(ValidationError):av.Command(operation='scan',path=path)

    def test_whole_workspace(self):
        item=av.Command(operation='scan',path='@workspace')
        task=av.Task('test',item)
        with patch.object(av,'ready',return_value=True),patch.object(av,'installed',return_value=True),patch.object(Path,'is_dir',return_value=True),patch.object(task,'save'),patch.object(av.pwd,'getpwnam'),patch.object(task,'execute',return_value=0) as run:
            task.job.lines.append('Scanned files: 1')
            with patch.object(av.subprocess,'run') as mount:
                mount.return_value.stdout='tribohome/test_Music /home/test/Workspace/Music zfs rw 0 0\n/dev/da0 /home/test/Workspace/USB msdosfs rw 0 0\ntribohome/other /home/other/Workspace/Music zfs rw 0 0'
                task.scan()
            args=run.call_args.args[0]
            self.assertEqual(args[-2:],['/home/test/Workspace','/home/test/Workspace/Music'])
            self.assertIn('--recursive',args)
            self.assertIn('--follow-dir-symlinks=0',args)
            self.assertIn('--cross-fs=no',args)

    def test_vault(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'Workspace'/'Documents'
            folder.mkdir(parents=True)
            path=folder/'test.txt'
            path.write_text('original')
            def move(restore):clam_vault.move(tmp,'Documents/test.txt','a'*32,restore)
            move(False)
            self.assertFalse(path.exists())
            path.write_text('other')
            with self.assertRaises(FileExistsError):move(True)
            self.assertEqual(path.read_text(),'other')
            path.unlink()
            move(True)
            self.assertEqual(path.read_text(),'original')
            path.unlink()
            path.symlink_to('/etc/passwd')
            with self.assertRaises(ValueError):move(False)

    def test_install(self):
        task=av.Task('test',av.Command(operation='install'))
        with patch.object(task,'execute') as cmd,patch.object(task,'save'),patch.object(av,'installed',return_value=True),patch.object(task,'update') as update:
            task.install()
            self.assertEqual(cmd.call_count,4)
            self.assertEqual(cmd.call_args_list[0].args[0][1],'rquery')
            self.assertEqual(cmd.call_args_list[2].args[0][1:],[ 'install','-Uy','clamav'])
            update.assert_called_once_with(3)

    def test_two_volumes(self):
        import os
        import hashlib
        from contextlib import ExitStack
        with ExitStack() as stack:
            source=Path(stack.enter_context(TemporaryDirectory()))
            other=next((p for p in (Path.cwd(),Path('/dev/shm'),Path.home())
                        if os.access(p,os.W_OK) and p.stat().st_dev!=source.stat().st_dev),None)
            if not other:self.skipTest('Requer dois volumes graváveis')
            target=Path(stack.enter_context(TemporaryDirectory(dir=other)))
            self.assertNotEqual(source.stat().st_dev,target.stat().st_dev)
            a=os.open(source,clam_vault.FLAGS)
            b=os.open(target,clam_vault.FLAGS)
            stack.callback(os.close,a)
            stack.callback(os.close,b)
            original=source/'musica'
            isolated=target/'id'
            content=os.urandom(1048615)
            original.write_bytes(content)
            original.chmod(0o755)
            result=clam_vault.publish(a,b,'musica','id')
            self.assertEqual(result,dict(sha256=hashlib.sha256(content).hexdigest(),size=len(content)))
            self.assertFalse(original.exists())
            self.assertEqual(isolated.read_bytes(),content)
            self.assertEqual(isolated.stat().st_mode&0o777,0o600)
            original.write_bytes(b'outro')
            with self.assertRaises(FileExistsError):
                clam_vault.publish(b,a,'id','musica',result['sha256'])
            self.assertEqual(original.read_bytes(),b'outro')
            original.unlink()
            isolated.write_bytes(b'alterado')
            with self.assertRaises(clam_vault.Changed):
                clam_vault.publish(b,a,'id','musica',result['sha256'])
            self.assertEqual(list(source.iterdir()),[])
            isolated.write_bytes(content)
            clam_vault.publish(b,a,'id','musica',result['sha256'])
            self.assertEqual(original.read_bytes(),content)
            self.assertEqual(list(target.iterdir()),[])

    def test_vault_errors(self):
        import os
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'Workspace'
            root.mkdir()
            file=root/'test'
            file.write_bytes(b'test')
            move=lambda:clam_vault.move(tmp,'test','a'*32,False)
            with patch.object(os,'write',side_effect=OSError()):
                with self.assertRaises(OSError):move()
            self.assertEqual(file.read_bytes(),b'test')
            self.assertEqual(list((Path(tmp)/'.tribo-quarantine').iterdir()),[])
            os.link(file,root/'alias')
            with self.assertRaises(ValueError):move()

    def test_race_during_publication(self):
        import os
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'Workspace'
            root.mkdir()
            original=root/'sample.txt'
            original.write_bytes(b'original')
            final=Path(tmp)/'.tribo-quarantine'/('a'*32)
            sync=os.fsync

            def tamper(fd):
                if final.exists():
                    final.write_bytes(b'changed')
                sync(fd)

            with patch.object(os,'fsync',side_effect=tamper):
                with self.assertRaises(clam_vault.Changed):
                    clam_vault.move(tmp,'sample.txt','a'*32,False)
            self.assertEqual(original.read_bytes(),b'original')
            self.assertFalse(final.exists())

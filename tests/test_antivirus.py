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

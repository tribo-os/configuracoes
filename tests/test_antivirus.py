from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from pydantic import ValidationError
from servidor.painel import antivirus as av, clam_vault


class Antivirus(TestCase):
    def test_path(self):
        for path in ['','@system/etc','Documents/../a','/tmp/x','Music/.config','Music/a\n']:
            with self.assertRaises(ValidationError):av.Command(operation='scan',path=path)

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

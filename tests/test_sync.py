import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL=Path(__file__).resolve().parents[1]/'scripts/sync.py'


class Sync(unittest.TestCase):
    def test_same_revision_can_repair_install(self):
        import shutil
        root=self.p/'client'
        root.mkdir()
        shutil.copytree(TOOL.parent, root/'scripts')
        # A local Git remote and a minimal installer exercise sync without a live user home.
        (root/'scripts/install.py').write_text(
            "from pathlib import Path\nROOT=Path(__file__).resolve().parents[1]\n"
            "def require(flag, msg):\n if not flag: raise ValueError(msg)\n"
            "if __name__=='__main__': (ROOT.parent/'installed').touch()\n")
        (root/'scripts/doctor.py').write_text("from pathlib import Path\nassert Path('../installed').exists()\n")
        def git(*args):
            subprocess.run(['git','-C',str(root),*args],check=True,capture_output=True)
        git('init','-b','main')
        git('add','scripts')
        git('-c','user.name=anon','-c','user.email=anon@users.noreply.github.com','commit','-m','sync test')
        git('clone','--bare','.',str(self.p/'remote.git'))
        git('remote','add','origin',str(self.p/'remote.git'))
        sha=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD']).decode().strip()
        result=subprocess.run([sys.executable,'-B',str(root/'scripts/sync.py'),'pull','--revision',sha],
                              cwd=root,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue((self.p/'installed').exists())

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        def git(*args):
            return subprocess.check_output(['git','-C',str(self.p),*args],stderr=subprocess.PIPE).decode().strip()
        self.git=git
        git('init','-b','main')
        git('config','user.name','anon')
        git('config','user.email','anon@users.noreply.github.com')
        (self.p/'rules').mkdir()
        (self.p/'rules/core.md').write_bytes(b'core')
        git('add','rules/core.md')
        git('commit','-m','base')
        self.base=git('rev-parse','HEAD')

    def check(self,ok=True):
        self.assertTrue(TOOL.exists(),'no sync check yet')
        p=subprocess.run([sys.executable,'-B',str(TOOL),'check','--base',self.base],
                         cwd=self.p,capture_output=True,timeout=12)
        self.assertEqual(p.returncode==0,ok,(p.stdout,p.stderr))

    def test_publishable(self):
        (self.p/'rules/core.md').write_bytes(b'new version')
        self.git('commit','-am','work')
        self.check()

    def test_dirty_is_not_publishable(self):
        (self.p/'untracked.tmp').write_text('work in progress')
        self.check(False)

    def test_intermediate_private_files_not_publishable(self):
        (self.p/'settings.json').write_bytes(b'{}')
        self.git('add','settings.json')
        self.git('commit','-m','oops')
        self.git('rm','settings.json')
        self.git('commit','-m','undo')
        self.check(False)

    def test_non_anon_not_publishable(self):
        self.git('config','user.name','Real Name')
        self.git('commit','--allow-empty','-m','non-anonymous')
        self.check(False)

    def test_private_path_rejected(self):
        (self.p/'rules/core.md').write_text('/Users/'+'example/.private/token')
        self.git('commit','-am','private path')
        self.check(False)

    def test_json_secret_rejected(self):
        (self.p/'rules/core.md').write_text('{"pass'+'word": "dummyplaceholder"}')
        self.git('commit','-am','fixture')
        self.check(False)

    def test_coauthor_trailer_is_not_personal(self):
        self.git('commit','--allow-empty','-m','test\n\nCo-Authored-By: Claude Opus 5.5 <noreply'+'@anthropic.com>')
        self.check()

import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys
import extractor_setup as setup


class SetupTests(unittest.TestCase):
    def simulate(self, installed, probes, *, retry=False):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        prefix=Path(tmp.name)
        with contextlib.ExitStack() as stack:
            for p in (patch.object(sys,'prefix',str(prefix)), patch.object(sys,'base_prefix','base'),
                      patch.object(sys,'version_info',(3,13)), patch.object(sys,'argv',['setup.py']),
                      patch.object(setup,'installed',side_effect=lambda name:name in installed),
                      contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO())):
                stack.enter_context(p)
            pip=stack.enter_context(patch.object(setup,'pip'))
            run=stack.enter_context(patch.object(setup.subprocess,'run',side_effect=[subprocess.CompletedProcess([],code,'','DLL failure' if code else '') for code in probes]))
            diag=stack.enter_context(patch.object(setup,'diagnose'))
            marker=prefix/'.snowdrop-repair-attempted'
            if retry:marker.touch()
            error=None
            try:setup.main()
            except RuntimeError as exc:error=str(exc)
            return pip.call_args_list,run.call_count,diag.call_count,marker.exists(),error

    def test_healthy_environment_no_pip(self):
        calls,n,diag,marker,error=self.simulate({'PySide6-Essentials'},[0])
        self.assertEqual(calls,[]);self.assertEqual(n,1);self.assertIsNone(error)

    def test_install_and_remove_extras(self):
        calls,n,diag,marker,error=self.simulate({'PySide6-WebEngine'},[1,0])
        self.assertEqual(calls[0].args,('uninstall','-y','PySide6-WebEngine'))
        self.assertEqual(calls[1].args[:2],('install','--only-binary=:all:'))
        self.assertNotIn('--force-reinstall',calls[1].args);self.assertIsNone(error)

    def test_installed_but_broken_repair(self):
        calls,n,diag,marker,error=self.simulate({'PySide6-Essentials','shiboken6'},[1,0])
        self.assertEqual(len(calls),1);self.assertIn('--force-reinstall',calls[0].args)
        self.assertEqual(n,2);self.assertFalse(marker);self.assertIsNone(error)

    def test_fresh_install_failure_reports_and_marks(self):
        calls,n,diag,marker,error=self.simulate(set(),[1,1])
        self.assertEqual(len(calls),1);self.assertEqual(diag,1);self.assertTrue(marker)
        self.assertIn('failed after installation',error)

    def test_no_repeated_download_after_failed_repair(self):
        calls,n,diag,marker,error=self.simulate({'PySide6-Essentials'},[1],retry=True)
        self.assertEqual(calls,[]);self.assertEqual(n,1);self.assertEqual(diag,1)
        self.assertIn('--repair',error)

    def test_system_python_untouched(self):
        with patch.object(sys,'prefix','base'), patch.object(sys,'base_prefix','base'), patch.object(setup,'pip') as pip:
            with self.assertRaisesRegex(RuntimeError,'virtual environment'):
                setup.main()
            pip.assert_not_called()

    def test_pip_cache_disabled(self):
        with patch.object(setup.subprocess,'run') as run:
            setup.pip('install','--only-binary=:all:','example')
            self.assertIn('--no-cache-dir',run.call_args.args[0])
            self.assertIn('--disable-pip-version-check',run.call_args.args[0])

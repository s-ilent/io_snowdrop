import subprocess
import unittest
from unittest.mock import patch
import sys
import extractor_setup as setup


class SetupTests(unittest.TestCase):
    def test_healthy_environment_no_pip(self):
        with patch.object(sys,'prefix','venv'), patch.object(sys,'base_prefix','base'), patch.object(sys,'version_info',(3,13)), patch.object(setup,'installed',return_value=False), patch.object(setup,'pip') as pip, patch.object(setup.subprocess,'run',return_value=subprocess.CompletedProcess([],0)):
            setup.main()
            pip.assert_not_called()

    def test_install_and_remove_extras(self):
        with patch.object(sys,'prefix','venv'), patch.object(sys,'base_prefix','base'), patch.object(sys,'version_info',(3,13)), patch.object(setup,'installed',side_effect=lambda name:name=='PySide6-WebEngine'), patch.object(setup,'pip') as pip, patch.object(setup.subprocess,'run',side_effect=[subprocess.CompletedProcess([],1),subprocess.CompletedProcess([],0)]):
            setup.main()
            self.assertEqual(pip.call_args_list[0].args,('uninstall','-y','PySide6-WebEngine'))
            self.assertEqual(pip.call_args_list[1].args[:2],('install','--only-binary=:all:'))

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

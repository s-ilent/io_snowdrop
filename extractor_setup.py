"""Install only the dependencies required by the standalone extractor."""
import importlib.metadata as metadata
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EXTRAS = ('PySide6', 'PySide6-Addons', 'PySide6-WebEngine', 'PySide6-Pdf')


def installed(name):
    try:
        metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return False
    return True


def pip(*args):
    subprocess.run([sys.executable, '-m', 'pip', '--disable-pip-version-check',
                    '--no-cache-dir', *args], check=True, cwd=ROOT)


def check():
    from PySide6 import QtCore, QtGui, QtWidgets
    from PIL import Image
    if sys.version_info >= (3, 14):
        from compression import zstd
    else:
        import zstandard


def main():
    if sys.prefix == sys.base_prefix:
        raise RuntimeError('Run setup using the extractor virtual environment, not system Python.')
    if sys.version_info < (3, 10):
        raise RuntimeError('Python 3.10 or newer is required.')
    if sys.version_info >= (3, 14):
        try:
            from compression import zstd
        except ImportError as exc:
            raise RuntimeError('This Python build lacks compression.zstd; use a standard CPython distribution.') from exc
    old = [name for name in EXTRAS if installed(name)]
    if old:
        print('Removing unused Qt packages from the extractor environment:', ', '.join(old), flush=True)
        pip('uninstall', '-y', *old)
    # Use a separate process after uninstall/install: loaded Windows DLLs cannot be replaced.
    probe = [sys.executable, '-c', 'from extractor_setup import check; check()']
    if subprocess.run(probe, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        pip('install', '--only-binary=:all:', '-r', str(ROOT/'requirements-extractor.txt'))
        subprocess.run(probe, cwd=ROOT, check=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'Extractor setup failed: {exc}', file=sys.stderr)
        sys.exit(1)

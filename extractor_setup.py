"""Install or repair the standalone extractor's private environment."""
import importlib.metadata as metadata
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EXTRAS = ('PySide6', 'PySide6-Addons', 'PySide6-WebEngine', 'PySide6-Pdf')
VC_REDIST = 'https://aka.ms/vc14/vc_redist.x64.exe'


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


def diagnose():
    print(f'Python: {sys.version}; {platform.machine()}; {sys.executable}', file=sys.stderr)
    for name in ('PySide6-Essentials', 'shiboken6', 'Pillow'):
        try:
            dist = metadata.distribution(name)
            print(f'{name}: {dist.version}', file=sys.stderr)
            if sys.platform == 'win32' and name != 'Pillow':
                # Check recorded native files, not merely installed package metadata.
                missing = [str(dist.locate_file(p)) for p in (dist.files or ())
                           if p.suffix.lower() in ('.dll', '.pyd') and not dist.locate_file(p).is_file()]
                for path in missing[:12]:
                    print('Missing installed file: '+path, file=sys.stderr)
                if len(missing)>12:
                    print(f'{len(missing)-12} further native files missing', file=sys.stderr)
        except metadata.PackageNotFoundError:
            print(f'{name}: not installed', file=sys.stderr)
    if sys.platform == 'win32':
        import ctypes
        for dll in ('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll'):
            try:
                ctypes.WinDLL(dll)
            except OSError as exc:
                print(f'Runtime DLL probe: {dll}: {exc}', file=sys.stderr)
        print('If Qt cannot load, install or repair the Microsoft Visual C++ v14 Redistributable for your Python architecture.', file=sys.stderr)
        if platform.machine().lower() in ('amd64', 'x86_64') and sys.maxsize>2**32:
            print('Official x64 installer: '+VC_REDIST, file=sys.stderr)
        else:
            print('Official installers: https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist', file=sys.stderr)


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
    had_qt = installed('PySide6-Essentials') or installed('shiboken6')
    old = [name for name in EXTRAS if installed(name)]
    if old:
        print('Removing unused Qt packages from the extractor environment:', ', '.join(old), flush=True)
        pip('uninstall', '-y', *old)
    # Probe in a child: loaded Windows DLLs cannot be replaced safely.
    probe = [sys.executable, '-E', '-s', '-c', 'from extractor_setup import check; check()']
    result = subprocess.run(probe, cwd=ROOT, capture_output=True, text=True)
    if result.returncode == 0:
        return
    print(result.stderr or 'Dependency import failed.', file=sys.stderr, flush=True)
    # Installing satisfied requirements again cannot repair missing wheel files.
    # Only try the automatic repair once until the probe succeeds, to avoid
    # redownloading Qt on every launch when an OS dependency is missing.
    marker = Path(sys.prefix)/'.snowdrop-repair-attempted'
    if marker.exists() and '--repair' not in sys.argv[1:]:
        diagnose()
        raise RuntimeError('Dependency import still fails after setup. See diagnostics above; rerun launcher with --repair to retry installation.')
    args = ['install', '--only-binary=:all:']
    if had_qt:
        print('Repairing installed extractor packages (force reinstall of binary wheels).', flush=True)
        args.append('--force-reinstall')
    pip(*args, '-r', str(ROOT/'requirements-extractor.txt'))
    result = subprocess.run(probe, cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        marker.touch()
        print(result.stderr or 'Dependency import failed after installation.', file=sys.stderr)
        diagnose()
        raise RuntimeError('Dependency import failed after installation; see diagnostics above.')
    marker.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(f'Extractor setup failed: {exc}', file=sys.stderr)
        sys.exit(1)

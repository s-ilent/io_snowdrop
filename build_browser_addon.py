"""Build a source-only Blender addon or a Windows x64 wheel-backed extension.

No network access, no dependency installation, and no game assets packaged.
Output defaults to the current working directory.
"""
import argparse
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

from io_snowdrop import bl_info

ROOT = Path(__file__).resolve().parent
VERSION = '.'.join(map(str,bl_info['version']))
MANIFEST = '''schema_version = "1.0.0"
id = "io_snowdrop"
version = "{version}"
name = "Snowdrop Blender Tools"
tagline = "Browse Snowdrop archives and import character models"
maintainer = "Snowdrop Tools contributors"
type = "add-on"
blender_version_min = "4.5.0"
license = ["SPDX:GPL-3.0-or-later"]
platforms = ["windows-x64"]
wheels = ["./wheels/{wheel}"]

[permissions]
files = "Read local game archives and write extracted resource cache"
'''


def package_files():
    package = ROOT/'io_snowdrop'
    required = ('__init__.py', 'profiles/legacy_rayman.json')
    if not all((package/name).is_file() for name in required):
        raise ValueError('Addon entry point or preview profile missing')
    files = sorted(path for path in package.rglob('*')
                   if path.is_file() and path.suffix in ('.py','.json')
                   and '__pycache__' not in path.parts)
    if any(path.is_symlink() or not path.resolve().is_relative_to(package.resolve()) for path in files):
        raise ValueError('Addon package contains a linked file')
    return [(path.relative_to(package).as_posix(),path) for path in files]


def write_member(archive, name, data, compression=ZIP_DEFLATED):
    # Stable archive order and metadata, independent of checkout timestamps.
    info = ZipInfo(name, date_time=(1980,1,1,0,0,0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info,data,compress_type=compression)


def write_package(output, wheel=None):
    files = package_files()
    output = Path(output).resolve()
    if output.is_relative_to((ROOT/'io_snowdrop').resolve()):
        raise ValueError('Output ZIP must be outside the addon source directory')
    if output == wheel:
        raise ValueError('Output must not replace the wheel')
    output.parent.mkdir(parents=True,exist_ok=True)
    prefix = '' if wheel else 'io_snowdrop/'
    # Exclusive creation: never overwrite a prior package or the input wheel.
    with ZipFile(output,'x',compression=ZIP_DEFLATED) as z:
        if wheel:
            write_member(z,'blender_manifest.toml',MANIFEST.format(wheel=wheel.name,version=VERSION))
        for name,path in files:
            write_member(z,prefix+name,path.read_bytes())
        write_member(z,prefix+'LICENSE',(ROOT/'LICENSE').read_bytes())
        if wheel:
            write_member(z,'wheels/'+wheel.name,wheel.read_bytes(),ZIP_STORED)
    return output


def build_source(output):
    """Legacy Install from Disk ZIP; archive access needs an available Zstandard backend."""
    return write_package(output)


def build(wheel, output):
    wheel = Path(wheel).resolve()
    if not re.fullmatch(r'zstandard-[A-Za-z0-9_.]+-cp311-cp311-win_amd64\.whl', wheel.name):
        raise ValueError('Provide a zstandard CPython 3.11 Windows x64 binary wheel')
    with ZipFile(wheel) as z:
        if not any(n.startswith('zstandard/') and n.endswith('.pyd') for n in z.namelist()):
            raise ValueError('Wheel has no Zstandard extension module')
    return write_package(output,wheel)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel',type=Path,nargs='?',help='CPython 3.11 Windows x64 Zstandard wheel; omit for source-only ZIP')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.wheel:
        print(build(args.wheel,args.output or Path(f'snowdrop-browser-{VERSION}-win64.zip')))
    else:
        print(build_source(args.output or Path(f'snowdrop-blender-tools-{VERSION}.zip')))


if __name__=='__main__':main()

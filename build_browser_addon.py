"""Build a local Blender 4.5 Windows x64 extension using a supplied Zstandard wheel.

No network access, no dependency installation, and no game assets packaged.
Output defaults to the current working directory.
"""
import argparse
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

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


def build(wheel, output):
    wheel = Path(wheel).resolve()
    if not re.fullmatch(r'zstandard-[A-Za-z0-9_.]+-cp311-cp311-win_amd64\.whl', wheel.name):
        raise ValueError('Provide a zstandard CPython 3.11 Windows x64 binary wheel')
    with ZipFile(wheel) as z:
        if not any(n.startswith('zstandard/') and n.endswith('.pyd') for n in z.namelist()):
            raise ValueError('Wheel has no Zstandard extension module')
    package = ROOT/'io_snowdrop'
    output = Path(output).resolve()
    if output == wheel:
        raise ValueError('Output must not replace the wheel')
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'x',compression=ZIP_DEFLATED) as z:
        z.writestr('blender_manifest.toml',MANIFEST.format(wheel=wheel.name,version=VERSION))
        for path in sorted(package.rglob('*')):
            if path.is_file() and path.suffix in ('.py','.json') and '__pycache__' not in path.parts:
                z.write(path,path.relative_to(package).as_posix())
        z.write(ROOT/'LICENSE','LICENSE')
        z.write(wheel,'wheels/'+wheel.name,compress_type=ZIP_STORED)
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel',type=Path)
    parser.add_argument('--output',type=Path,default=Path(f'snowdrop-browser-{VERSION}-win64.zip'))
    args=parser.parse_args()
    print(build(args.wheel,args.output))


if __name__=='__main__':main()

"""Build small release archives from the current commit, never from user state."""
import argparse
import gzip
import hashlib
import io
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = {'.gitattributes', '.gitignore', 'requirements-dev.txt', 'CONTRIBUTING.md'}


def runtime_file(name, linux):
    if name in DEV or name.startswith(('.github/', 'tests/', 'tools/')):
        return not linux and name in {'tools/setup-windows.cmd', 'tools/windows-py312.lock'}
    if name == 'FolioArc.command':
        return False
    return not name.endswith('.cmd') if linux else name != 'FolioArc.sh'


def build(output):
    tree = subprocess.check_output(['git', 'archive', '--format=tar', 'HEAD'], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(tree)) as archive:
        files = {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}
    version = re.fullmatch(rb'VERSION = "(\d+[.]\d+[.]\d+)"\s*', files['folioarc/scripts/version.py'])[1].decode()
    base = 'FolioArc-' + version
    output.mkdir(parents=True, exist_ok=True)
    linux = output / (base + '-linux-x64.tar.gz')
    windows = output / (base + '-windows-x64.zip')
    manifest = output / 'SHA256SUMS.txt'
    with linux.open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
        with tarfile.open(mode='w|', fileobj=gz) as tar:
            for name, data in sorted(files.items()):
                if runtime_file(name, True):
                    item = tarfile.TarInfo(f'{base}/{name}')
                    item.mode = 0o755 if name == 'FolioArc.sh' else 0o644
                    item.size = len(data)
                    tar.addfile(item, io.BytesIO(data))
    with zipfile.ZipFile(windows, 'x') as archive:
        for name, data in sorted(files.items()):
            if runtime_file(name, False):
                item = zipfile.ZipInfo(f'{base}/{name}')
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                if name.endswith('.cmd'):
                    data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    with manifest.open('x', encoding='ascii', newline='\n') as out:
        for path in (linux, windows):
            out.write(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n')
    print(manifest.read_text('ascii'), end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)

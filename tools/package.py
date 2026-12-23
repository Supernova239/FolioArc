"""Build release archives from the current commit, never from user state."""
import argparse
import gzip
import hashlib
import io
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = {'.gitattributes', '.gitignore', 'requirements-dev.txt', 'CONTRIBUTING.md'}


def runtime_file(name, linux):
    if name in {'tools/linux-runtime.lock', 'tools/linux-py312.lock'}:
        return linux
    if name.startswith('offline/'):
        return True
    if name in DEV or name.startswith(('.github/', 'tests/', 'tools/')):
        return not linux and name in {'tools/setup-windows.cmd', 'tools/windows-py312.lock','tools/windows-runtime.lock'}
    if name == 'FolioArc.command':
        return False
    return not name.endswith('.cmd') if linux else name != 'FolioArc.sh'


def add_offline(files, platform):
    # Resolve once on the oldest supported glibc ABI and verify every byte against HEAD.
    expected, url = files[f'tools/{platform}-runtime.lock'].decode('ascii').split()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        archive = root / 'python.tar.gz'
        subprocess.run(['curl', '--proto', '=https', '--proto-redir', '=https',
                        '-fsSL', '--retry', '3', url, '-o', archive], check=True)
        data = archive.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Linux runtime checksum mismatch')
        files['offline/python.tar.gz'] = data
        lock = root / 'wheels.lock'
        lock.write_bytes(files[f'tools/{platform}-py312.lock'])
        dest = root / 'wheels'
        platforms = [f'manylinux_2_{i}_x86_64' for i in range(31, 4, -1)]
        platforms.extend(['manylinux2014_x86_64', 'manylinux2010_x86_64', 'manylinux1_x86_64'])
        if platform == 'windows':
            platforms = ['win_amd64']
        subprocess.run([sys.executable, '-I', '-m', 'pip', '--isolated', 'download',
                        '--disable-pip-version-check', '--index-url', 'https://pypi.org/simple',
                        '--only-binary=:all:', '--require-hashes', '--python-version', '3.12',
                        '--implementation', 'cp', '--abi', 'cp312', '--no-deps',
                        *['--platform=' + p for p in platforms], '-r', lock, '-d', dest], check=True)
        # A lock may contain several platform hashes per distribution.
        hashes = set(re.findall(rb'--hash=sha256:([a-f0-9]{64})', lock.read_bytes()))
        expected_count = len(re.findall(rb'(?m)^[a-zA-Z0-9_.-]+==', lock.read_bytes()))
        count = 0
        for wheel in dest.glob('*.whl'):
            data = wheel.read_bytes()
            hashes.remove(hashlib.sha256(data).hexdigest().encode())
            files['offline/wheels/' + wheel.name] = data
            count += 1
        if not count or count != expected_count:
            raise ValueError(f'Incomplete {platform} wheel set')


def build(output):
    tree = subprocess.check_output(['git', 'archive', '--format=tar', 'HEAD'], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(tree)) as archive:
        files = {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}
    version = re.fullmatch(rb'VERSION = "(\d+[.]\d+[.]\d+)"\s*', files['folioarc/scripts/version.py'])[1].decode()
    add_offline(files, 'linux')
    base = 'FolioArc-' + version
    output.mkdir(parents=True, exist_ok=True)
    linux = output / (base + '-linux-x64.tar.gz')
    windows = output / (base + '-windows-x64.zip')
    manifest = output / 'SHA256SUMS.txt'
    with linux.open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, compresslevel=1, mode='wb', mtime=0) as gz:
        with tarfile.open(mode='w|', fileobj=gz) as tar:
            for name, data in sorted(files.items()):
                if runtime_file(name, True):
                    item = tarfile.TarInfo(f'{base}/{name}')
                    item.mode = 0o755 if name == 'FolioArc.sh' else 0o644
                    item.size = len(data)
                    tar.addfile(item, io.BytesIO(data))
    files = {name: data for name, data in files.items() if not name.startswith('offline/')}
    add_offline(files, 'windows')
    with zipfile.ZipFile(windows, 'x') as archive:
        for name, data in sorted(files.items()):
            if runtime_file(name, False):
                item = zipfile.ZipInfo(f'{base}/{name}')
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                if name.endswith('.cmd'):
                    data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                archive.writestr(item, data, compress_type=zipfile.ZIP_STORED if name.startswith('offline/') else zipfile.ZIP_DEFLATED)
    with manifest.open('x', encoding='ascii', newline='\n') as out:
        for path in (linux, windows):
            out.write(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n')
    print(manifest.read_text('ascii'), end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)

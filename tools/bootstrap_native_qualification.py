#!/usr/bin/env python3
"""Provision reviewed native archives before offline synthetic qualification.

Only existing project runtime versions are provisioned. No research source is
acquired. GDAL/PROJ and the CPython estimator environment must already exist;
this script inventories their actual bytes and verifies the frozen runtime.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from pin_runtime import digest, pin
from qualify_native_suite import outside_git, save

ARCHIVES = {
    'osrm.tar.gz': (
        'https://github.com/Project-OSRM/osrm-backend/releases/download/v26.6.5/node_osrm-v26.6.5-8-linux-x64-Release.tar.gz',
        '09c2793cb1fbbe343fc3807a3833b524b6b80905ea2b9ad778cc5a9ddf181813'),
    'node.tar.xz': (
        'https://nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz',
        'e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17'),
    'duckdb.whl': (
        'https://files.pythonhosted.org/packages/6a/a4/402c39041ccd4a0f6fac4e63ae42215a42d11336bace1278c48541febdf8/duckdb_cli-2.0.1-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
        '44131cf22c717febcb9bb9f1ae117690f1e2ff6947a3154150ddf2ad40d8b31b'),
    'spatial.whl': (
        'https://files.pythonhosted.org/packages/33/57/3694a6d3a3d873c49bc4a3fd3858b25e7355dca9fd94d43c39945831c6f1/duckdb_core_ext_spatial-2.0.1-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl',
        '3758cfd6c962f30711a553a735c0559804c802943c75381f3a2eeb0cbcb0d2a2'),
}
OSRM_MEMBERS = ('osrm-extract', 'osrm-partition', 'osrm-customize', 'node_osrm.node')


def acquire(name, cache, context):
    url, expected = ARCHIVES[name]
    path = cache / name
    if not path.exists():
        with urllib.request.urlopen(url, context=context, timeout=120) as response, path.open('xb') as output:
            shutil.copyfileobj(response, output)
    if digest(path) != expected:
        raise ValueError('Native archive checksum mismatch: ' + name)
    return path


def extract_member(archive, member, destination):
    """Extract one reviewed regular member, never an archive-supplied path."""
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as source:
            entry = source.getinfo(member)
            if entry.is_dir() or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Expected regular native archive member')
            with source.open(entry) as input_stream, destination.open('xb') as output:
                shutil.copyfileobj(input_stream, output)
    else:
        with tarfile.open(archive) as source:
            entry = source.getmember(member)
            if not entry.isfile():
                raise ValueError('Expected regular native archive member')
            with source.extractfile(entry) as input_stream, destination.open('xb') as output:
                shutil.copyfileobj(input_stream, output)
    destination.chmod(0o755)


def checked(command):
    result = subprocess.run(list(map(str, command)), capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise RuntimeError('Native bootstrap command failed: ' + result.stderr)
    return result.stdout.strip()


def provision(args):
    if sys.version_info[:3] != (3, 15, 1) or (platform.system(), platform.machine()) != ('Linux', 'x86_64'):
        raise ValueError('Provisioning requires the declared CPython 3.15.1 Linux x86_64 environment')
    output = outside_git(args.output)
    output.mkdir(parents=True, exist_ok=False)
    cache = outside_git(args.cache_dir) if args.cache_dir else output / 'downloads'
    cache.mkdir(parents=True, exist_ok=True)
    context = ssl.create_default_context(cafile=str(args.ca_file) if args.ca_file else None)
    receipt = {'schema_version': 'native-bootstrap-1.0.0', 'status': 'failed',
               'started_at': datetime.now(timezone.utc).isoformat(), 'archives': {},
               'scientific_admission_granted': False, 'publication_authorised': False,
               'source_acquisition': False}
    try:
        for name in ARCHIVES:
            archive = acquire(name, cache, context)
            receipt['archives'][name] = {'url': ARCHIVES[name][0], 'sha256': digest(archive)}
        for member in OSRM_MEMBERS:
            extract_member(cache / 'osrm.tar.gz', 'binding_napi_v8/' + member, output / member)
        extract_member(cache / 'node.tar.xz', 'node-v24.24.0-linux-x64/bin/node', output / 'node')
        extract_member(cache / 'duckdb.whl', 'duckdb_cli/duckdb', output / 'duckdb')
        extract_member(cache / 'spatial.whl',
                       'duckdb_core_ext_spatial-2.0.1.data/platlib/.duckdb_extensions/v2.0.1/linux_amd64/spatial.duckdb_extension',
                       output / 'spatial.duckdb_extension')
        if checked([output / 'node', '--version']) != 'v24.24.0':
            raise ValueError('Node version differs from reviewed runtime')
        if checked([output / 'osrm-extract', '--version']) != 'v26.6.5':
            raise ValueError('OSRM version differs from reviewed runtime')
        gdal = json.loads(checked(['/usr/bin/python3', '-c',
            'import json; from osgeo import gdal,osr; print(json.dumps({"gdal":gdal.VersionInfo("RELEASE_NAME"),"proj":[osr.GetPROJVersionMajor(),osr.GetPROJVersionMinor(),osr.GetPROJVersionMicro()]}))']))
        if gdal != {'gdal': '3.10.3', 'proj': [9, 6, 0]}:
            raise ValueError('GDAL/PROJ runtime differs from reviewed qualification versions')
        runtime = output / 'runtime.json'
        command = [sys.executable, '-I', '-B', ROOT / 'tools/pin_runtime.py',
                   '--duckdb', output / 'duckdb', '--spatial', output / 'spatial.duckdb_extension',
                   '--osrm-dir', output, '--node', output / 'node', '--output', runtime]
        if shutil.which('projinfo'):
            command.extend(['--projinfo', shutil.which('projinfo')])
        checked(command)
        config = json.loads(runtime.read_text())
        for name in ('gdalinfo', 'gdal_translate'):
            config['tools'][name] = pin(shutil.which(name), '3.10.3')
        gzip = shutil.which('gzip')
        config['tools']['gzip'] = pin(gzip, checked([gzip, '--version']).splitlines()[0].removeprefix('gzip '))
        python = Path(sys.executable).resolve(strict=True)
        # Resolving a venv symlink would discard its installed estimator packages.
        if sys.prefix != sys.base_prefix and python.parent.parent != Path(sys.prefix):
            raise ValueError('Use a venv created with --copies; a canonical interpreter path must retain its estimator environment')
        config['tools']['outcomes_python'] = pin(python, '3.15.1')
        config['tools']['outcomes_estimator'] = pin(ROOT / 'tools/outcomes_estimator.py', 'outcomes-estimator-1')
        config['tools']['python3'] = pin(python, '3.15.1')
        for name in ('outcomes-source-extract', 'medicare-source-extract'):
            config['tools'][name] = pin(ROOT / 'tools' / (name.replace('-', '_') + '.py'), 'repository-versioned')
        libraries = {item['path']: item for item in config['native_libraries']}
        for path in [config['spatial']['path'], *[v['path'] for v in config['tools'].values()]]:
            linked = subprocess.run(['ldd', path], capture_output=True, text=True, timeout=30)
            if 'not found' in linked.stdout:
                raise ValueError('Missing native library for ' + path)
            for name in re.findall(r'(?:=>\s+)?(/[^\s()]+)', linked.stdout):
                file = Path(name).resolve()
                if file.is_file():
                    libraries[str(file)] = {'path': str(file), 'sha256': digest(file)}
        config['native_libraries'] = [libraries[name] for name in sorted(libraries)]
        save(runtime, config)
        result = json.loads(checked([args.binary.resolve(strict=True), '--runtime', runtime, '--offline', 'manifest', 'verify']))
        save(output / 'runtime-verification.json', result)
        receipt.update(status='pinned_and_runtime_verified', runtime={'path': str(runtime), 'sha256': digest(runtime)},
                       python=pin(python, '3.15.1'), gdal=gdal,
                       binary=pin(args.binary, 'observed_existing_binary'),
                       native_family_qualification='separate required gate')
    except Exception as error:
        receipt['error'] = repr(error)
        raise
    finally:
        receipt['completed_at'] = datetime.now(timezone.utc).isoformat()
        save(output / 'bootstrap-receipt.json', receipt)
    return runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache-dir', type=Path)
    parser.add_argument('--ca-file', type=Path)
    runtime = provision(parser.parse_args())
    print(json.dumps({'status': 'pinned_and_runtime_verified', 'runtime': str(runtime)}))


if __name__ == '__main__':
    main()

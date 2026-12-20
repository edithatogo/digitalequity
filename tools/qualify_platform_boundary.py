#!/usr/bin/env python3
"""Record actual macOS/Windows refusal without claiming native support."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualify_native_suite import outside_git, save, sha

REFUSAL = 'offline execution is qualified only on Linux x86_64; no silent unguarded fallback'


def require_refusal(result):
    if result.returncode != 1 or result.stdout.strip():
        raise ValueError('Expected structured platform refusal, not success, usage failure or crash')
    error = json.loads(result.stderr)
    if error != {'status': 'failed', 'error': REFUSAL}:
        raise ValueError('CLI did not refuse at the explicit unsupported platform boundary')


def execute(args):
    if sys.version_info[:3] != (3, 15, 1):
        raise ValueError('Platform qualification requires CPython 3.15.1')
    observed = platform.system()
    if observed not in {'Darwin', 'Windows'}:
        raise ValueError('This driver records macOS/Windows refusal only')
    output = outside_git(args.output)
    output.mkdir(parents=True, exist_ok=False)
    binary = args.binary.resolve(strict=True)
    identity = {'path': str(binary), 'sha256': sha(binary)}
    source_commit = subprocess.check_output(
        ['git', '-C', str(Path(__file__).resolve().parents[1]), 'rev-parse', 'HEAD'], text=True).strip()
    if source_commit != args.source_commit:
        raise ValueError('Selected source commit differs from the observed checkout')
    receipt = {'schema_version': 'platform-refusal-1.0.0', 'status': 'failed',
               'operating_system': observed, 'platform': platform.platform(), 'machine': platform.machine(),
               'started_at': datetime.now(timezone.utc).isoformat(), 'binary': identity,
               'source_commit': source_commit, 'checks': [], 'native_runtime_qualified': False,
               'scientific_admission_granted': False, 'publication_authorised': False,
               'scope': 'Actual explicit unsupported-platform refusal; not native producer or medallion qualification'}
    target = output / 'must-remain-absent.json'
    commands = [ ['offline-probe'], ['contracts', 'validate', '--fixture', 'minimal'],
                 ['--offline', 'medallion', 'snapshot', '--inventory', str(output / 'unread-input.json'),
                  '--expected-sha256', '0' * 64, '--output', str(target)] ]
    try:
        for arguments in commands:
            command = [str(binary), *arguments]
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
            item = {'command': command, 'returncode': result.returncode,
                    'stdout': result.stdout, 'stderr': result.stderr, 'status': 'failed'}
            receipt['checks'].append(item)
            require_refusal(result)
            if target.exists():
                raise ValueError('Refused platform left a partial catalogue')
            item['status'] = 'passed'
        if sha(binary) != identity['sha256']:
            raise ValueError('Binary changed during platform observation')
        receipt['status'] = 'passed'
    except Exception as error:
        receipt['error'] = repr(error)
        raise
    finally:
        receipt['completed_at'] = datetime.now(timezone.utc).isoformat()
        save(output / 'qualification.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--output', type=Path, required=True)
    result = execute(parser.parse_args())
    print(json.dumps({'status': result['status'], 'native_runtime_qualified': False,
                      'scope': result['scope']}))


if __name__ == '__main__':
    main()

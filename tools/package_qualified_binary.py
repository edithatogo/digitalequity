#!/usr/bin/env python3
"""Retain an already-tested CI binary and exact source/build identities."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def output(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


if __name__ == '__main__':
    assert not output('git', 'status', '--porcelain', '--untracked-files=no')
    destination = ROOT / 'qualified-binary'
    destination.mkdir(exist_ok=False)
    binary = destination / 'dhe'
    shutil.copyfile(ROOT / 'target/debug/dhe', binary)
    binary.chmod(0o755)
    parity = ROOT / 'qualified-indoor-contracts.json'
    assert json.loads(parity.read_text())['status'] == 'passed'
    shutil.copyfile(parity, destination / parity.name)
    receipt = {
        'schema_version': '1.0.0',
        'purpose': 'Contract-tested Rust binary for separately pinned offline native qualification.',
        'code_commit': output('git', 'rev-parse', 'HEAD'),
        'source_tree': output('git', 'rev-parse', 'HEAD^{tree}'),
        'build_source_dirty': False,
        'binary': binary.name,
        'binary_sha256': sha(binary),
        'cargo_lock_sha256': sha(ROOT / 'Cargo.lock'),
        'rustc': output('rustc', '-Vv'),
        'cargo': output('cargo', '-V'),
        'platform': output('uname', '-sm'),
        'workflow_run_id': os.environ.get('GITHUB_RUN_ID'),
        'workflow_run_attempt': os.environ.get('GITHUB_RUN_ATTEMPT'),
        'build_environment': {key: os.environ.get(key) for key in [
            'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL',
            'CARGO_PROFILE_DEV_DEBUG', 'CARGO_PROFILE_TEST_DEBUG']},
        'gates': ['cargo fmt --all -- --check', 'cargo test --locked --offline --lib',
                  'cargo clippy --locked --offline --all-targets -- -D warnings',
                  'cargo build --locked --offline', 'independent Python contracts and Rust CLI parity'],
        'native_runtime_qualification': 'separate required gate; not established by this artifact',
    }
    (destination / 'build-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))

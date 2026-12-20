#!/usr/bin/env python3
"""Retain an already-tested CI binary and exact source/build identities."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_readiness import strict_json
from verify import (no_symlink_components, plan as verification_plan,
                    selected_profiles, source_identity)

ROOT = Path(__file__).resolve().parents[1]

# Independently pin the numeric cases exercised by check_indoor_contracts.py.
LEXICAL_CASES = {'-0': False, '0': True, '-0.0': True, '18446744073709551616': False,
                 '-9223372036854775809': False, '1e20': True}


def output(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_cli_status(raw, expected):
    message = json.loads(raw) if isinstance(raw, str) else None
    if not isinstance(message, dict) or message.get('status') != expected:
        raise ValueError('indoor CLI status disagrees with the reported result')


def validate_outcome(accepted, code, stderr):
    # The CLI returns 1 with a structured failure for an expected rejection.
    # A crash or usage error is not a successful negative test.
    if (type(accepted) is not bool or type(code) is not int or code != (0 if accepted else 1)):
        raise ValueError('indoor CLI outcome disagrees with the expected decision')
    if not accepted:
        require_cli_status(stderr, 'failed')


def validate_parity(parity, binary, revision):
    receipt = strict_json(parity)
    if (not isinstance(receipt, dict) or receipt.get('status') != 'passed'
            or receipt.get('binary_sha256') != sha(binary)
            or receipt.get('oracle_checkout_commit') != revision):
        raise ValueError('indoor parity receipt does not qualify this binary and source commit')
    for field in ('python_test_count', 'native_decision_count'):
        if type(receipt.get(field)) is not int or receipt[field] <= 0:
            raise ValueError(f'missing or invalid indoor parity {field}')
    decisions = receipt.get('decisions')
    if not isinstance(decisions, list) or len(decisions) != receipt['native_decision_count']:
        raise ValueError('indoor parity decision count mismatch')
    for row in decisions:
        if (not isinstance(row, dict) or not isinstance(row.get('test'), str)
                or not row['test'].strip() or not isinstance(row.get('input_sha256'), str)
                or not re.fullmatch('[a-f0-9]{64}', row['input_sha256'])):
            raise ValueError('missing indoor decision identity')
        validate_outcome(row.get('python_accept'), row.get('rust_returncode'), row.get('rust_stderr'))
    if {row['python_accept'] for row in decisions} != {True, False}:
        raise ValueError('indoor parity requires acceptance and rejection cases')

    remaining = LEXICAL_CASES.copy()
    checks = receipt.get('lexical_checks')
    if not isinstance(checks, list) or len(checks) != len(remaining):
        raise ValueError('incomplete indoor numeric probes')
    for row in checks:
        if (not isinstance(row, dict) or row.get('passed') is not True
                or not isinstance(row.get('token'), str) or row['token'] not in remaining):
            raise ValueError('failed, unknown or repeated indoor numeric probe')
        accepted = remaining.pop(row['token'])
        if row.get('accepted_expected') is not accepted:
            raise ValueError('incorrect expected indoor numeric result')
        validate_outcome(accepted, row.get('returncode'), row.get('stderr'))

    smoke = receipt.get('fixture_alias')
    if not isinstance(smoke, dict) or type(smoke.get('returncode')) is not int or smoke['returncode'] != 0:
        raise ValueError('indoor fixture smoke check did not pass')
    require_cli_status(smoke.get('stdout'), 'passed')


PARITY = 'qualified-indoor-contracts.json'
VERIFICATION = 'verification'
VERIFICATION_RECEIPT = 'verification-receipt.json'
LICENCE_SHA256 = 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'
SCOPE = 'separate required gate; not established by this artifact'


def validate_verification(directory, parity, revision, *, original_commands=False):
    """Bind the complete passing software run; this is not a build attestation."""
    directory = no_symlink_components(directory)
    parity = no_symlink_components(parity)
    receipt = strict_json(no_symlink_components(directory / VERIFICATION_RECEIPT))
    manifest = strict_json(no_symlink_components(directory / 'manifest.json'))
    try:
        timestamp = datetime.fromisoformat(receipt['generated_at'])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError('verification timestamp is missing or invalid') from exc
    if timestamp.utcoffset() is None:
        raise ValueError('verification timestamp requires a timezone')
    identity = source_identity(ROOT)
    if (type(receipt.get('schema_version')) is not int or receipt['schema_version'] != 1
            or type(manifest.get('schema_version')) is not int or manifest['schema_version'] != 1
            or receipt.get('repository') != 'edithatogo/digitalequity'
            or manifest.get('repository') != receipt['repository']
            or manifest.get('native_runtime_qualified') is not False
            or manifest.get('scientific_acceptance') is not False
            or receipt.get('revision') != revision or receipt.get('result') != 'pass'
            or identity['dirty'] or identity['untracked_paths']
            or manifest.get('source_before') != identity
            or manifest.get('source_after') != identity):
        raise ValueError('verification must pass on this exact clean source checkout')
    profiles = manifest.get('profiles')
    if (not isinstance(profiles, list) or not all(isinstance(p, str) for p in profiles)
            or 'contracts' not in profiles or list(selected_profiles(profiles)) != profiles):
        raise ValueError('complete contracts verification is required')
    plan = verification_plan(ROOT, directory, tuple(profiles))
    checks = receipt.get('checks')
    names = ['source/identity', *(check.name for check in plan), 'source/unchanged']
    if (not isinstance(checks, list) or any(not isinstance(row, dict) for row in checks)
            or [row.get('name') for row in checks] != names
            or any(row.get('result') != 'pass' for row in checks)):
        raise ValueError('verification omitted or did not pass a required check')
    commands = manifest.get('commands')
    if not isinstance(commands, list) or len(commands) != len(plan):
        raise ValueError('verification command inventory is incomplete')
    required = {'manifest.json'}
    for index, (check, command, result) in enumerate(zip(plan, commands, checks[1:-1])):
        log = f'{index:02d}-' + re.sub(r'[^A-Za-z0-9_.-]', '-', check.name) + '.log'
        if (not isinstance(command, dict) or command.get('name') != check.name
                or type(command.get('exit_code')) is not int or command['exit_code'] != 0
                or command.get('reason') is not None
                or command.get('dependencies') != list(check.dependencies)
                or result.get('evidence') != log
                or (original_commands and (command.get('command') != list(check.command)
                    or command.get('environment') != dict(check.environment)
                    or command.get('timeout_seconds') != check.timeout_seconds))):
            raise ValueError('verification command disagrees with its required check')
        required.update((log, *check.outputs))
    artifacts = receipt.get('artifacts')
    if (not isinstance(artifacts, list) or any(not isinstance(row, dict) for row in artifacts)
            or any(not isinstance(row.get('path'), str) or row['path'] not in required
                   for row in artifacts)
            or len(artifacts) != len(required) or {row['path'] for row in artifacts} != required):
        raise ValueError('verification artifact inventory is incomplete or repeated')
    if {path.name for path in directory.iterdir()} != required | {VERIFICATION_RECEIPT}:
        raise ValueError('unexpected verification directory member')
    for row in artifacts:
        path = no_symlink_components(directory / row['path'])
        if not path.is_file() or sha(path) != row.get('sha256'):
            raise ValueError('verification artifact differs from its recorded digest')
    if sha(directory / PARITY) != sha(parity):
        raise ValueError('packaged parity differs from the complete verification run')
    return required | {VERIFICATION_RECEIPT}


def verify(destination, expected_digest):
    """Replay identity without executing the supplied binary or trusting its metadata."""
    destination = no_symlink_components(destination)
    manifest = destination / 'build-receipt.json'
    no_symlink_components(manifest)
    if sha(manifest) != expected_digest:
        raise ValueError('build receipt differs from separately retained digest')
    receipt = strict_json(manifest)
    version = receipt.get('schema_version')
    if version not in ('1.1.0', '1.2.0'):
        raise ValueError('unsupported build receipt version')
    members = {'build-receipt.json', 'dhe', 'LICENSE', PARITY}
    if version == '1.2.0':
        members.add(VERIFICATION)
    if ({p.name for p in destination.iterdir()} != members
            or any(p.is_symlink() or not (p.is_dir() if p.name == VERIFICATION else p.is_file())
                   for p in destination.iterdir())):
        raise ValueError('unexpected or indirect package member')
    revision = output('git', 'rev-parse', 'HEAD')
    expected = {
        'code_commit': revision, 'source_tree': output('git', 'rev-parse', 'HEAD^{tree}'),
        'binary': 'dhe', 'binary_sha256': sha(destination / 'dhe'),
        'parity_sha256': sha(destination / PARITY), 'code_licence': 'Apache-2.0',
        'licence_sha256': LICENCE_SHA256, 'native_runtime_qualification': SCOPE,
        'cargo_lock_sha256': hashlib.sha256(subprocess.check_output(
            ['git', 'show', 'HEAD:Cargo.lock'], cwd=ROOT)).hexdigest(),
    }
    if (any(receipt.get(k) != value for k, value in expected.items())
            or receipt.get('build_source_dirty') is not False
            or sha(destination / 'LICENSE') != LICENCE_SHA256):
        raise ValueError('package differs from the qualified source or payload')
    validate_parity(destination / PARITY, destination / 'dhe', revision)
    if version == '1.2.0':
        evidence = destination / VERIFICATION
        if (sha(evidence / VERIFICATION_RECEIPT) != receipt.get('verification_receipt_sha256')
                or sha(evidence / 'manifest.json') != receipt.get('verification_manifest_sha256')):
            raise ValueError('retained verification differs from the packaged run')
        validate_verification(evidence, destination / PARITY, revision)
    return receipt


def assemble(destination, source, parity):
    destination = no_symlink_components(destination)
    parity = no_symlink_components(parity)
    if destination.is_relative_to(ROOT):
        raise ValueError('package destination must be outside the source repository')
    revision = output('git', 'rev-parse', 'HEAD')
    validate_parity(parity, source, revision)
    artifacts = validate_verification(parity.parent, parity, revision, original_commands=True)
    if sha(ROOT / 'LICENSE') != LICENCE_SHA256:
        raise ValueError('project licence differs from the reviewed text')
    destination.mkdir(exist_ok=False)
    binary = destination / 'dhe'
    shutil.copyfile(source, binary)
    binary.chmod(0o755)
    shutil.copyfile(parity, destination / PARITY)
    shutil.copyfile(ROOT / 'LICENSE', destination / 'LICENSE')
    evidence = destination / VERIFICATION
    evidence.mkdir()
    for name in sorted(artifacts):
        shutil.copyfile(parity.parent / name, evidence / name)
    receipt = {
        'schema_version': '1.2.0',
        'code_licence': 'Apache-2.0',
        'licence_sha256': LICENCE_SHA256,
        'parity_sha256': sha(destination / PARITY),
        'verification_receipt_sha256': sha(evidence / VERIFICATION_RECEIPT),
        'verification_manifest_sha256': sha(evidence / 'manifest.json'),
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
        'native_runtime_qualification': SCOPE,
    }
    (destination / 'build-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    fingerprint = sha(destination / 'build-receipt.json')
    verify(destination, fingerprint)
    return fingerprint


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True,
                        help='external package directory, unused when assembling')
    parser.add_argument('--indoor-receipt', type=Path, default=ROOT / PARITY)
    parser.add_argument('--verify-sha256', help='Verify only, using an independent build receipt digest')
    args = parser.parse_args()
    try:
        if args.verify_sha256 is not None:
            fingerprint = args.verify_sha256
            verify(args.output_dir, fingerprint)
        else:
            if output('git', 'status', '--porcelain', '--untracked-files=no'):
                parser.error('only a clean source checkout can package a qualified binary')
            fingerprint = assemble(args.output_dir, ROOT / 'target/debug/dhe', args.indoor_receipt)
        print(json.dumps({'verified_build_receipt_sha256': fingerprint}))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))

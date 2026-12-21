"""Reconcile immutable Digital Equity LCOV ZIPs without altering coverage policy.

Inputs are locally supplied GitHub artifact ZIPs and an independent manifest
of their digests. This never rebuilds coverage or claims the LLVM mapping cause.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

SOURCE_PREFIX = 'SF:/home/runner/work/digitalequity/digitalequity/'
SHA256 = re.compile(r'[0-9a-f]{64}\Z')
SHA1 = re.compile(r'[0-9a-f]{40}\Z')
DA = re.compile(r'DA:([1-9][0-9]*),([0-9]+)\Z')
ALLOWED = ('FN:', 'FNDA:', 'FNF:', 'FNH:')


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def count_lcov(raw):
    """Preserve native per-file summaries and unique physical line records."""
    totals = {'LF': 0, 'LH': 0, 'BRF': 0, 'BRH': 0,
              'da_lines': 0, 'da_hits': 0}
    seen, current, disagreements = set(), None, 0
    for line in raw.decode('utf-8').splitlines():
        if line.startswith(SOURCE_PREFIX):
            if current is not None:
                raise ValueError('unclosed LCOV record')
            name = line.removeprefix(SOURCE_PREFIX)
            if not name or name in seen or not name.endswith('.rs'):
                raise ValueError('duplicate/invalid source')
            seen.add(name)
            current = {'name': name, 'stats': {}, 'da': {}}
        elif line == 'end_of_record':
            if current is None or set(current['stats']) != {'LF', 'LH', 'BRF', 'BRH'}:
                raise ValueError('incomplete LCOV record')
            s = current['stats']
            if s['LH'] > s['LF'] or s['BRH'] > s['BRF']:
                raise ValueError('invalid LCOV summary')
            for key in ('LF', 'LH', 'BRF', 'BRH'):
                totals[key] += s[key]
            lines = current['da']
            hits = sum(value > 0 for value in lines.values())
            totals['da_lines'] += len(lines)
            totals['da_hits'] += hits
            disagreements += (s['LF'] != len(lines) or s['LH'] != hits)
            current = None
        elif current is not None and line.startswith('DA:'):
            match = DA.fullmatch(line)
            if not match:
                raise ValueError('invalid DA record')
            number, visits = map(int, match.groups())
            if number in current['da']:
                raise ValueError('duplicate DA line')
            current['da'][number] = visits
        elif current is not None and line.startswith(('LF:', 'LH:', 'BRF:', 'BRH:')):
            key, value = line.split(':', 1)
            if key in current['stats'] or not value.isascii() or not value.isdecimal():
                raise ValueError('invalid summary counter')
            current['stats'][key] = int(value)
        elif current is not None and line.startswith(ALLOWED):
            continue
        else:
            raise ValueError('unexpected LCOV record')
    if current is not None or not seen:
        raise ValueError('missing or truncated LCOV')
    return {
        'files': len(seen), 'files_with_discrepancy': disagreements,
        'native_summary': {'LH': totals['LH'], 'LF': totals['LF']},
        'unique_physical_da': {'hits': totals['da_hits'], 'lines': totals['da_lines']},
        'native_excess': {'hits': totals['LH'] - totals['da_hits'],
                          'lines': totals['LF'] - totals['da_lines']},
        'branch_coverage': ({'hits': totals['BRH'], 'lines': totals['BRF']}
                            if totals['BRF'] else None),
    }


def reconcile(manifest_path):
    """Verify local original archive bytes against independently supplied SHA256."""
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    entries = manifest.get('observations')
    if not isinstance(entries, list) or len(entries) < 2:
        raise ValueError('at least two original observations are required')
    observed, first = [], None
    run_ids, artifact_ids = set(), set()
    for entry in entries:
        for key in ('run_id', 'artifact_id', 'head_sha', 'zip',
                    'zip_sha256', 'lcov_sha256'):
            if key not in entry:
                raise ValueError(f'missing {key}')
        for key in ('run_id', 'artifact_id'):
            if type(entry[key]) is not int or entry[key] <= 0:
                raise ValueError(f'invalid {key}')
        if entry['run_id'] in run_ids or entry['artifact_id'] in artifact_ids:
            raise ValueError('repeated run/artifact identity')
        run_ids.add(entry['run_id'])
        artifact_ids.add(entry['artifact_id'])
        for key, pattern in [('zip_sha256', SHA256), ('lcov_sha256', SHA256),
                             ('head_sha', SHA1)]:
            if not isinstance(entry[key], str) or not pattern.fullmatch(entry[key]):
                raise ValueError(f'invalid {key}')
        name = entry['zip']
        if not isinstance(name, str) or name in ('', '.', '..') or Path(name).name != name or '\\' in name:
            raise ValueError('zip path must be a local basename')
        raw_zip = (manifest_path.parent / name).read_bytes()
        if digest(raw_zip) != entry['zip_sha256']:
            raise ValueError('archive sha256 mismatch')
        with zipfile.ZipFile(manifest_path.parent / name) as archive:
            if archive.namelist() != ['lcov.info']:
                raise ValueError('expected only lcov.info')
            info = archive.getinfo('lcov.info')
            if not (0 < info.file_size <= 32_000_000):
                raise ValueError('LCOV member exceeds file-size limit')
            lcov = archive.read('lcov.info')
        if digest(lcov) != entry['lcov_sha256']:
            raise ValueError('LCOV sha256 mismatch')
        counts = count_lcov(lcov)
        observed.append({key: entry[key] for key in ('run_id', 'artifact_id', 'head_sha',
                                                     'zip_sha256', 'lcov_sha256')}
                        | {'counts': counts})
        if first is None:
            first = lcov
    return {
        'observations': observed,
        'payloads_identical': all(x['lcov_sha256'] == observed[0]['lcov_sha256']
                                  for x in observed),
        **observed[0]['counts'],
        'matched_llvm_json': None,
        'producer_cause': 'unconfirmed',
        'scope': 'retained_artifacts_only',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    print(json.dumps(reconcile(args.manifest), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()

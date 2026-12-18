#!/usr/bin/env python3
"""Offline reconciliation of the exact admitted 2021 ABS SEIFA SA3 workbook.

The residual is unallocated, never a spatial population observation or a
claim about the persons in a particular special-purpose code.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

INDICES = ('IRSD', 'IRSAD', 'IER', 'IEO')
SPATIAL_COUNTS = {1: 92, 2: 66, 3: 82, 4: 28, 5: 34, 6: 15, 7: 9, 8: 10, 9: 4}
STATE_NAMES = ('New South Wales', 'Victoria', 'Queensland', 'South Australia',
               'Western Australia', 'Tasmania', 'Northern Territory',
               'Australian Capital Territory', 'Other Territories')
FNQ = {30601: 'Cairns - North', 30602: 'Cairns - South',
       30603: 'Innisfail - Cassowary Coast', 30604: 'Port Douglas - Daintree',
       30605: 'Tablelands (East) - Kuranda', 31501: 'Far North'}
WORKBOOK = ('seifa/sa3-population-distribution.xlsx', 399498,
            'c245684267536aafc946cd6536ec4d32c7040ffbf38ba9436bda7d353db926d6')
TERMS = ('seifa/copyright.html', 98540,
         'c48f2d7923489275efefa7ce6768c6847c93ee79d6516f8af1f0ef785327e575')
HEADER = ('SA3_code_2021', 'Combo_box_label', 'SA3_name_2021') + tuple(
    f'pop_{index}_score_cat{i}' for index in INDICES for i in range(1, 36))


def locked_bytes(root, identity):
    relative, size, sha = identity
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts or root.is_symlink():
        raise ValueError('invalid source path')
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError('source paths must not contain symlinks')
    if path.stat().st_size != size:
        raise ValueError('source size differs from admitted release: ' + relative)
    data = path.read_bytes()
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('source hash differs from admitted release: ' + relative)
    return data


def reconcile(rows, expected_counts):
    """Check every scored bin and retain signed source residuals separately."""
    areas, states, national = {}, {}, None
    for row in rows:
        if len(row) != len(HEADER) or not isinstance(row[2], str) or not row[2].strip():
            raise ValueError('invalid geography row or schema')
        code, name = row[0], row[2]
        values = tuple(row[3:])
        if any(type(v) is not int or v < 0 for v in values):
            raise ValueError('population cells must be nonnegative integers')
        if code is None:
            if name != 'Australia' or national is not None:
                raise ValueError('invalid or duplicate national comparator')
            national = values
            continue
        if type(code) is not int or not 10000 <= code <= 99999 or code // 10000 not in expected_counts:
            raise ValueError('invalid ASGS2021 geography code')
        target = states if code % 10000 == 0 else areas
        if code in target:
            raise ValueError('duplicate geography code')
        target[code] = (name, values)
    if (national is None or set(states) != {s * 10000 for s in expected_counts}
            or Counter(c // 10000 for c in areas) != Counter(expected_counts)):
        raise ValueError('incomplete native geography support')
    if any(national[j] != sum(v[1][j] for v in states.values()) for j in range(140)):
        raise ValueError('national/state cells do not reconcile')
    jurisdictions = []
    for state in sorted(expected_counts):
        name, published = states[state * 10000]
        if name != STATE_NAMES[state - 1]:
            raise ValueError('jurisdiction name does not match code')
        members = [v[1] for c, v in areas.items() if c // 10000 == state]
        summed = [sum(v[j] for v in members) for j in range(140)]
        indices = {}
        for k, index in enumerate(INDICES):
            start = k * 35
            if summed[start:start+34] != list(published[start:start+34]):
                raise ValueError('scored bins do not reconcile: ' + name + '/' + index)
            residual = published[start+34] - summed[start+34]
            if residual < 0:
                raise ValueError('negative excluded-population residual')
            indices[index] = {'scored': sum(summed[start:start+34]),
                              'spatial_unscored': summed[start+34],
                              'published_unscored': published[start+34],
                              'unallocated_population': residual}
        if len({v['unallocated_population'] for v in indices.values()}) != 1:
            raise ValueError('cross-index residual differs: ' + name)
        jurisdictions.append({'state_code': str(state), 'state_name': name,
                              'spatial_sa3_count': len(members), 'indices': indices})
    totals = {index: {key: sum(j['indices'][index][key] for j in jurisdictions)
                      for key in jurisdictions[0]['indices'][index]} for index in INDICES}
    return {'schema_version': '1.0.0', 'status': 'arithmetically_reconciled',
            'geography_vintage': 'ASGS2021', 'population_reference_year': 2021,
            'spatial_sa3_count': len(areas), 'jurisdictions': jurisdictions,
            'national_by_index': totals, 'national': totals['IRSD'],
            'national_scored_bins': {index: list(national[k*35:k*35+34])
                                     for k, index in enumerate(INDICES)},
            'residual_cause': None, 'allocated_to_areas': False,
            'spatial_geometry_qualified': False, 'local_digital_exposure_qualified': False}


def verify_fnq(rows):
    members = [row for row in rows if row[0] in FNQ]
    if len(members) != len(FNQ) or {row[0]: row[2] for row in members} != FNQ:
        raise ValueError('frozen FNQ geography membership mismatch')
    values = [v for row in members for v in row[3:38]]
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError('invalid FNQ population cells')
    scored = sum(sum(row[3:37]) for row in members)
    unscored = sum(row[37] for row in members)
    if (scored, unscored) != (284295, 1713):
        raise ValueError('frozen FNQ population comparator mismatch')
    return {'sa3_count': len(members), 'scored': scored, 'unscored': unscored,
            'population': scored + unscored}

def execute(root):
    from openpyxl import load_workbook

    source = locked_bytes(root, WORKBOOK)
    locked_bytes(root, TERMS)
    book = load_workbook(BytesIO(source), read_only=True, data_only=True)
    try:
        sheet = book['Data']
        if next(sheet.iter_rows(min_row=2, max_row=2, max_col=len(HEADER),
                                values_only=True)) != HEADER:
            raise ValueError('ABS workbook header changed')
        rows = list(sheet.iter_rows(min_row=3, max_col=len(HEADER), values_only=True))
        regional = verify_fnq(rows)
        result = reconcile(rows, SPATIAL_COUNTS)
        result['regional_baseline'] = regional
        # Check the visible national comparator against the underlying Data sheet.
        for i, index in enumerate(INDICES, 1):
            table = book[f'Table {i}']
            totals = result['national_by_index'][index]
            if (table.cell(11, 5).value != 'Australia'
                    or [table.cell(n, 5).value for n in range(13, 47)]
                    != result['national_scored_bins'][index]
                    or table.cell(47, 5).value != totals['scored']
                    or table.cell(48, 5).value != totals['published_unscored']):
                raise ValueError('visible national comparator mismatch: ' + index)
    finally:
        book.close()
    result['sources'] = [{'path': p, 'bytes': n, 'sha256': h} for p, n, h in (WORKBOOK, TERMS)]
    result['attribution'] = 'Australian Bureau of Statistics, SEIFA 2021 SA3 population distributions'
    result['rights'] = 'CC BY 4.0; preserve product exceptions; local research only in this run'
    result['tool_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', required=True, action='store_true')
    parser.add_argument('--source-root', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(execute(args.source_root), indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

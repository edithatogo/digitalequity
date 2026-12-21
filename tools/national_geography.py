#!/usr/bin/env python3
"""Offline native ASGS2021 Mesh Block population and parent reconciliation.

This supplement joins publisher-supplied codes, not spatial intersections. It
preserves Census perturbation, special-purpose support and absent dwellings.
It does not qualify polygon topology or a native dhe runtime. Regional output
must be accepted by its receipt SHA before national execution is permitted.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import importlib.metadata
import platform
import math
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTSIDE = 'ZZZZZZZZZZZ'
FNQ_CODES = ('30601', '30602', '30603', '30604', '30605', '31501')
FNQ_EXPECTED = {'mesh_blocks': 5085, 'persons': 285701, 'sa3_count': 6}
SPECIAL = {'NOUSUALRESIDENCE', 'SHIPPING', 'OFFSHORE', 'MIGRATORY', 'ANTARCTICA'}
ORDINARY = {'Residential', 'Parkland', 'Primary Production', 'Commercial',
            'Education', 'Industrial', 'Other', 'Water', 'Transport', 'Hospital/Medical'}
SOURCES = (
    ('abs_mb_2021_gda2020.zip', 228000896,
     'd855af24e898d355610cba930df7291f29d2d29eab83245e962c49dcf15a1895'),
    ('abs_mb_counts_2021.xlsx', 15147466,
     '1ab520c2ff0e07ca88729258c30ee9f7a7133df113a81bac94812582f3b540a3'),
    ('abs_sa1_2021_gda2020.zip', 100630598,
     '177adac8fcc931355318984471e0e6ac76b42d1119acf3c4e3842a7c6f25ed18'),
    ('abs_sa2_2021_gda2020.zip', 50678443,
     'c4dc5bac209f01177eaa0715d27f32cdb09ab5784fb82979741556d2f8e6d148'),
    ('abs_copyright.html', 98540,
     '4171bcfa2233ea557d43b207a4cf43a6a09cf1e7f71b059e74ebbcfd59b68f2c'),
)
PROJECTION = ('GEOGCS["GDA2020",DATUM["GDA2020",SPHEROID["GRS_1980",6378137.0,'
              '298.257222101]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433],'
              'AUTHORITY["EPSG",7844]]')
OUTPUT_NAMES = ('meshblock_native_crosswalk_2021.csv', 'sa3_meshblock_population_2021.csv',
                'special_purpose_population_2021.csv', 'summary.json')
COUNT_HEADER = ('MB_CODE_2021', 'MB_CATEGORY_NAME_2021', 'AREA_ALBERS_SQKM',
                'Dwelling', 'Person', 'State')
FOOTERS = {'Cells in this table have been randomly adjusted to avoid the release of confidential data.',
           '© Commonwealth of Australia 2022'}
COUNT_SHEETS = ('Table 1', 'Table 1.1', 'Table 2', 'Table 2.1', 'Table 3', 'Table 3.1',
                'Table 4', 'Table 5', 'Table 6', 'Table 7', 'Table 8', 'Table 9')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def plain_path(path):
    path = path.absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('symlink paths are not accepted')
    return path.resolve(strict=False)


def verify_file(root, identity):
    name, size, digest = identity
    if Path(name).name != name or name in ('.', '..'):
        raise ValueError('source identity must name one file')
    path = plain_path(root / name)
    if not path.is_file() or path.stat().st_size != size:
        if not path.exists():
            raise FileNotFoundError(path)
        raise ValueError('source size differs from admitted release: ' + name)
    if sha256(path) != digest:
        raise ValueError('source hash differs from admitted release: ' + name)
    return path


def identity(path):
    return {'path': path.name, 'bytes': path.stat().st_size, 'sha256': sha256(path)}


def source_identities():
    return [{'path': p, 'bytes': n, 'sha256': h} for p, n, h in SOURCES]


def runtime_identity():
    packages = {name: importlib.metadata.version(name) for name in ('pyshp', 'openpyxl')}
    if packages != {'pyshp': '3.2.0', 'openpyxl': '3.1.5'}:
        raise ValueError('analysis requires the reviewed pyshp/openpyxl versions')
    return {'python_version': platform.python_version(),
            'python_implementation': platform.python_implementation(),
            'platform': platform.platform(), 'machine': platform.machine(),
            'packages': packages,
            'requirements_sha256': sha256(ROOT / 'requirements-description.txt')}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key: ' + str(key))
        result[key] = value
    return result


def check_fields(actual, expected):
    if len(actual) != len(set(actual)) or not set(expected).issubset(actual):
        raise ValueError('native ASGS2021 column schema changed')


def read_boundaries(path, level):
    import shapefile

    basename = f'{level}_2021_AUST_GDA2020'
    if level == 'MB':
        fields = ('MB_CODE21', 'MB_CAT21', 'SA1_CODE21', 'SA2_CODE21',
                  'SA3_CODE21', 'STE_CODE21', 'AREASQKM21')
    elif level == 'SA1':
        fields = ('SA1_CODE21', 'SA2_CODE21', 'SA3_CODE21', 'STE_CODE21')
    else:
        fields = ('SA2_CODE21', 'SA3_CODE21', 'STE_CODE21')
    with zipfile.ZipFile(path) as archive:
        expected_members = {basename + ext for ext in ('.dbf', '.prj', '.shp', '.shx', '.xml')}
        if set(archive.namelist()) != expected_members or len(archive.namelist()) != 5:
            raise ValueError('boundary archive members changed')
        if archive.read(basename + '.prj').decode('utf-8').strip() != PROJECTION:
            raise ValueError('boundary CRS is not the admitted GDA2020/EPSG:7844')
        # A streaming DBF reader retains native parents without inventing a
        # geometry overlay. The accompanying SHP is preserved, not qualified.
        with archive.open(basename + '.dbf') as stream:
            with shapefile.Reader(dbf=stream) as reader:
                check_fields([f[0] for f in reader.fields[1:]], fields)
                return unique((row[0], tuple(row[1:]))
                              for row in reader.iterRecords(fields=list(fields)))


def read_counts(path):
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    result = {}
    try:
        if set(book.sheetnames) != set(COUNT_SHEETS) | {'Contents', 'Explanatory Notes'}:
            raise ValueError('Census workbook sheets changed')
        for name in COUNT_SHEETS:
            sheet = book[name]
            rows = sheet.iter_rows(min_row=7, max_col=6, values_only=True)
            if next(rows) != COUNT_HEADER:
                raise ValueError('Census workbook header changed: ' + name)
            footer_started = False
            for row in rows:
                if all(value is None for value in row):
                    footer_started = True
                    continue
                if row[0] in FOOTERS and all(value is None for value in row[1:]):
                    footer_started = True
                    continue
                if footer_started or not isinstance(row[0], str) or not re.fullmatch(r'[1-9][0-9]{10}', row[0]):
                    raise ValueError('invalid Census row or unexpected footer: ' + name)
                if row[0] in result:
                    raise ValueError('duplicate Census Mesh Block: ' + row[0])
                result[row[0]] = tuple(row[1:])
    finally:
        book.close()
    return result


def nonnegative_integer(value):
    if type(value) is not int or value < 0:
        raise ValueError('counts must be observed nonnegative integers')
    return value


def support(category):
    if category in SPECIAL:
        return 'special_purpose'
    if category == 'Outside Australia':
        return 'outside_australia'
    if category not in ORDINARY:
        raise ValueError('unknown Mesh Block category: ' + str(category))
    return 'spatial'


def reconcile(mb, counts, sa1, sa2, *, full=True):
    """Reconcile native IDs and published counts without estimating missingness."""
    if full and (OUTSIDE not in mb or OUTSIDE in counts):
        raise ValueError('Outside Australia must be present with no Census count')
    expected_missing = {OUTSIDE} if full else set()
    if set(mb) - set(counts) != expected_missing or set(counts) - set(mb):
        raise ValueError('incomplete or unknown Mesh Block count keys')
    if {v[1] for v in mb.values()} != set(sa1) or {v[2] for v in mb.values()} != set(sa2):
        raise ValueError('missing or unrepresented native parent keys')
    aggregated = defaultdict(lambda: [0, 0, 0])
    special = defaultdict(lambda: [0, 0, 0, 0])
    states = defaultdict(lambda: Counter(mesh_blocks_spatial=0, mesh_blocks_special=0,
                                        persons_spatial=0, persons_special=0))
    null_dwellings = zero_persons = 0
    for code, row in mb.items():
        category, a1, a2, a3, state, area = row
        if sa1.get(a1) != (a2, a3, state) or sa2.get(a2) != (a3, state):
            raise ValueError('inconsistent native parent relationship: ' + str(code))
        kind = support(category)
        if kind == 'outside_australia':
            if (code, a1, a2, a3, state, area) != (OUTSIDE, OUTSIDE, 'ZZZZZZZZZ', 'ZZZZZ', 'Z', None):
                raise ValueError('invalid Outside Australia native support')
            continue
        if (not isinstance(code, str) or not re.fullmatch(r'[1-9][0-9]{10}', code)
                or not isinstance(state, str) or state not in '123456789'
                or len(state) != 1 or code[0] != state
                or not isinstance(a1, str) or not re.fullmatch(state + r'[0-9]{10}', a1)
                or not isinstance(a2, str) or not re.fullmatch(state + r'[0-9]{8}', a2)
                or not isinstance(a3, str) or not re.fullmatch(state + r'[0-9]{4}', a3)):
            raise ValueError('invalid ASGS2021 native code')
        is_special = a3.endswith(('9797', '9999'))
        if (kind == 'special_purpose') != is_special:
            raise ValueError('category and native special-purpose support disagree')
        if kind == 'spatial':
            if (isinstance(area, bool) or not isinstance(area, (int, float))
                    or not math.isfinite(area) or area < 0):
                raise ValueError('spatial published area must be finite and nonnegative')
        elif area is not None:
            raise ValueError('special-purpose area must remain missing')
        observed_category, observed_area, dwellings, persons, observed_state = counts[code]
        if (observed_category != category or observed_area != area
                or type(observed_state) is not int or str(observed_state) != state):
            raise ValueError('Census and boundary category/state/area disagree: ' + code)
        persons = nonnegative_integer(persons)
        if category == 'NOUSUALRESIDENCE':
            if dwellings is not None:
                raise ValueError('No usual residence dwelling count must remain missing')
            null_dwellings += 1
        else:
            nonnegative_integer(dwellings)
        zero_persons += persons == 0
        if kind == 'spatial':
            values = aggregated[a3]
            values[0] += 1; values[1] += persons; values[2] += dwellings
            states[state]['mesh_blocks_spatial'] += 1
            states[state]['persons_spatial'] += persons
        else:
            values = special[(state, category)]
            values[0] += 1; values[1] += persons
            if dwellings is None:
                values[3] += 1
            else:
                values[2] += dwellings
            states[state]['mesh_blocks_special'] += 1
            states[state]['persons_special'] += persons
    spatial_persons = sum(v[1] for v in aggregated.values())
    special_persons = sum(v[1] for v in special.values())
    summary = {
        'geography_vintage': 'ASGS2021', 'population_reference_year': 2021,
        'mesh_blocks': len(mb), 'count_rows': len(counts), 'sa1_count': len(sa1),
        'sa2_count': len(sa2), 'spatial_sa3_count': len(aggregated),
        'persons_spatial': spatial_persons, 'persons_special': special_persons,
        'persons_total': spatial_persons + special_persons,
        'null_dwellings_count': null_dwellings, 'zero_person_mesh_blocks': zero_persons,
        'missing_count_codes': sorted(set(mb) - set(counts)),
        'jurisdictions': {k: dict(v) for k, v in sorted(states.items())},
        'special_purpose': [{'state_code': state, 'category': cat, 'mesh_blocks': v[0],
                             'persons': v[1], 'observed_dwellings': v[2] if v[0] > v[3] else None,
                             'missing_dwelling_mesh_blocks': v[3]}
                            for (state, cat), v in sorted(special.items())],
        'spatial_geometry_qualified': False,
        'method': 'publisher_native_parent_codes_no_geometry_overlay',
        'census_perturbation': 'Counts are publisher-adjusted; sums may differ from other ABS tables.',
    }
    return summary, [(code, *values) for code, values in sorted(aggregated.items())]


def verify_regional(path, expected_sha):
    path = plain_path(path)
    if not re.fullmatch(r'[a-f0-9]{64}', expected_sha) or sha256(path) != expected_sha:
        raise ValueError('regional receipt differs from trusted SHA256')
    receipt = json.loads(path.read_text(), object_pairs_hook=unique)
    if (receipt.get('schema_version') != '1.0.0' or receipt.get('status') != 'passed'
            or receipt.get('scope') != 'fnq' or receipt.get('geography_vintage') != 'ASGS2021'
            or receipt.get('fnq_sa3_codes') != list(FNQ_CODES)
            or receipt.get('tool_sha256') != sha256(Path(__file__))
            or receipt.get('runtime') != runtime_identity()
            or receipt.get('sources') != source_identities()
            or receipt.get('regional_baseline') != FNQ_EXPECTED):
        raise ValueError('national execution requires current passed FNQ acceptance')
    outputs = receipt.get('outputs')
    if (not isinstance(outputs, list) or len(outputs) != len(OUTPUT_NAMES)
            or any(not isinstance(x, dict) or set(x) != {'path', 'bytes', 'sha256'}
                   or not isinstance(x['path'], str) or type(x['bytes']) is not int
                   or x['bytes'] < 0 or not isinstance(x['sha256'], str)
                   or not re.fullmatch(r'[a-f0-9]{64}', x['sha256']) for x in outputs)
            or {x['path'] for x in outputs} != set(OUTPUT_NAMES)):
        raise ValueError('regional receipt lacks exact required output inventory')
    for item in outputs:
        target = plain_path(path.parent / item['path'])
        if target.stat().st_size != item['bytes'] or sha256(target) != item['sha256']:
            raise ValueError('regional output changed after acceptance')
    return receipt


def output_directory(path):
    path = plain_path(path)
    if path.exists() or ROOT == path or ROOT in path.parents:
        raise ValueError('output directory must be fresh and outside the Git checkout')
    if not path.parent.is_dir():
        raise ValueError('output parent directory must exist')
    return path


def write_csv(path, header, rows):
    with path.open('x', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def run(source_root, output, scope, regional_receipt=None, regional_sha256=None):
    output = output_directory(output)
    if scope not in ('fnq', 'national'):
        raise ValueError('unknown analysis scope')
    if scope == 'national':
        if regional_receipt is None or regional_sha256 is None:
            raise ValueError('national execution requires a trusted regional receipt')
        verify_regional(regional_receipt, regional_sha256)
    elif regional_receipt is not None or regional_sha256 is not None:
        raise ValueError('regional acceptance cannot consume another regional receipt')
    runtime = runtime_identity()
    paths = {entry[0]: verify_file(source_root, entry) for entry in SOURCES}
    mb = read_boundaries(paths[SOURCES[0][0]], 'MB')
    counts = read_counts(paths[SOURCES[1][0]])
    sa1 = read_boundaries(paths[SOURCES[2][0]], 'SA1')
    sa2 = read_boundaries(paths[SOURCES[3][0]], 'SA2')
    if (len(mb), len(counts), len(sa1), len(sa2)) != (368286, 368285, 61845, 2473):
        raise ValueError('admitted source record counts changed')
    if scope == 'fnq':
        mb = {k: v for k, v in mb.items() if v[3] in FNQ_CODES}
        counts = {k: v for k, v in counts.items() if k in mb}
        wanted_a1 = {v[1] for v in mb.values()}; wanted_a2 = {v[2] for v in mb.values()}
        sa1 = {k: v for k, v in sa1.items() if k in wanted_a1}
        sa2 = {k: v for k, v in sa2.items() if k in wanted_a2}
    summary, rows = reconcile(mb, counts, sa1, sa2, full=scope == 'national')
    regional = {'mesh_blocks': sum(v[1] for v in rows if v[0] in FNQ_CODES),
                'persons': sum(v[2] for v in rows if v[0] in FNQ_CODES),
                'sa3_count': sum(v[0] in FNQ_CODES for v in rows)}
    if regional != FNQ_EXPECTED or not set(FNQ_CODES).issubset(v[0] for v in rows):
        raise ValueError('frozen FNQ membership or Census comparator changed')
    if scope == 'national' and (summary['spatial_sa3_count'], summary['persons_spatial'],
                               summary['persons_special'], summary['persons_total']) != (
                                   340, 25365506, 52916, 25418422):
        raise ValueError('national Census support does not match reviewed comparators')
    summary['scope'] = scope
    summary['regional_baseline'] = regional
    summary['source_notes'] = [
        'Workbook Table 9 title is inconsistent; native State=9 codes identify Other Territories.',
        'Area is the published AREA_ALBERS_SQKM/AREASQKM21 field, not a recomputed area.',
        'This count is distinct from SEIFA support; no residual is allocated to spatial areas.',
    ]
    # Bind the outputs to sources that remained unchanged while being parsed.
    for entry in SOURCES:
        verify_file(source_root, entry)
    output.mkdir()
    write_csv(output / OUTPUT_NAMES[0],
              ('mb_code_2021', 'mb_category', 'sa1_code_2021', 'sa2_code_2021', 'sa3_code_2021',
               'state_code_2021', 'published_area_sqkm', 'persons_2021', 'dwellings_2021',
               'support', 'count_status', 'dwelling_status'),
              ((code, *mb[code], counts[code][3] if code in counts else None,
                counts[code][2] if code in counts else None, support(mb[code][0]),
                'observed_perturbed' if code in counts else 'not_in_census_workbook',
                ('not_in_census_workbook' if code not in counts else
                 'not_applicable' if counts[code][2] is None else 'observed_perturbed'))
               for code in sorted(mb)))
    write_csv(output / OUTPUT_NAMES[1],
              ('sa3_code_2021', 'mesh_block_count', 'persons_2021', 'dwellings_2021'), rows)
    special_fields = ('state_code', 'category', 'mesh_blocks', 'persons',
                      'observed_dwellings', 'missing_dwelling_mesh_blocks')
    write_csv(output / OUTPUT_NAMES[2], special_fields,
              ([row[key] for key in special_fields] for row in summary['special_purpose']))
    (output / 'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n')
    receipt = {
        'schema_version': '1.0.0', 'status': 'passed', 'scope': scope,
        'geography_vintage': 'ASGS2021', 'population_reference_year': 2021,
        'boundary_crs': 'EPSG:7844', 'fnq_sa3_codes': list(FNQ_CODES),
        'regional_baseline': regional, 'sources': source_identities(),
        'tool_sha256': sha256(Path(__file__)), 'runtime': runtime,
        'outputs': [identity(output / name) for name in OUTPUT_NAMES],
        'regional_acceptance_sha256': regional_sha256,
        'attribution': 'Australian Bureau of Statistics: ASGS Edition 3 (2021) and 2021 Census Mesh Block Counts.',
        'rights': {'license': 'CC-BY-4.0', 'terms_sha256': SOURCES[4][2],
                   'terms_url': 'https://www.abs.gov.au/website-privacy-copyright-and-disclaimer',
                   'local_use': 'permitted', 'derived_data_redistribution': 'permitted_with_attribution',
                   'exceptions': 'No ABS logos, branding or third-party materials included in derived CSVs.'},
        'spatial_geometry_qualified': False, 'native_dhe_runtime_qualified': False,
    }
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', required=True, action='store_true')
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--scope', required=True, choices=('fnq', 'national'))
    parser.add_argument('--regional-receipt', type=Path)
    parser.add_argument('--regional-sha256')
    args = parser.parse_args()
    try:
        receipt = run(args.source_root, args.output_dir, args.scope,
                      args.regional_receipt, args.regional_sha256)
        print(json.dumps(receipt, indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

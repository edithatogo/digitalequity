#!/usr/bin/env python3
"""Independent native checks for the bounded Indoor importer.

Author tiny synthetic sources, then execute the real offline CLI and its
manifest verifier. Optional public qualification consumes an already acquired,
hash-pinned job; this driver never acquires data or compiles the application.
The historical --expect-unimplemented mode preserves a red dispatch attempt.
"""
from __future__ import annotations
import argparse
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ADAPTER = 'microsoft_global_ga_srtm_v1'
BBOX = [145.70, -16.93, 145.75, -16.87]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def reference(path):
    return {'path': str(Path(path).resolve()), 'sha256': sha(path)}


def feature(x=145.72, height=3.0, confidence=0.8):
    return {'type': 'Feature', 'properties': {'height': height, 'confidence': confidence},
            'geometry': {'type': 'Polygon', 'coordinates': [[[x, -16.90], [x + 0.0005, -16.90],
                [x + 0.0005, -16.8995], [x, -16.8995], [x, -16.90]]]}}


def records():
    a = feature()
    bad = feature(145.723, 10.0, None)
    bad['geometry']['coordinates'] = [[[145.723, -16.90], [145.724, -16.899],
        [145.723, -16.899], [145.724, -16.90], [145.723, -16.90]]]
    missing = feature(145.725, None, None)
    missing['geometry'] = None
    return [a, copy.deepcopy(a), feature(145.721, -1, -1), feature(145.722, None, None), bad, missing]


def receipt(path, family):
    digest = sha(path)
    source_id = 'SYNTHETIC_INDOOR_' + family.upper()
    return {'schema_version': '0.1.0', 'source_release_id': source_id + '_' + digest[:16],
        'source_id': source_id, 'publisher': 'Project-authored synthetic qualification fixture',
        'landing_url': 'urn:dhe:synthetic:indoor:' + family, 'asset_uri': Path(path).resolve().as_uri(),
        'release_label': 'Explicitly synthetic input; no real building, terrain or indoor performance claim',
        'retrieved_at': '2026-12-15T00:00:00Z', 'published_at': None, 'observed_start': None, 'observed_end': None,
        'reference_period': 'Synthetic source with unknown capture time', 'period_type': 'unknown', 'date_precision': 'unknown',
        'sha256': digest, 'source_crs': 'EPSG:4326', 'native_geography': 'Synthetic longitude/latitude geometry or raster',
        'native_resolution': 'Synthetic declared geometry/grid; no empirical accuracy claim',
        'licence_name': 'Project-authored synthetic test data', 'licence_url': None, 'terms_sha256': digest,
        'attribution': 'Digital Health Equity synthetic qualification; no empirical evidence',
        'receipt_status': 'verified_asset', 'analysis_eligibility': 'eligible',
        'analysis_eligibility_reason': 'Synthetic contract/native acceptance only', 'access_status': 'synthetic',
        'reuse_status': 'permitted', 'redistribution_status': 'permitted',
        'evidence_url': 'urn:dhe:synthetic:indoor:' + family, 'limitations': 'Synthetic fixture only.'}


def parameters(count, subset, index):
    return {'adapter': ADAPTER, 'source_record_count': count, 'max_source_records': 100000,
        'max_selected_records': 20000, 'max_uncompressed_bytes': 67108864, 'max_raster_pixels': 100000,
        'building_selection': {'bbox_xy': BBOX, 'bbox_crs': 'EPSG:4326',
            'method': 'whole_geometry_envelope_intersects', 'subset': reference(subset), 'record_index': reference(index)},
        'coordinate_operation': '+proj=noop', 'operation_accuracy_m': 3.0, 'operation_ballpark': False,
        'operation_evidence': 'urn:dhe:qualified-proj:INVERSE(EPSG):8450'}


def make_source(directory, rows=None, selected=None, raster_variant='base'):
    directory.mkdir(parents=True, exist_ok=False)
    rows = records() if rows is None else rows
    selected = list(range(1, min(5, len(rows)) + 1)) if selected is None else selected
    raw_lines = [(json.dumps(row, separators=(',', ':'), allow_nan=False) + '\n').encode() for row in rows]
    original = directory / 'original.geojsonl.csv.gz'
    original.write_bytes(gzip.compress(b''.join(raw_lines), mtime=0))
    subset = directory / 'subset.geojsonl'
    subset.write_bytes(b''.join(raw_lines[i - 1] for i in selected))
    index = directory / 'record-index.json'
    save(index, {'selection_bbox_xy': BBOX, 'records': [
        {'source_line_number_1_based': i, 'source_record_key': 'sha256:' + sha(original) + ':line:' + str(i),
         'original_record_sha256': hashlib.sha256(raw_lines[i - 1]).hexdigest()} for i in selected]})
    raster = directory / 'terrain.tif'
    result = subprocess.run(['/usr/bin/python3', str(HERE / 'indoor_fixture_raster.py'), str(raster), '--variant', raster_variant], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return {'operation': 'indoor-import', 'assets': [
        {'role': 'buildings_original', 'path': str(original), 'receipt': receipt(original, 'buildings')},
        {'role': 'terrain_original', 'path': str(raster), 'receipt': receipt(raster, 'terrain')}],
        'parameters': parameters(len(rows), subset, index), 'dependencies': []}


def rebind(job, role):
    asset = next(x for x in job['assets'] if x['role'] == role)
    asset['receipt'] = receipt(asset['path'], 'buildings' if role == 'buildings_original' else 'terrain')


def prepare(work):
    (work / 'jobs').mkdir()
    (work / 'sources').mkdir()
    jobs = []
    def add(name, job, expected, reason=None):
        path = work / 'jobs' / (name + '.json')
        save(path, job)
        jobs.append({'case': name, 'job': str(path), 'expected': expected, 'reason': reason})
    base = make_source(work / 'sources' / 'base')
    add('accepted-known-fixture', base, 'accept')
    for variant in ['nodata', 'internal_mask', 'nan', 'unknown_crs', 'rgb']:
        job = make_source(work / 'sources' / variant, raster_variant=variant)
        add('raster-' + variant, job, 'accept' if variant in ['nodata', 'internal_mask'] else 'reject', variant)
    for name in ['subset-byte-tamper', 'index-record-tamper', 'index-parent-tamper', 'duplicate-index', 'omitted-selection']:
        job = make_source(work / 'sources' / name)
        sel = job['parameters']['building_selection']
        if name == 'subset-byte-tamper':
            path = Path(sel['subset']['path'])
            path.write_bytes(path.read_bytes().replace(b'"height":3.0', b'"height":4.0', 1))
            sel['subset'] = reference(path)
        else:
            path = Path(sel['record_index']['path'])
            data = read(path)
            if name == 'index-record-tamper': data['records'][0]['original_record_sha256'] = '0' * 64
            if name == 'index-parent-tamper': data['records'][0]['source_record_key'] = 'sha256:' + '0' * 64 + ':line:1'
            if name == 'duplicate-index': data['records'].append(copy.deepcopy(data['records'][0]))
            if name == 'omitted-selection':
                data['records'] = data['records'][1:]
                subset = Path(sel['subset']['path'])
                subset.write_bytes(b''.join(subset.read_bytes().splitlines(keepends=True)[1:]))
                sel['subset'] = reference(subset)
            save(path, data)
            sel['record_index'] = reference(path)
        add(name, job, 'reject', name)
    job = make_source(work / 'sources' / 'parent-byte-tamper')
    original = Path(job['assets'][0]['path'])
    original.write_bytes(gzip.compress(gzip.decompress(original.read_bytes()).replace(b'"height":3.0', b'"height":4.0', 1), mtime=0))
    rebind(job, 'buildings_original')
    add('parent-byte-tamper', job, 'reject', 'stale derivative parent binding')
    job = make_source(work / 'sources' / 'vrt-wrapper')
    terrain = Path(job['assets'][1]['path'])
    target = terrain.with_name('actual-terrain.tif')
    terrain.rename(target)
    terrain.write_text('<VRTDataset rasterXSize="3" rasterYSize="2"><SRS>EPSG:4326</SRS><VRTRasterBand dataType="Float32" band="1"><SimpleSource><SourceFilename relativeToVRT="1">actual-terrain.tif</SourceFilename><SourceBand>1</SourceBand></SimpleSource></VRTRasterBand></VRTDataset>')
    rebind(job, 'terrain_original')
    add('vrt-wrapper', job, 'reject', 'self-contained GTiff required')
    for name, field, value in [('decompression-bound', 'max_uncompressed_bytes', 100), ('raster-pixel-bound', 'max_raster_pixels', 1)]:
        job = copy.deepcopy(base);job['parameters'][field] = value
        add(name, job, 'reject', name)
    job = copy.deepcopy(base);job['assets'][0]['receipt']['source_crs'] = None
    add('unknown-building-crs', job, 'reject', 'unqualified source CRS')
    job = copy.deepcopy(base);job['parameters']['coordinate_operation'] = '+proj=longlat'
    add('operation-substitution', job, 'reject', 'qualified inverse EPSG8450 only')
    empty = make_source(work / 'sources' / 'empty-buildings', rows=[], selected=[])
    add('empty-buildings', empty, 'accept')
    zero = make_source(work / 'sources' / 'zero-selected', rows=[feature(146.0)], selected=[])
    add('zero-selected', zero, 'accept')
    negative = make_source(work / 'sources' / 'unqualified-height-sentinel', rows=[feature(145.72, -2, None)], selected=[1])
    add('unqualified-height-sentinel', negative, 'reject', 'only documented -1 sentinel is missing')
    sidecar = make_source(work / 'sources' / 'ambient-sidecar')
    terrain = Path(sidecar['assets'][1]['path'])
    terrain.with_name(terrain.name + '.aux.xml').write_text('<PAMDataset><SRS>EPSG:3857</SRS><PAMRasterBand band="1"><UnitType>ft</UnitType><NoDataValue>0</NoDataValue></PAMRasterBand></PAMDataset>')
    add('ambient-sidecar', sidecar, 'accept', 'ignored; output must match base native metadata')
    crc = make_source(work / 'sources' / 'corrupt-crc')
    path = Path(crc['assets'][0]['path'])
    damaged = bytearray(path.read_bytes())
    damaged[-8] ^= 1
    path.write_bytes(damaged)
    rebind(crc, 'buildings_original')
    index = Path(crc['parameters']['building_selection']['record_index']['path'])
    entries = read(index)
    for entry in entries['records']:
        entry['source_record_key'] = 'sha256:' + sha(path) + ':line:' + str(entry['source_line_number_1_based'])
    save(index, entries)
    crc['parameters']['building_selection']['record_index'] = reference(index)
    add('corrupt-crc', crc, 'reject', 'gzip decoder CRC/stream failure')
    zero_measures = make_source(work / 'sources' / 'zero-measures', rows=[feature(height=0, confidence=0)], selected=[1])
    add('zero-measures', zero_measures, 'accept')
    invalid_only = make_source(work / 'sources' / 'invalid-selected-only', rows=[records()[4]], selected=[1])
    add('invalid-selected-only', invalid_only, 'accept')
    add('known-fixture-replay', copy.deepcopy(base), 'accept')
    diagnostics = {
        'raster-nan': 'unmasked nonfinite terrain cell',
        'raster-unknown_crs': 'raster native horizontal CRS',
        'raster-rgb': 'single Float32 terrain band required',
        'subset-byte-tamper': 'selected derivative differs from original record bytes',
        'index-record-tamper': 'selection index has stale',
        'index-parent-tamper': 'selection index has stale',
        'duplicate-index': 'selection index must enumerate',
        'omitted-selection': 'selection index must enumerate',
        'parent-byte-tamper': 'selection index has stale',
        'vrt-wrapper': 'not recognized as being in a supported file format',
        'decompression-bound': 'decompression exceeds declared byte bound',
        'raster-pixel-bound': 'raster pixel count exceeds declared bound',
        'unknown-building-crs': 'synthetic source requires qualified CRS',
        'operation-substitution': 'qualified inverse EPSG8450',
        'unqualified-height-sentinel': 'unqualified height sentinel or range',
        'corrupt-crc': 'gzip decoder CRC/stream failure',
    }
    for job in jobs:
        if job['expected'] == 'reject':
            job['expected_error_contains'] = diagnostics[job['case']]
    save(work / 'case-plan.json', {'status': 'prepared_not_executed', 'cases': jobs})
    return jobs


def cli(binary, runtime, root, work, case):
    out = work / 'outputs' / case['case']
    command = [str(binary), '--runtime', str(runtime), '--offline', 'indoor', 'import', '--manifest', case['job'], '--output', str(out)]
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    stdout, stderr = process.communicate(timeout=300)
    proc = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        pass
    else:
        raise AssertionError('native command left a surviving child process group')
    (work / 'jobs' / (case['case'] + '.stdout')).write_text(proc.stdout)
    (work / 'jobs' / (case['case'] + '.stderr')).write_text(proc.stderr)
    return out, proc, command, time.monotonic() - started


def assert_baseline(out, job):
    bundle = read(out / 'bundle.json')
    rows = bundle['tables']['building']['rows']
    assert len(rows) == 4
    by_index = {r['raw_id_mapping']['source_record_index']: r for r in rows}
    assert set(by_index) == {1, 2, 3, 4}
    assert by_index[1]['height_m'] == 3 and by_index[1]['height_m_status'] == 'estimated'
    assert by_index[1]['duplicate_group_id'] == by_index[2]['duplicate_group_id'] is not None
    assert all(by_index[i]['height_m'] is None and by_index[i]['height_m_status'] == 'unknown' for i in [3, 4])
    assert by_index[3]['raw_id_mapping']['raw_properties']['height'] == -1
    assert all(r['material_class'] is None and r['material_status'] == 'unknown' and r['material_evidence'] == 'unknown' for r in rows)
    assert all(r['residential_probability'] is None and r['residential_probability_status'] == 'unknown' for r in rows)
    assert all(r['acquired_from'] is None and r['acquired_to'] is None and r['date_precision'] == 'unknown' for r in rows)
    terrain = bundle['tables']['terrain_tile']['rows']
    assert len(terrain) == 1
    t = terrain[0]
    assert t['horizontal_crs'] == 'EPSG:4326'
    assert all(t[value] is None and t[status] == 'unknown' for value, status in [('height_unit','height_unit_status'), ('vertical_crs','vertical_crs_status'), ('nodata_encoding','nodata_status')])
    assert t['pixel_size_x'] == t['pixel_size_y'] == 0.001 and t['pixel_size_unit'] == 'degree'
    assert t['asset_uri'] == job['assets'][1]['receipt']['asset_uri']
    raster = out / t['uncertainty_metadata']['local_asset_path']
    assert raster.is_file() and sha(raster) == job['assets'][1]['receipt']['sha256'] == t['asset_sha256']
    manifest = read(out / 'manifest.json')
    assert any('8450' in x['operation_id'] and x['accuracy_m'] >= 3 and x['axis_order'] == 'xy' for x in manifest['crs_operations'])
    assert (out / 'admission.json').is_file() and (out / 'selection-domain.json').is_file()


def assert_cells(out, variant='base'):
    artifact = read(out / 'terrain-cells.json')
    rows = artifact['cells']
    expected = [0, -2, 10, 20, 30, 40]
    if variant == 'nodata':
        expected[3] = -9999
    assert [r['value'] for r in rows] == expected
    invalid = 3 if variant == 'nodata' else 5 if variant == 'internal_mask' else None
    assert [r['valid'] for r in rows] == [i != invalid for i in range(6)]
    assert [r['mask_valid'] for r in rows] == [i != invalid for i in range(6)]
    assert [r['nodata'] for r in rows] == [variant == 'nodata' and i == 3 for i in range(6)]
    summary = artifact['summary']
    assert summary['pixel_count'] == 6 and summary['valid_cells'] == (6 if invalid is None else 5)
    assert summary['masked_cells'] == (0 if invalid is None else 1)
    assert summary['nodata_cells'] == (1 if variant == 'nodata' else 0)
    assert summary['zero_valid_cells'] == 1 and summary['negative_valid_cells'] == 1
    assert summary['minimum_valid_value'] == -2
    assert summary['maximum_valid_value'] == (30 if variant == 'internal_mask' else 40)


def physical_query(runtime, out, baseline=False):
    config = read(runtime)
    tool = config['tools']['duckdb']
    assert sha(tool['path']) == tool['sha256']
    quote = lambda text: "'" + str(text).replace("'", "''") + "'"
    query = 'SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1;'
    query += 'LOAD ' + quote(config['spatial']['path']) + ';'
    query += 'SELECT count(*) AS rows, bool_and(ST_IsValid(geometry)) AS valid, sum(ST_NPoints(geometry)) AS vertices FROM read_parquet(' + quote(out / 'building.parquet') + ');'
    command = [tool['path'], '-batch', '-json', '-no-init', '-c', query]
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    values = json.loads(result.stdout)
    assert values[0]['rows'] == len(read(out / 'bundle.json')['tables']['building']['rows'])
    if values[0]['rows']:
        assert values[0]['valid'] is True
    if baseline:
        assert int(values[0]['vertices']) == 20
        import struct
        rows = read(out / 'bundle.json')['tables']['building']['rows']
        first = next(r for r in rows if r['raw_id_mapping']['source_record_index'] == 1)
        # Independent fixed WKB known answer: one little-endian MultiPolygon,
        # one Polygon, one 5-point ring, with the authored coordinate sequence.
        data = bytes.fromhex(first['geometry'])
        assert struct.unpack_from('<BII', data) == (1, 6, 1)
        assert struct.unpack_from('<BIII', data, 9) == (1, 3, 1, 5)
        expected = [(145.72, -16.9), (145.7205, -16.9), (145.7205, -16.8995), (145.72, -16.8995), (145.72, -16.9)]
        observed = [struct.unpack_from('<dd', data, 22 + i * 16) for i in range(5)]
        assert all(abs(x - a) < 1e-12 and abs(y - b) < 1e-12 for (x, y), (a, b) in zip(observed, expected))
    return {'command': command, 'returncode': result.returncode, 'stdout_sha256': hashlib.sha256(result.stdout.encode()).hexdigest(), 'values': values}


def assert_public(out, job):
    bundle = read(out / 'bundle.json')
    rows = bundle['tables']['building']['rows']
    assert len(rows) == 11406
    assert sum(r['height_m'] is None for r in rows) == 916
    assert all(r['source_confidence'] is None and r['source_confidence_status'] == 'unknown' for r in rows)
    assert all(r['material_class'] is None and r['residential_probability'] is None and r['acquired_from'] is None for r in rows)
    admission = read(out / 'admission.json')
    assert admission['counts']['original_records'] == 68245
    assert admission['counts']['selected_records'] == 11406
    assert admission['counts']['unknown_location_records'] == admission['counts']['excluded_selected_geometry'] == 0
    assert len(admission['decisions']) == 68245
    domain = read(out / 'selection-domain.json')
    assert domain['bbox_xy'] == BBOX and domain['source_complete_for_declared_selection'] is True
    summary = read(out / 'terrain-cells.json')['summary']
    assert summary['width'] == 181 and summary['height'] == 217
    assert summary['pixel_count'] == summary['valid_cells'] == 39277
    assert summary['masked_cells'] == summary['nodata_cells'] == 0
    assert summary['zero_valid_cells'] == 63 and summary['negative_valid_cells'] == 172
    assert summary['minimum_valid_value'] == -5
    assert abs(summary['maximum_valid_value'] - 605.9970092773438) < 1e-8
    t = bundle['tables']['terrain_tile']['rows'][0]
    assert t['asset_uri'] == job['assets'][1]['receipt']['asset_uri']
    assert sha(out / t['uncertainty_metadata']['local_asset_path']) == t['asset_sha256'] == job['assets'][1]['receipt']['sha256']
    assert all(t[field] is None for field in ['height_unit', 'vertical_crs', 'nodata_encoding', 'acquired_from', 'acquired_to', 'published_at'])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--work-dir', type=Path, required=True)
    p.add_argument('--project-root', type=Path, default=HERE.parent)
    p.add_argument('--binary', type=Path)
    p.add_argument('--runtime', type=Path)
    p.add_argument('--public-job', type=Path)
    p.add_argument('--expected-commit')
    p.add_argument('--require-clean', action='store_true')
    p.add_argument('--prepare-only', action='store_true')
    p.add_argument('--expect-unimplemented', action='store_true')
    a = p.parse_args()
    work = a.work_dir.resolve();work.mkdir(parents=True, exist_ok=False)
    cases = prepare(work)
    if a.public_job:
        original = read(a.public_job)
        public_cases = [('public-original', original, 'accept', None), ('public-replay', copy.deepcopy(original), 'accept', None)]
        terms = copy.deepcopy(original)
        terms['assets'][0]['receipt']['redistribution_status'] = 'permitted'
        public_cases.append(('public-rights-substitution', terms, 'reject', 'qualified public buildings receipt changed'))
        capture = copy.deepcopy(original)
        capture['assets'][1]['receipt']['observed_start'] = '2024-01-01T00:00:00Z'
        capture['assets'][1]['receipt']['observed_end'] = '2025-01-01T00:00:00Z'
        public_cases.append(('public-capture-substitution', capture, 'reject', 'qualified public terrain receipt changed'))
        synthetic = copy.deepcopy(original)
        for asset in synthetic['assets']:
            asset['receipt'] = receipt(asset['path'], 'buildings' if asset['role'] == 'buildings_original' else 'terrain')
            asset.pop('terms_path', None)
        public_cases.append(('public-synthetic-relabel', synthetic, 'reject', 'public source bytes cannot be relabelled synthetic'))
        prepared_public = []
        for name, job, expected, diagnostic in public_cases:
            path = work / 'jobs' / (name + '.json')
            save(path, job)
            prepared_public.append({'case': name, 'job': str(path), 'expected': expected, 'expected_error_contains': diagnostic})
        # Preserve the first known synthetic positive before qualification of
        # any rejection. Public producers then become available for downstream
        # integration while the remaining bounded controls finish.
        cases = cases[:1] + prepared_public[:2] + cases[1:] + prepared_public[2:]
        save(work / 'case-plan.json', {'status': 'prepared_not_executed', 'cases': cases})
    if a.prepare_only:
        print(json.dumps({'status':'prepared_not_executed','cases':len(cases),'case_plan':str(work/'case-plan.json')}));return
    assert a.binary is not None and a.runtime is not None
    binary = a.binary.resolve();runtime = a.runtime.resolve();before = sha(binary)
    (work/'outputs').mkdir()
    result_cases = []
    for case in cases[:1] if a.expect_unimplemented else cases:
        assert sha(binary) == before, 'binary changed during qualification'
        out, result, command, elapsed = cli(binary,runtime,a.project_root,work,case)
        if a.expect_unimplemented:
            assert result.returncode != 0 and 'indoor' in result.stderr and any(t in result.stderr.lower() for t in ['unsupported operation','unknown operation','unrecognized subcommand']), result.stderr
            assert not out.exists()
            evidence={'status':'red_before_implementation','positive_job_expected_to_succeed_after_P2':True,'returncode':result.returncode,'binary_sha256':before,'driver_sha256':sha(Path(__file__)),'job_sha256':sha(Path(case['job'])),'command':command,'stderr':result.stderr,'output_published':False,'other_cases_executed':0}
            save(work/'red-before-implementation.json',evidence)
            print(json.dumps(evidence));return
        if case['expected'] == 'reject':
            assert result.returncode != 0 and not out.exists(), (case,result.stderr)
            assert case['expected_error_contains'] in result.stderr, (case, result.stderr)
        else:
            assert result.returncode == 0, (case,result.stderr)
            if case['case'] in ['accepted-known-fixture','ambient-sidecar','known-fixture-replay']:
                assert_baseline(out,read(case['job']))
            if case['case'] in ['accepted-known-fixture','ambient-sidecar','known-fixture-replay','zero-measures','empty-buildings','zero-selected']:
                assert_cells(out)
            if case['case'] in ['empty-buildings','zero-selected']: assert read(out/'bundle.json')['tables']['building']['rows'] == []
            if case['case'] == 'raster-nodata':
                row=read(out/'bundle.json')['tables']['terrain_tile']['rows'][0]
                assert row['nodata_status']=='observed' and '-9999' in row['nodata_encoding']
                assert_cells(out, 'nodata')
            if case['case'] == 'raster-internal_mask':
                assert_cells(out, 'internal_mask')
            if case['case'] == 'zero-measures':
                row = read(out/'bundle.json')['tables']['building']['rows'][0]
                assert row['height_m'] == row['source_confidence'] == 0
                assert row['height_m_status'] == row['source_confidence_status'] == 'estimated'
            if case['case'] == 'invalid-selected-only':
                counts = read(out / 'admission.json')['counts']
                assert counts['selected_records'] == counts['excluded_selected_geometry'] == 1
                assert counts['admitted_buildings'] == counts['unknown_location_records'] == 0
                assert read(out / 'selection-domain.json')['source_complete_for_declared_selection'] is False
            if case['case'] in ['public-original', 'public-replay']:
                assert_public(out, read(case['job']))
            manifest = read(out / 'manifest.json')
            if a.expected_commit:
                assert manifest['code_commit'] == a.expected_commit, manifest['code_commit']
            if a.require_clean:
                assert manifest['parameters']['build_source_dirty'] is False
            assert manifest['parameters']['executable_sha256'] == before
            assert 'seccomp' in manifest['parameters']['offline_enforcement']
            verification=subprocess.run([str(binary),'--runtime',str(runtime),'--offline','manifest','verify','--input',str(out/'manifest.json')],cwd=a.project_root,capture_output=True,text=True)
            assert verification.returncode == 0,verification.stderr
            physical = physical_query(runtime, out, baseline=case['case'] == 'accepted-known-fixture')
            save(work / 'jobs' / (case['case'] + '.physical.json'), physical)
            if case['case'] in ['known-fixture-replay', 'public-replay']:
                prior = work / 'outputs' / ('accepted-known-fixture' if case['case'] == 'known-fixture-replay' else 'public-original')
                for filename in ['building.parquet', 'terrain_tile.parquet', 'admission.json', 'selection-domain.json', 'terrain-cells.json']:
                    assert sha(out / filename) == sha(prior / filename), filename
        result_cases.append({'case':case['case'],'status':'passed','expectation':case['expected'], 'command': command,
            'returncode': result.returncode, 'elapsed_seconds': elapsed, 'job_sha256': sha(case['job']),
            'expected_error_contains': case.get('expected_error_contains'), 'stdout_sha256': hashlib.sha256(result.stdout.encode()).hexdigest(),
            'stderr_sha256': hashlib.sha256(result.stderr.encode()).hexdigest(), 'process_group_clean': True,
            'output_published': out.exists()})
        save(work / 'progress.json', {'status': 'running', 'completed_cases': result_cases})
        print(json.dumps({'case': case['case'], 'status': 'passed', 'expectation': case['expected'], 'elapsed_seconds': elapsed}),flush=True)
    assert sha(binary)==before,'binary changed during qualification'
    save(work/'qualification.json',{'status':'passed','binary_sha256':before,'driver_sha256':sha(Path(__file__)),
        'runtime_sha256':sha(runtime),'expected_commit':a.expected_commit,'clean_source_required':a.require_clean,
        'checks_passed':len(result_cases),'cases':result_cases,'scope':'Actual offline CLI, physical GeoParquet, native raster mask/value, source-integrity, selection, rights and deterministic replay qualification. No calibration or indoor-performance claim.',
        'schema_correction':'The preparatory scaffold predated accepted P1 terrain URI semantics: asset_uri remains the original immutable receipt URI; the unchanged local TIFF is verified through uncertainty_metadata.local_asset_path.',
        'public_qualified': bool(a.public_job)})


if __name__ == '__main__':
    main()

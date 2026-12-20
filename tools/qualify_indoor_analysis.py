#!/usr/bin/env python3
"""Execute P3 with native spatial inputs and independent numerical answers.

The geometric expectations below are authored rectangles and elementary area
arithmetic, frozen before the analysis invocation. DuckDB/PROJ only encode the
inputs; the application performs its own intersections and unions. This driver
does not implement propagation, acquire data, or modify an existing protocol.
Every accepted producer is checked by the actual offline manifest verifier.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
import math
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


IMPORT = load_module('indoor_import_qualification', ROOT / 'tools/qualify_indoor_import.py')
ORACLE = load_module('independent_indoor_contracts', ROOT / 'tests/test_indoor_contracts.py')
read, save, sha, reference = IMPORT.read, IMPORT.save, IMPORT.sha, IMPORT.reference


def close(actual, expected, tolerance=2e-6):
    assert actual is not None and math.isfinite(actual)
    assert abs(actual - expected) <= max(tolerance, abs(expected) * 1e-8), (actual, expected)


def replace_slots(value, slots):
    if isinstance(value, str):
        return slots.get(value, value)
    if isinstance(value, list):
        return [replace_slots(v, slots) for v in value]
    if isinstance(value, dict):
        return {k: replace_slots(v, slots) for k, v in value.items()}
    return value


def p2_slots(directory):
    return {'__P2_BUNDLE_PATH__': str(directory / 'bundle.json'),
            '__P2_BUNDLE_SHA256__': sha(directory / 'bundle.json'),
            '__P2_MANIFEST_SHA256__': sha(directory / 'manifest.json'),
            '__P2_SELECTION_DOMAIN_SHA256__': sha(directory / 'selection-domain.json'),
            '__P2_ADMISSION_SHA256__': sha(directory / 'admission.json')}


def bind(job, protocol, directory):
    result = replace_slots(copy.deepcopy(job), p2_slots(directory))
    block = replace_slots(copy.deepcopy(protocol['indoor_contracts_template']), p2_slots(directory))
    for scenario in block['scenarios']:
        scenario['scenario_manifest_sha256'] = ORACLE.fingerprint(scenario['definition'])
    result['parameters']['indoor_contracts'] = block
    return result


class Qualification:
    def __init__(self, args):
        self.args = args
        self.work = args.work_dir.resolve()
        self.work.mkdir(parents=True, exist_ok=False)
        for name in ['jobs', 'sources', 'outputs', 'logs']:
            (self.work / name).mkdir()
        self.binary = args.binary.resolve()
        self.binary_sha = sha(self.binary)
        self.runtime = args.runtime.resolve()
        self.runtime_sha = sha(self.runtime)
        self.config = read(self.runtime)
        self.cases = []
        self.checks = []
        self.producers = []
        self.started = time.time()
        save(self.work / 'started.json', {'status': 'running', 'driver': reference(__file__),
             'executable': reference(self.binary), 'runtime': reference(self.runtime),
             'qualification_kind': args.identity_label,
             'numeric_oracles': reference(ROOT / 'fixtures/indoor/entry-loss-oracles.json')})

    def invoke(self, name, arguments, accepted=True, fragment=None):
        assert sha(self.binary) == self.binary_sha and sha(self.runtime) == self.runtime_sha
        command = [str(self.binary), '--offline', '--runtime', str(self.runtime), *map(str, arguments)]
        start = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        stdout = self.work / 'logs' / (name + '.stdout')
        stderr = self.work / 'logs' / (name + '.stderr')
        stdout.write_text(result.stdout)
        stderr.write_text(result.stderr)
        passed = (result.returncode == 0) if accepted else (result.returncode != 0)
        if fragment is not None:
            passed = passed and fragment in result.stderr
        record = {'case': name, 'command': command, 'returncode': result.returncode,
                  'expected': 'accept' if accepted else 'reject', 'passed': passed,
                  'seconds': time.monotonic() - start, 'stdout': reference(stdout), 'stderr': reference(stderr)}
        self.cases.append(record)
        save(self.work / 'progress.json', {'cases': self.cases, 'checks': self.checks})
        print(json.dumps({'case': name, 'passed': passed, 'returncode': result.returncode}), flush=True)
        assert passed, result.stderr or result.stdout
        return result

    def execute(self, name, job, accepted=True, fragment=None):
        path = self.work / 'jobs' / (name + '.json')
        save(path, job)
        output = self.work / 'outputs' / name
        op = job['operation']
        if op.startswith('indoor-'):
            command = ['indoor', op.removeprefix('indoor-'), '--manifest', path, '--output', output]
        else:
            command = ['run', '--job', path, '--output', output]
        self.invoke(name, command, accepted, fragment)
        if accepted:
            self.invoke(name + '-manifest', ['manifest', 'verify', '--input', output / 'manifest.json'])
        else:
            assert not (output / 'manifest.json').exists(), 'rejected run published a completed manifest'
        return output

    def query(self, sql):
        tool = self.config['tools']['duckdb']
        spatial = self.config['spatial']
        assert sha(tool['path']) == tool['sha256'] and sha(spatial['path']) == spatial['sha256']
        literal = lambda v: "'" + str(v).replace("'", "''") + "'"
        command = [tool['path'], '-batch', '-json', '-no-init', '-c',
                   'SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; LOAD '
                   + literal(spatial['path']) + ';' + sql]
        result = subprocess.run(command, capture_output=True, text=True, timeout=90)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    def check(self, name, details):
        self.checks.append({'check': name, 'passed': True, 'details': details})
        save(self.work / 'progress.json', {'cases': self.cases, 'checks': self.checks})

    def handoff(self, name, out):
        manifest = read(out / 'manifest.json')
        item = {'name': name, 'bundle': reference(out / 'bundle.json'),
                'manifest': reference(out / 'manifest.json'), 'run_id': manifest['run_id'],
                'analysis': reference(out / 'indoor-analysis.json'),
                'allocation_audit': reference(out / 'indoor-allocation-audit.json'),
                'executable': reference(self.binary), 'identity_label': self.args.identity_label}
        self.producers.append(item)
        save(self.work / 'p4-handoff.json', {'schema_version': 'track05-actual-p3-handoff-1',
             'status': 'actual_native_producers', 'producers': self.producers})


def rectangle(x, y, width, height):
    return f'POLYGON(({x} {y},{x+width} {y},{x+width} {y+height},{x} {y+height},{x} {y}))'


def synthetic_inputs(q):
    point = q.query("SELECT ST_X(p) x,ST_Y(p) y FROM (SELECT ST_Transform(ST_Point(145.72,-16.90),'EPSG:7844','EPSG:9473',always_xy:=true) p);")[0]
    x, y = round(point['x']), round(point['y'])
    cells = []
    footprints = []
    # code, x offset, population, target width, independent union area
    specs = [('disjoint',0,100,10,50), ('duplicate',100,100,10,50),
             ('overlap',200,100,10,40), ('empty',300,40,10,0),
             ('zero',400,0,10,20), ('sliver',500,100,10,1e-6),
             ('fraction',600,100,7.5,20), ('boundary_a',700,100,10,10),
             ('boundary_b',710,200,10,20), ('unknown_a',800,100,20,20),
             ('unknown_b',810,None,None,0), ('partial',1000,100,10,20)]
    for code, dx, population, target_width, union_area in specs:
        cells.append({'code': code, 'native_code': 'MB_' + code, 'target_code': 'SA1_' + ('unknown_a' if code == 'unknown_b' else code),
                      'population': population, 'wkt': rectangle(x+dx,y,10,10),
                      'target_wkt': rectangle(x+dx,y,target_width,10) if target_width else None,
                      'target_weight': .75 if code == 'fraction' else 1,
                      'expected_union_area_m2': union_area})
        if code in ['disjoint','duplicate']:
            footprints.extend([rectangle(x+dx,y,2,10),rectangle(x+dx+5,y,3,10)])
            if code == 'duplicate':
                footprints.append(rectangle(x+dx,y,2,10))
        elif code == 'overlap':
            footprints.extend([rectangle(x+dx,y,2,10),rectangle(x+dx+1,y,3,10)])
        elif code in ['zero','fraction','unknown_a','partial']:
            footprints.append(rectangle(x+dx,y,2,10))
        elif code == 'sliver':
            footprints.append(rectangle(x+dx+1,y,1e-7,10))
        elif code == 'boundary_a':
            footprints.append(rectangle(x+dx+9,y,3,10))
    sql_rows = []
    for cell in cells:
        sql_rows.append((cell['native_code'], cell['wkt']))
        if cell['target_wkt']:
            sql_rows.append((cell['target_code'], cell['target_wkt']))
    for i, wkt in enumerate(footprints):
        sql_rows.append(('building_' + str(i), wkt))
    values = ','.join("('" + key + "','" + wkt + "')" for key,wkt in sql_rows)
    transformed = q.query("SELECT id,hex(ST_AsWKB(ST_Multi(g))) geometry,ST_AsGeoJSON(g) geojson FROM (SELECT id,ST_Transform(ST_GeomFromText(wkt),'EPSG:9473','EPSG:7844',always_xy:=true) g FROM (VALUES " + values + ") t(id,wkt));")
    encoded = {r['id']:r for r in transformed}
    # A geographic selection boundary deliberately crosses the eastern cell.
    p = q.query(f"SELECT ST_X(p) lon,ST_Y(p) lat FROM (SELECT ST_Transform(ST_Point({x+1005},{y+5}),'EPSG:9473','EPSG:7844',always_xy:=true) p);")[0]
    IMPORT.BBOX = [145.70,-16.93,p['lon'],-16.87]
    features = [{'type':'Feature','properties':{'height':None,'confidence':None},
                 'geometry':encoded['building_'+str(i)]['geojson']} for i in range(len(footprints))]
    source_dir = q.work / 'sources'
    p2_job = IMPORT.make_source(source_dir / 'p2', features, list(range(1,len(features)+1)))
    p2 = q.execute('synthetic-import',p2_job)
    authored = source_dir / 'authored-cohort.json'
    save(authored, {'schema_version':'synthetic-indoor-rectangles-1','source_crs':'EPSG:9473',
                   'meaning':'Authored mathematical inputs; no measured people, buildings or service claim.',
                   'cells':cells,'footprints_wkt':footprints,
                   'oracles':{'disjoint':50,'duplicate':50,'overlap':40,'empty':0,'zero':20,
                              'sliver_positive_area':True,'fraction_uncovered_population':25,
                              'boundary_a_area':10,'boundary_b_area':20,
                              'unknown_denominator':None,'partial_domain_conditional_population':0}})
    receipt = IMPORT.receipt(authored,'population_geometry')
    receipt['asset_uri'] = str(authored)
    receipt['source_crs'] = 'EPSG:7844'
    receipt['native_geography'] = 'Authored MB/SA1 mathematical rectangles encoded through pinned PROJ'
    bundle = read(ROOT / 'fixtures/indoor/minimal.json')
    bundle['tables'] = {k:v for k,v in bundle['tables'].items() if k in ['source_release','area','population']}
    for table in bundle['tables'].values():
        table['rows'] = []
    bundle['tables']['source_release']['rows'] = [receipt]
    membership = {}
    for cell in cells:
        membership.setdefault(cell['target_code'],[]).append(cell['native_code'])
        for kind,code in [('MB',cell['native_code']),('SA1',cell['target_code'])]:
            if kind == 'SA1' and cell['target_wkt'] is None:
                continue
            bundle['tables']['area']['rows'].append({'schema_version':'0.1.0',
                'source_release_id':receipt['source_release_id'],'run_id':None,
                'area_type':kind,'area_code':code,'geography_version':'ASGS2021',
                'area_name':code,'valid_from':'2021-07-01','valid_to':None,
                'publisher':'Synthetic mathematical fixture','boundary_version':'authored-rectangles-v1',
                'is_spatial':True,'geometry':encoded[code]['geometry'].lower()})
            count = cell['population']
            target = kind == 'SA1'
            if target:
                count = None if code == 'SA1_unknown_a' else count * cell['target_weight']
            status = 'unknown' if count is None else ('estimated' if target else 'observed')
            bundle['tables']['population']['rows'].append({'schema_version':'0.1.0',
                'source_release_id':receipt['source_release_id'],'run_id':None,
                'area_type':kind,'area_code':code,'geography_version':'ASGS2021',
                'population_concept':'usual_resident_persons_area_allocated' if target else 'usual_resident_persons',
                'reference_period':'2021-08-10','source_count':None if target else count,
                'source_count_status':'not_applicable' if target else status,
                'population_estimate':count if target else None,
                'population_estimate_status':status if target else 'not_applicable',
                'value_status':status,'allocation_method':'authored_synthetic_arithmetic' if target else None,
                'period_type':'day','date_precision':'day'})
    source_bundle = source_dir / 'source-only-bundle.json'
    save(source_bundle,bundle)
    crosswalk_job = {'operation':'crosswalk','assets':[],'dependencies':[reference(source_bundle)],
                    'parameters':{'source_area_type':'MB','source_geography_version':'ASGS2021',
                     'source_codes':[c['native_code'] for c in cells],
                     'target_area_type':'SA1','target_geography_version':'ASGS2021',
                     'target_codes':sorted(membership),'reference_period':'2021',
                     'period_type':'calendar_year','date_precision':'year','verify_candidates':True}}
    population = q.execute('synthetic-crosswalk',crosswalk_job)
    output = read(population / 'bundle.json')
    cohort = source_dir / 'cohort-receipt.json'
    save(cohort, {'schema_version':'track05-synthetic-cohort-1','status':'passed',
                  'evidence_kind':'authored_known_answer_population_with_actual_native_crosswalk',
                  'authored':reference(authored),'crosswalk_producer':reference(population / 'manifest.json'),
                  'full_cohort_manifest':membership,
                  'native_population_rows':[r for r in output['tables']['population']['rows'] if r['area_type']=='MB'],
                  'sa1_population_rows':[r for r in output['tables']['population']['rows'] if r['area_type']=='SA1']})
    return p2,population,cohort,membership,cells,p2_job


def synthetic_job(q,p2,population,cohort,membership):
    original = read(q.args.public_template)
    protocol = read(original['assets'][0]['path'])
    protocol['protocol_id'] = 'track05-native-synthetic-matrix-v1'
    protocol['native_context_dependencies'] = []
    protocol['native_context_limits'] = ['Authored synthetic cohort; no empirical health or rural inference.']
    population_bundle = read(population/'bundle.json')
    p2_bundle = read(p2/'bundle.json')
    domain = read(p2/'selection-domain.json')
    admission = read(p2/'admission.json')
    sources = population_bundle['tables']['source_release']['rows'] + p2_bundle['tables']['source_release']['rows']
    source_hashes = sorted([{'source_release_id':s['source_release_id'],'sha256':s['sha256']} for s in sources],key=lambda s:s['source_release_id'])
    protocol['complete_population_support'] = {
        **reference(cohort),'canonical_dependency':reference(population/'bundle.json'),
        'native_mb_count':sum(map(len,membership.values())),'observed_zero_mb_count':1,
        'native_population_total_persons':None,'native_population_concept':'usual_resident_persons',
        'native_population_basis':'source_count','target_population_concept':'usual_resident_persons_area_allocated',
        'target_population_basis':'population_estimate','population_reference_period':'2021-08-10',
        'crosswalk_weight_basis':'area','crosswalk_reference_period':'2021','geography_version':'ASGS2021',
        'full_cohort_manifest':membership}
    protocol['qualified_source_expectations'] = {
        'building_original_sha256':domain['source_asset_sha256'],
        'selection_rule':domain['method'],'selection_bbox_xy':domain['bbox_xy'],
        'selection_crs':domain['native_crs'],
        'expected_selected_source_records':admission['counts']['selected_records'],
        'terrain_asset_sha256':p2_bundle['tables']['terrain_tile']['rows'][0]['asset_sha256']}
    base = copy.deepcopy(protocol['indoor_contracts_template']['scenarios'][0]['definition'])
    base['feature_source_hashes'] = source_hashes
    base['assumptions'] = ['Authored synthetic qualification; not empirical evidence.']
    base['model_parameters']['population_allocation']['cohort_receipt_sha256'] = sha(cohort)
    base['weight_method'] = 'mb_uniform_area_to_footprint_union'
    base['model_parameters']['population_allocation']['method'] = base['weight_method']
    definitions = []
    for name,method in [('areal','mb_uniform_area_to_footprint_union'),('conditional','mb_footprint_area_conditional')]:
        d = copy.deepcopy(base)
        d['scenario_id']=name
        d['weight_method']=method
        d['model_parameters']['population_allocation']['method']=method
        definitions.append(d)
    for i,case in enumerate(read(ROOT/'fixtures/indoor/entry-loss-oracles.json')['model_cases']):
        d=copy.deepcopy(base)
        d['scenario_id']='oracle_'+str(i)
        for key in ['material_class','frequency_ghz','facade_elevation_angle_degrees']:
            d['model_parameters'][key]=case[key]
        d['model_parameters']['nonexceedance_probabilities']={'lower':case['nonexceedance_probability'],'upper':case['nonexceedance_probability']}
        definitions.append(d)
    for loss in [20,30]:
        d=copy.deepcopy(base)
        d.update({'scenario_id':'=1+1' if loss==20 else 'synthetic_loss_30',
                  'model_kind':'stipulated_entry_loss','outdoor_evidence_kind':'quantitative_power',
                  'attenuation_statistic':'authored_synthetic_constant_loss',
                  'exposure_definition':'Authored loss at least25dB; no clinical interpretation'})
        p=d['model_parameters']
        for key in ['reference','frequency_ghz','material_class','material_basis','facade_elevation_angle_degrees','angle_basis','nonexceedance_probabilities']:
            p.pop(key,None)
        p.update({'parameter_version':'indoor-stipulated-loss-v1','loss_lower_db':loss,'loss_upper_db':loss,
                  'outdoor_power_dbm':-90,'outdoor_power_evidence':'authored_synthetic_arithmetic',
                  'exposure_predicate':{'metric':'entry_loss_db','comparison':'>=','threshold':25}})
        definitions.append(d)
    d=copy.deepcopy(base)
    d.update({'scenario_id':'ordinal_unknown','model_kind':'ordinal_susceptibility',
              'metric_kind':'attenuation_scenario','outdoor_evidence_kind':'ordinal_prediction',
              'attenuation_statistic':None})
    definitions.append(d)
    protocol['indoor_contracts_template']['scenarios']=[{'scenario_manifest_sha256':'__BOUND_SCENARIO_SHA256__:'+d['scenario_id'],'definition':d} for d in definitions]
    protocol['public_acceptance']={'meaning':'Synthetic known answers are checked independently by the native driver.'}
    protocol_path=q.work/'sources'/('synthetic-protocol-'+sha(p2/'manifest.json')[:16]+'-'+sha(population/'manifest.json')[:16]+'.json')
    save(protocol_path,protocol)
    receipt=IMPORT.receipt(protocol_path,'protocol')
    receipt['source_crs']=None
    job={'operation':'indoor-scenarios','assets':[{'role':'protocol','path':str(protocol_path),'receipt':receipt}],
         'dependencies':[reference(population/'bundle.json'),reference(p2/'bundle.json')],
         'parameters':copy.deepcopy(original['parameters'])}
    job['parameters'].update({'protocol_id':protocol['protocol_id'],'protocol_sha256':sha(protocol_path),
        'target_areas':[{'area_type':'SA1','area_code':code,'geography_version':'ASGS2021'} for code in sorted(membership)],
        'cohort_receipt':reference(cohort),
        'p2_producer':{'bundle_sha256':sha(p2/'bundle.json'),'manifest_sha256':sha(p2/'manifest.json'),
                       'selection_domain_sha256':sha(p2/'selection-domain.json'),'admission_sha256':sha(p2/'admission.json')}})
    return bind(job,protocol,p2),protocol


def common_assertions(q,out):
    analysis=read(out/'indoor-analysis.json')
    rows=read(out/'bundle.json')['tables']['indoor_viability']['rows']
    assert rows
    for row in rows:
        assert all(row[k] is None for k in ['calibrated_score','score_lower','score_upper','interval_level','validation_receipt_uri','validation_receipt_sha256'])
        assert row['assessment_status'] in ['scenario_only','not_estimable']
        assert row['calibrated_score_status']=='not_applicable'
        if row['eligible_population_persons'] is not None:
            close(row['evaluated_population_persons']+row['unevaluated_population_persons'],row['eligible_population_persons'])
    projection=analysis['scientific_projection']
    assert ORACLE.fingerprint(projection)==analysis['scientific_projection_sha256']
    projected=projection['canonical_result_rows']
    canonical=[{k:v for k,v in r.items() if k!='run_id'} for r in rows]
    key=lambda r:(r['scenario_id'],r['area_type'],r['area_code'],r['geography_version'])
    assert sorted(projected,key=key)==sorted(canonical,key=key)
    assert analysis['native_context']['health_rates_downscaled'] is False
    assert analysis['native_context']['empirical_rural_holdout_validated'] is False
    for endpoint in analysis['illustrative_endpoint_sensitivities']:
        assert endpoint['assessment_status']=='not_estimable' and endpoint['matched_sample_count']==0
    return analysis,rows,read(out/'indoor-allocation-audit.json')


def assert_synthetic(q,out,cells):
    analysis,rows,audit=common_assertions(q,out)
    indexed={c['native_area']['area_code']:c for c in audit['cells']}
    for source in cells:
        cell=indexed[source['native_code']]
        if source['code']=='sliver':
            assert cell['footprint_union_area_m2']>0
        else:
            close(cell['footprint_union_area_m2'],source['expected_union_area_m2'])
        allocations={a['scenario_id']:a for a in cell['scenario_allocations']}
        if source['population'] is None:
            assert allocations['areal']['eligible_population_persons'] is None
            assert allocations['areal']['evaluated_population_persons'] is None
            continue
        expected_eligible=source['population']*source['target_weight']
        close(allocations['areal']['eligible_population_persons'],expected_eligible)
        expected_areal=source['population']*source['expected_union_area_m2']/100
        close(allocations['areal']['evaluated_population_persons'],expected_areal)
        if source['code']=='sliver':
            assert allocations['areal']['evaluated_population_persons']>0
        expected_conditional=expected_eligible if source['expected_union_area_m2']>0 and source['code']!='partial' else 0
        close(allocations['conditional']['evaluated_population_persons'],expected_conditional)
        close(allocations['ordinal_unknown']['evaluated_population_persons'],0)
        assert cell['source_domain_complete'] is (source['code']!='partial')
    duplicate=indexed['MB_duplicate']
    close(duplicate['raw_footprint_intersection_area_sum_m2'],70)
    assert len(duplicate['source_geometry_hashes']['building_keys_and_geometry_hashes'])==3
    weights=sorted(w['weight_persons'] for a in duplicate['scenario_allocations'] if a['scenario_id']=='conditional' for w in a['unit_weights'])
    assert len(weights)==2
    close(weights[0],40)
    close(weights[1],60)
    unknown=[r for r in rows if r['area_code']=='SA1_unknown_a']
    assert all(r['eligible_population_persons'] is None and r['evaluated_population_persons'] is None for r in unknown)
    summaries=[s for s in audit['target_summaries'] if s['target_area']['area_code']=='SA1_unknown_a']
    assert all(s['missing_population_cell_count']==1 for s in summaries)
    for s in summaries:
        close(s['partial_known_population'],100)
    models={m['scenario_id']:m for m in analysis['model_evaluations']}
    for i,case in enumerate(read(ROOT/'fixtures/indoor/entry-loss-oracles.json')['model_cases']):
        assert abs(models['oracle_'+str(i)]['attenuation_lower_db']-case['entry_loss_db']) <= case['absolute_tolerance_db']
        assert abs(models['oracle_'+str(i)]['attenuation_upper_db']-case['entry_loss_db']) <= case['absolute_tolerance_db']
    close(models['=1+1']['indoor_power_lower_dbm'],-110)
    close(models['synthetic_loss_30']['indoor_power_lower_dbm'],-120)
    low=next(r for r in rows if r['area_code']=='SA1_disjoint' and r['scenario_id']=='=1+1')
    high=next(r for r in rows if r['area_code']=='SA1_disjoint' and r['scenario_id']=='synthetic_loss_30')
    close(low['exposed_population_lower_persons'],0)
    close(low['exposed_population_upper_persons'],50)
    close(high['exposed_population_lower_persons'],50)
    close(high['exposed_population_upper_persons'],100)
    assert audit['global_native_mass']['source_population'] is None
    assert audit['global_native_mass']['complete_native_mb_count']==12
    assert audit['global_native_mass']['observed_zero_mb_count']==1
    q.check('synthetic-native-known-answers',{'native_cells':12,'target_areas':11,'scenarios':27,
             'model_reference_vectors':22,'result_rows':len(rows),'duplicate_union_m2':50,
             'overlap_union_m2':40,'positive_sliver_retained':True,'partial_domain_unevaluated':True,
             'missing_native_denominator_preserved':True,'observed_zero_preserved':True,
             'synthetic_rf_subtraction_dbm':[-110,-120],'unknown_exposure_upper_retained':True})


def assert_public(q,out):
    analysis,rows,audit=common_assertions(q,out)
    assert len(rows)==16 and len(analysis['model_evaluations'])==8 and len(audit['cells'])==16
    mass=audit['global_native_mass']
    assert mass['complete_native_mb_count']==16 and mass['observed_zero_mb_count']==5
    close(mass['source_population'],906)
    close(mass['allocated_target_population']+mass['crosswalk_uncovered_population'],906)
    for scenario in {r['scenario_id'] for r in rows}:
        selected=[r for r in rows if r['scenario_id']==scenario]
        close(sum(r['eligible_population_persons'] for r in selected),906)
        assert all(r['assessment_status']=='scenario_only' for r in selected)
    assert all(r['exposed_population_lower_persons'] is None and r['exposed_population_upper_persons'] is None for r in rows)
    context=analysis['native_context']
    assert len(context['health_and_seifa'])==11 and len(context['mmm'])==2
    assert all(r['native_area']['area_type']=='SA2' and r['native_area']['area_code']=='306011138' for r in context['health_and_seifa'])
    q.check('frozen-public-full-cohort',{'scenarios':8,'result_rows':16,'native_mesh_blocks':16,
             'observed_zero_mesh_blocks':5,'eligible_people_each_scenario':906,
             'health_and_seifa_native_sa2_rows':11,'mmm_native_sa1_rows':2,
             'scores_and_clinical_endpoint_estimates':None})


def mutated_job(q,base,protocol,p2,name,change):
    modified=copy.deepcopy(protocol)
    change(modified)
    path=q.work/'sources'/('negative-policy-'+name+'.json')
    save(path,modified)
    job=copy.deepcopy(base)
    job['assets'][0]['path']=str(path)
    job['assets'][0]['receipt']=IMPORT.receipt(path,'protocol')
    job['assets'][0].pop('terms_path',None)
    job['assets'][0]['receipt']['source_crs']=None
    job['parameters']['protocol_sha256']=sha(path)
    return bind(job,modified,p2)


def overlapping_native_job(q,p2,membership):
    """Create equal overlap and gap; ordinary mass sums cannot detect this."""
    authored=read(q.work/'sources/authored-cohort.json')
    cell=next(c for c in authored['cells'] if c['code']=='unknown_b')
    match=re.match(r'POLYGON\(\(([-.0-9]+) ([-.0-9]+),',cell['wkt'])
    x,y=map(float,match.groups())
    cell['wkt']=rectangle(x-5,y,10,10)
    authored['intentional_negative_control']='Two MBs overlap by50m2 and leave50m2 gap in their200m2 SA1; reject before allocation.'
    asset=q.work/'sources/overlap-gap-authored.json'
    save(asset,authored)
    receipt=IMPORT.receipt(asset,'overlap_gap_geometry')
    receipt['asset_uri']=str(asset)
    receipt['source_crs']='EPSG:7844'
    bundle=read(q.work/'sources/source-only-bundle.json')
    geometry=q.query("SELECT lower(hex(ST_AsWKB(ST_Multi(ST_Transform(ST_GeomFromText('"+cell['wkt']+"'),'EPSG:9473','EPSG:7844',always_xy:=true))))) geometry;")[0]['geometry']
    for row in bundle['tables']['area']['rows']:
        if row['area_code']=='MB_unknown_b':
            row['geometry']=geometry
    for table in ['area','population']:
        for row in bundle['tables'][table]['rows']:
            row['source_release_id']=receipt['source_release_id']
    bundle['tables']['source_release']['rows']=[receipt]
    source=q.work/'sources/overlap-gap-source-only.json'
    save(source,bundle)
    job=read(q.work/'jobs/synthetic-crosswalk.json')
    job['dependencies']=[reference(source)]
    population=q.execute('overlap-gap-crosswalk',job)
    produced=read(population/'bundle.json')
    cohort=q.work/'sources/overlap-gap-cohort.json'
    save(cohort,{'schema_version':'track05-synthetic-cohort-1','status':'passed',
                'evidence_kind':'authored_population_and_actual_crosswalk_intentional_geometry_negative',
                'full_cohort_manifest':membership,
                'native_population_rows':[r for r in produced['tables']['population']['rows'] if r['area_type']=='MB'],
                'sa1_population_rows':[r for r in produced['tables']['population']['rows'] if r['area_type']=='SA1']})
    return synthetic_job(q,p2,population,cohort,membership)[0]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--work-dir',type=Path,required=True)
    parser.add_argument('--binary',type=Path,required=True)
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--public-template',type=Path)
    parser.add_argument('--public-p2',type=Path)
    parser.add_argument('--identity-label',default='development_uncommitted')
    args=parser.parse_args()
    if args.public_p2 and not args.public_template:
        parser.error('--public-p2 requires --public-template')
    q=Qualification(args)
    try:
        p2,population,cohort,membership,cells,p2_job=synthetic_inputs(q)
        job,protocol=synthetic_job(q,p2,population,cohort,membership)
        save(q.work/'synthetic-freeze-receipt.json',{'status':'frozen_before_execution',
             'protocol':reference(job['assets'][0]['path']),'cohort':reference(cohort),
             'independent_oracles':reference(q.work/'sources/authored-cohort.json')})
        out=q.execute('synthetic',job)
        assert_synthetic(q,out,cells)
        q.handoff('synthetic-composite',out)
        replay=q.execute('synthetic-replay',job)
        assert read(out/'indoor-analysis.json')['scientific_projection']==read(replay/'indoor-analysis.json')['scientific_projection']
        q.check('synthetic-deterministic-replay',{'comparison':'complete scientific projection; only canonical row run_id excluded by declared schema'})
        modifications=[
            ('frequency-below-domain',lambda p:p['indoor_contracts_template']['scenarios'][0]['definition']['model_parameters'].__setitem__('frequency_ghz',.01),'frequency'),
            ('probability-endpoint',lambda p:p['indoor_contracts_template']['scenarios'][0]['definition']['model_parameters']['nonexceedance_probabilities'].__setitem__('lower',0),'probability'),
            ('unknown-material',lambda p:p['indoor_contracts_template']['scenarios'][0]['definition']['model_parameters'].__setitem__('material_class','unknown'),'material'),
            ('wrong-model-reference',lambda p:p['indoor_contracts_template']['scenarios'][0]['definition']['model_parameters']['reference'].__setitem__('pdf_sha256','0'*64),'reference'),
            ('ordinal-dbm',lambda p:p['indoor_contracts_template']['scenarios'][-1]['definition']['model_parameters'].__setitem__('outdoor_power_dbm',-90),'ordinal'),
            ('omitted-zero-cohort',lambda p:p['complete_population_support']['full_cohort_manifest'].__setitem__('SA1_zero',[]),'cohort'),
            ('height-weighting',lambda p:p['indoor_contracts_template']['scenarios'][0]['definition']['model_parameters']['population_allocation'].__setitem__('height_weighting','multiply_by_height'),'assumptions'),
        ]
        for name,change,fragment in modifications:
            negative=mutated_job(q,job,protocol,p2,name,change)
            q.execute(name,negative,False,fragment)
        wrong=copy.deepcopy(job)
        wrong['parameters']['p2_producer']['manifest_sha256']='0'*64
        q.execute('wrong-p2-manifest',wrong,False,'manifest')
        wrong=copy.deepcopy(job)
        wrong['parameters']['indoor_contracts']['scenarios'][0]['definition']['model_parameters']['frequency_ghz']=1
        wrong['parameters']['indoor_contracts']['scenarios'][0]['scenario_manifest_sha256']=ORACLE.fingerprint(wrong['parameters']['indoor_contracts']['scenarios'][0]['definition'])
        q.execute('frozen-policy-drift',wrong,False,'frozen protocol')
        for name,token in [('protocol-negative-zero','-0'),('protocol-integer-overflow','18446744073709551616')]:
            path=q.work/'sources'/(name+'.json')
            raw=json.dumps(protocol,indent=2)
            path.write_text(raw[:-1]+',"standalone_integer_guard":'+token+'}\n')
            wrong=copy.deepcopy(job)
            wrong['assets'][0]={'role':'protocol','path':str(path),'receipt':IMPORT.receipt(path,'protocol')}
            wrong['assets'][0]['receipt']['source_crs']=None
            wrong['parameters']['protocol_sha256']=sha(path)
            q.execute(name,wrong,False,'integer')
        overlapping=overlapping_native_job(q,p2,membership)
        q.execute('overlap-cancelled-by-gap',overlapping,False,'overlap')
        # Add an original record with unknown location. It cannot be silently
        # excluded to claim a complete conditional residential population.
        rows=[]
        import gzip
        for line in gzip.decompress(Path(p2_job['assets'][0]['path']).read_bytes()).splitlines():
            rows.append(json.loads(line))
        rows.append({'type':'Feature','properties':{'height':None,'confidence':None},'geometry':None})
        incomplete=IMPORT.make_source(q.work/'sources/p2-incomplete',rows,list(range(1,len(rows))))
        p2_incomplete=q.execute('incomplete-import',incomplete)
        variant,variant_protocol=synthetic_job(q,p2_incomplete,population,cohort,membership)
        # Each variant has a different immutable protocol path keyed to its P2
        # producer; the original frozen baseline is never overwritten.
        incomplete_out=q.execute('incomplete-source-domain',variant)
        analysis,_,audit=common_assertions(q,incomplete_out)
        assert all(not c['source_domain_complete'] for c in audit['cells'])
        assert all(a['evaluated_population_persons'] in [0,None] for c in audit['cells'] for a in c['scenario_allocations'] if a['scenario_id']=='conditional')
        q.check('unlocated-source-retains-conditional-unknowns',{'source_complete':False,'conditional_evaluated_known_people':0})
        q.handoff('incomplete-source-domain',incomplete_out)
        nodata=IMPORT.make_source(q.work/'sources/p2-nodata',rows[:-1],list(range(1,len(rows))),raster_variant='nodata')
        p2_nodata=q.execute('nodata-import',nodata)
        variant,_=synthetic_job(q,p2_nodata,population,cohort,membership)
        nodata_out=q.execute('nodata-context',variant)
        nodata_analysis,_,_=common_assertions(q,nodata_out)
        baseline_models=read(out/'indoor-analysis.json')['model_evaluations']
        normalize=lambda values:[{k:v for k,v in r.items() if k!='scenario_manifest_sha256'} for r in values]
        assert normalize(nodata_analysis['model_evaluations'])==normalize(baseline_models)
        assert read(p2_nodata/'terrain-cells.json')['summary']['nodata_cells']==1
        q.check('native-nodata-retained-without-rf-inference',{'native_nodata_cells':1,'rf_model_evaluations_identical':True})
        q.handoff('native-nodata-context',nodata_out)
        if args.public_p2:
            public_template=read(args.public_template)
            frozen=read(public_template['assets'][0]['path'])
            public=bind(public_template,frozen,args.public_p2.resolve())
            public_job=q.work/'jobs/public.json'
            save(public_job,public)
            save(q.work/'public-binding-receipt.json',{'status':'bound_before_execution',
                 'original_protocol':reference(public['assets'][0]['path']),
                 'slots':p2_slots(args.public_p2.resolve()),'resolved_job':reference(public_job),
                 'previous_policy_bytes_modified':False})
            out=q.execute('public',public)
            assert_public(q,out)
            q.handoff('public',out)
            replay=q.execute('public-replay',public)
            assert read(out/'indoor-analysis.json')['scientific_projection']==read(replay/'indoor-analysis.json')['scientific_projection']
            q.check('public-deterministic-replay',{'comparison':'complete scientific projection'})
            wrong=mutated_job(q,public,frozen,args.public_p2.resolve(),'public-stipulated-loss',
                  lambda p:p['indoor_contracts_template']['scenarios'][0]['definition'].__setitem__('model_kind','stipulated_entry_loss'))
            q.execute('public-stipulated-loss',wrong,False,'synthetic')
        save(q.work/'receipt.json',{'schema_version':'track05-native-analysis-qualification-1',
             'status':'passed','identity_label':args.identity_label,'executable':reference(q.binary),
             'runtime':reference(q.runtime),'driver':reference(__file__),'cases':q.cases,'checks':q.checks,
             'actual_producers':q.producers,'elapsed_seconds':time.time()-q.started,
             'qualification_scope':('native synthetic known answers and frozen bounded public scenario' if args.public_p2 else 'native synthetic known answers only')+'; no empirical calibration, no rural holdout claim'})
    except Exception as error:
        save(q.work/'receipt.json',{'schema_version':'track05-native-analysis-qualification-1',
             'status':'failed','identity_label':args.identity_label,'error':str(error),
             'executable':reference(q.binary),'runtime':reference(q.runtime),
             'cases':q.cases,'checks':q.checks})
        raise


if __name__=='__main__':
    main()

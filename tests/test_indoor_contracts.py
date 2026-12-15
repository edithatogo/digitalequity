"""Independent tiny Track05 contract oracle; no raster/propagation implementation."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import math
import struct
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]
OWNED = ('building', 'terrain_tile', 'indoor_viability')


def read(path):
    return json.loads(Path(path).read_text(), parse_int=checked_integer)


def packed(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


HASH_ALGORITHM = 'dhe-typed-json-f64-v1'


def checked_integer(token):
    if token == '-0':
        raise ValueError('indoor bare integer -0 is ambiguous; use 0 or -0.0')
    value = int(token)
    if not -(1 << 63) <= value <= (1 << 64) - 1:
        raise ValueError('indoor bare integer is outside i64/u64; do not round silently')
    return value


def typed_bytes(value):
    def encode(item):
        if item is None: return b'n'
        if item is True: return b't'
        if item is False: return b'f'
        if isinstance(item, str):
            raw = item.encode('utf-8')
            return b's' + str(len(raw)).encode() + b':' + raw
        if isinstance(item, int):
            checked_integer(str(item))
            return b'i' + str(item).encode() + b';'
        if isinstance(item, float):
            if not math.isfinite(item): raise ValueError('nonfinite indoor hash number')
            return b'd' + struct.pack('>d', item).hex().encode() + b';'
        if isinstance(item, list):
            return b'a' + str(len(item)).encode() + b'[' + b''.join(encode(v) for v in item) + b']'
        if isinstance(item, dict):
            return b'o' + str(len(item)).encode() + b'{' + b''.join(encode(k) + encode(item[k]) for k in sorted(item)) + b'}'
        raise TypeError('unsupported indoor hash value')
    return HASH_ALGORITHM.encode() + b'\n' + encode(value)


def fingerprint(value):
    return hashlib.sha256(typed_bytes(value)).hexdigest()

def scope_id(definition):
    normalized = deepcopy(definition)
    normalized['members'].sort(key=typed_bytes)
    return 'indoor-scope:' + fingerprint(normalized)


def reference_score(samples):
    """Decimal hand-oracle over explicitly synthetic weights; not calibration."""
    total = sum(Decimal(str(s['weight_persons'])) for s in samples)
    known = [s for s in samples if s['adequacy_probability'] is not None]
    evaluated = sum((Decimal(str(s['weight_persons'])) for s in known), Decimal(0))
    numerator = sum((Decimal(str(s['weight_persons'])) * Decimal(str(s['adequacy_probability'])) for s in known), Decimal(0))
    score = 100 * numerator / evaluated if evaluated else None
    return total, evaluated, total - evaluated, score


def semantic_errors(bundle):
    errors = []
    tables = {name: value['rows'] for name, value in bundle['tables'].items()}
    sources = {r['source_release_id']: r for r in tables.get('source_release', [])}
    runs = {r['run_id']: r for r in tables.get('run_manifest', [])}
    cats = read(ROOT/'contracts/0.1.0/catalogue.json')['tables']
    cats.update(read(ROOT/'contracts/track-05/0.1.0/catalogue.json')['tables'])

    def require(condition, detail):
        if not condition: errors.append(detail)

    def close(a,b):
        return math.isfinite(a) and math.isfinite(b) and abs(a-b) <= max(1e-8,abs(a)*1e-12,abs(b)*1e-12)

    def instant(value):
        return datetime.fromisoformat(value.replace('Z','+00:00'))

    def eligible(identity):
        s=sources.get(identity,{})
        return s.get('receipt_status')=='verified_asset' and s.get('analysis_eligibility')=='eligible'

    def source_hashes(values, run):
        seen=set();inputs={r['source_release_id'] for r in run['inputs']}
        for value in values:
            identity=value['source_release_id']
            require(identity not in seen,'duplicate indoor source support');seen.add(identity)
            require(eligible(identity) and identity in inputs and value['sha256']==sources.get(identity,{}).get('sha256'),'indoor source hash or admission mismatch')

    for table, rows in tables.items():
        spec=cats[table];keys=set()
        for r in rows:
            key=tuple(r[f] for f in spec['primary_key']);require(key not in keys,'duplicate primary key');keys.add(key)
            for fk in spec['foreign_keys']:
                values=tuple(r[f] for f in fk['fields'])
                if fk['nullable'] and all(v is None for v in values):continue
                targets={tuple(v[f] for f in fk['references']) for v in tables.get(fk['table'],[])}
                require(values in targets,'missing exact foreign key')
            if table in OWNED and r['source_release_id'] is not None:require(eligible(r['source_release_id']),'ineligible indoor source')
    exact={};raw_ids=set();raw_indices=set()
    for r in tables.get('building',[]):
        raw=r['raw_id_mapping']
        for field,seen in [('source_record_id',raw_ids),('source_record_index',raw_indices)]:
            if raw[field] is not None:
                key=(r['source_release_id'],raw[field]);require(key not in seen,'duplicate original building record identity');seen.add(key)
        if 'confidence' in raw['raw_properties'] and raw['raw_properties']['confidence'] is None:
            require(r['source_confidence'] is None,'source missing confidence cannot become observed')
        require(raw['source_asset_sha256']==sources.get(r['source_release_id'],{}).get('sha256'),'raw building source hash mismatch')
        require(raw['source_record_id'] is not None or raw['source_record_index'] is not None,'building raw identity absent')
        raw_height=raw['raw_properties'].get('height')
        if 'height' in raw['raw_properties'] and (raw_height is None or isinstance(raw_height,(int,float)) and raw_height<0):
            require(r['height_m'] is None,'source missing height cannot become a canonical measurement')
        if r['material_evidence'] in ['modelled','scenario']:
            require(r['material_status']=='estimated','assumed material cannot become observed')
        elif r['material_evidence']=='observed':
            require(r['material_status']=='observed','observed material status mismatch')
        exact.setdefault((r['source_release_id'],r['geometry']),[]).append(r)
    for rows in exact.values():
        if len(rows)>1:require(rows[0]['duplicate_group_id'] is not None and all(r['duplicate_group_id']==rows[0]['duplicate_group_id'] for r in rows),'unmarked exact duplicate footprint')
    for table in ['building','terrain_tile']:
        for r in tables.get(table,[]):
            a,b=r['acquired_from'],r['acquired_to']
            require((a is None)==(b is None),'partial acquisition interval')
            if a is not None and b is not None:require(instant(a)<instant(b),'empty or reversed acquisition interval')
            require((a is None)==(r['date_precision']=='unknown'),'capture precision disagrees with date support')
    assets=set()
    for r in tables.get('terrain_tile',[]):
        key=tuple(r[k] for k in ['source_release_id','asset_sha256','asset_uri']);require(key not in assets,'duplicate immutable terrain asset');assets.add(key)
        s=sources.get(r['source_release_id'],{})
        require(r['asset_sha256']==s.get('sha256') and r['asset_uri']==s.get('asset_uri'),'terrain asset is not immutable source receipt')
        require(r['horizontal_crs']==s.get('source_crs'),'terrain native CRS differs from source receipt')

    blocks={}
    for run_id,run in runs.items():
        block=run['parameters'].get('indoor_contracts')
        if block is None:continue
        scopes={};scenarios={};receipts={};scenario_ids=set()
        for item in block['network_scopes']:
            definition=item['definition'];identity=item['network_scope_id'];members=definition['members']
            require(identity not in scopes,'duplicate indoor scope');scopes[identity]=item
            require(identity==scope_id(definition),'network scope hash differs from immutable membership')
            keys=[packed(m) for m in members];require(len(set(keys))==len(keys),'duplicate scope member')
            if definition['scope_status']=='not_assessed':
                require(not members and definition['aggregation_rule']=='not_assessed' and definition['retail_wholesale_eligibility']=='unknown','empty scope must remain unassessed')
            else:
                require(bool(members) and definition['aggregation_rule']!='not_assessed','identified scope needs members')
                if definition['aggregation_rule']=='single_member':require(len(members)==1,'single scope has multiple members')
            for member in members:
                require(eligible(member['source_release_id']) and any(all(row[k]==v for k,v in member.items()) for row in tables.get('coverage_prediction',[])),'scope member does not resolve to exact admitted prediction')
        for item in block['scenarios']:
            d=item['definition'];h=item['scenario_manifest_sha256']
            require(h not in scenarios and d['scenario_id'] not in scenario_ids,'duplicate indoor scenario');scenarios[h]=item;scenario_ids.add(d['scenario_id'])
            require(h==fingerprint(d),'scenario definition checksum mismatch')
            require(d['network_scope_id'] in scopes,'scenario network scope is absent')
            require(instant(d['period_start'])<instant(d['period_end']),'scenario interval is empty or reversed')
            source_hashes(d['feature_source_hashes'],run)
            for member in scopes.get(d['network_scope_id'],{}).get('definition',{}).get('members',[]):
                require(any(v['source_release_id']==member['source_release_id'] for v in d['feature_source_hashes']),'scenario omits selected network source')
        receipt_uris=set();receipt_hashes=set()
        for item in block['validation_receipts']:
            h=item['validation_receipt_sha256'];uri=item['validation_receipt_uri'];d=item['definition']
            require(uri not in receipt_uris and h not in receipt_hashes,'duplicate indoor validation receipt');receipts[(uri,h)]=item;receipt_uris.add(uri);receipt_hashes.add(h)
            require(h==fingerprint(d),'synthetic reference checksum mismatch')
            require(len({r['sample_id'] for r in d['samples']})==len(d['samples']),'duplicate synthetic sample')
        blocks[run_id]=(scopes,scenarios,receipts)
    for r in tables.get('indoor_viability',[]):
        run=runs.get(r['run_id']);support=blocks.get(r['run_id'])
        require(support is not None,'indoor row lacks typed producer manifest')
        if support is None:continue
        scopes,scenarios,receipts=support
        scenario=scenarios.get(r['scenario_manifest_sha256'])
        require(scenario is not None,'indoor scenario hash not present')
        if scenario is None:continue
        d=scenario['definition']
        for f in ['scenario_id','network_scope_id','model_version','metric_definition_version','period_start','period_end','metric_kind','weight_method','attenuation_statistic']:
            require(r[f]==d[f],'row differs from exact indoor scenario: '+f)
        require(sorted(r['feature_source_hashes'],key=packed)==sorted(d['feature_source_hashes'],key=packed),'row source hashes differ from scenario')
        source_hashes(r['feature_source_hashes'],run)
        pop=next((p for p in tables.get('population',[]) if all(p[k]==r[k] for k in ['area_type','area_code','geography_version','population_concept','reference_period'])),None)
        if pop is None:continue
        lineage={pop['source_release_id']} if pop['source_release_id'] is not None else set()
        if pop['run_id'] is not None:
            lineage.update(i['source_release_id'] for i in runs[pop['run_id']]['inputs'])
        require(bool(lineage) and lineage.issubset({i['source_release_id'] for i in run['inputs']}) and lineage.issubset({i['source_release_id'] for i in r['feature_source_hashes']}),'population lineage is absent from indoor source support')
        value=pop[r['population_basis']];names=['eligible_population_persons','evaluated_population_persons','unevaluated_population_persons'];counts=[r[n] for n in names]
        if value is None:
            require(all(v is None for v in counts),'unknown source population became known')
            require(all(r[n+'_status']==pop[r['population_basis']+'_status'] for n in names),'population missingness reason was changed')
        else:
            require(all(v is not None for v in counts),'known population support is incomplete')
            if all(v is not None for v in counts):require(close(counts[0],value) and close(counts[1]+counts[2],value),'population conservation or native support mismatch')
            if r['assessment_status']=='not_estimable':require(r['evaluated_population_persons']==0,'not-estimable result invents evaluated support')
        for lower,upper,maximum in [('attenuation_lower_db','attenuation_upper_db',None),('exposed_population_lower_persons','exposed_population_upper_persons',value),('score_lower','score_upper',100)]:
            a,b=r[lower],r[upper];require((a is None)==(b is None),'partial indoor bounds')
            if a is not None and b is not None:
                require(a<=b,'unordered indoor bounds')
                if maximum is not None:require(b<=maximum+1e-8,'indoor bounds exceed support')
                if lower=='exposed_population_lower_persons':require(value is not None,'exposure bounds lack population denominator')
        if r['assessment_status']=='scenario_only':
            for field in ['attenuation_lower_db','attenuation_upper_db','exposed_population_lower_persons','exposed_population_upper_persons','susceptibility_class']:
                status='susceptibility_status' if field=='susceptibility_class' else field+'_status'
                if r[field] is not None:require(r[status]=='estimated','scenario-derived indoor measures must be estimated')
        if r['attenuation_lower_db'] is not None:
            require(d['model_kind'] in ['stipulated_entry_loss','itu_p2109_entry_loss'] and r['attenuation_statistic'] is not None,'ordinal evidence does not authorize dB attenuation')
        if r['exposed_population_lower_persons'] is not None:require(d['exposure_definition'] is not None,'exposure bounds lack definition')
        if r['score_lower'] is not None or r['uncertainty_type']=='statistical_interval':require(False,'empirical interval producer is not qualified')
        if r['assessment_status']=='calibrated':
            require(all(s['access_status']=='synthetic' for s in sources.values() if s['receipt_status']=='verified_asset' and s['analysis_eligibility']=='eligible'),'real calibration producer is not qualified')
            require(all(sources.get(i['source_release_id'],{}).get('access_status')=='synthetic' for i in run['inputs']),'real calibration producer is not qualified')
            require(d['model_kind']=='synthetic_calibrated_reference','calibrated result lacks synthetic model')
            require(bool(scopes.get(r['network_scope_id'],{}).get('definition',{}).get('members')),'unassessed scope cannot certify calibration')
            item=receipts.get((r['validation_receipt_uri'],r['validation_receipt_sha256']))
            require(item is not None,'synthetic reference receipt absent')
            if item is not None:
                rd=item['definition']
                for f in ['scenario_manifest_sha256','network_scope_id','model_version','metric_definition_version','area_type','area_code','geography_version','period_start','period_end','weight_method','population_concept','reference_period','population_basis']:
                    require(rd[f]==r[f],'synthetic reference does not match result support')
                total,evaluated,unevaluated,score=reference_score(rd['samples'])
                for n,v in zip(names,[total,evaluated,unevaluated]):require(r[n] is not None and close(r[n],float(v)),'synthetic reference denominator mismatch')
                require(score is not None and close(r['calibrated_score'],float(score)),'synthetic score differs from exact weighted reference')
    return errors

class IndoorContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = read(ROOT / 'fixtures/indoor/minimal.json')
        cls.expected = read(ROOT / 'fixtures/indoor/expectations.json')
        shared = read(ROOT / 'contracts/0.1.0/schema.json')
        extension = read(ROOT / 'contracts/track-05/0.1.0/schema.json')
        cls.defs = {**deepcopy(shared['$defs']), **extension['$defs']}
        cls.defs['run_manifest']['properties']['contract_versions']['propertyNames']['enum'] += list(OWNED)
        cls.validators = {}
        for name in [*cls.fixture['tables'], 'indoor_contract_manifest']:
            schema = {'$schema': 'https://json-schema.org/draft/2020-12/schema', '$defs': cls.defs, '$ref': '#/$defs/' + name}
            Draft202012Validator.check_schema(schema)
            cls.validators[name] = Draft202012Validator(schema, format_checker=FormatChecker(), registry=Registry())

    def changed(self, table, index=0, **fields):
        bundle = deepcopy(self.fixture)
        bundle['tables'][table]['rows'][index].update(fields)
        return bundle

    def errors(self, bundle):
        messages = []
        for table, content in bundle['tables'].items():
            for row in content['rows']:
                messages += [e.message for e in self.validators[table].iter_errors(row)]
        for run in bundle['tables'].get('run_manifest', {}).get('rows', []):
            if 'indoor_contracts' in run['parameters']:
                messages += [e.message for e in self.validators['indoor_contract_manifest'].iter_errors(run['parameters']['indoor_contracts'])]
        return messages or semantic_errors(bundle)

    def rejected(self, bundle):
        self.assertTrue(self.errors(bundle))

    def test_fixture_and_native_grain_are_valid(self):
        self.assertEqual(self.errors(self.fixture), [])
        rows = self.fixture['tables']['indoor_viability']['rows']
        self.assertTrue(all(r['area_code'] == '00123' for r in rows))
        self.assertEqual({r['geography_version'] for r in rows}, {'ASGS2021', 'ASGS2026'})
        self.assertNotIn('geo', self.fixture['tables']['indoor_viability'])

    def test_independent_56_and_80_among_60_oracles(self):
        receipts = self.fixture['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['validation_receipts']
        self.assertEqual(reference_score(receipts[0]['definition']['samples']), (100, 100, 0, 56))
        self.assertEqual(reference_score(receipts[1]['definition']['samples']), (100, 60, 40, 80))
        self.assertIsNone(reference_score([{'weight_persons': 100, 'adequacy_probability': None}])[-1])

    def test_reference_equation_does_not_validate_service(self):
        rf = self.expected['rf_arithmetic']
        self.assertEqual([rf['outdoor_dbm'] - loss for loss in rf['entry_loss_db']], [-110, -120])
        self.assertGreaterEqual(rf['entry_loss_db'][1], rf['entry_loss_db'][0])
        self.assertLessEqual(rf['indoor_dbm'][1], rf['indoor_dbm'][0])

    def test_negative_height_is_raw_provenance_only(self):
        rows = self.fixture['tables']['building']['rows']
        self.assertEqual([r['height_m'] for r in rows], [12, None, None])
        self.assertEqual(rows[1]['raw_id_mapping']['raw_properties']['height'], -1)
        self.rejected(self.changed('building', 1, height_m=-1, height_m_status='observed', height_reference='above_ground'))
        for index in [1,2]:
            self.rejected(self.changed('building', index, height_m=0, height_m_status='estimated', height_reference='above_ground'))

    def test_measure_status_null_and_zero_are_distinct(self):
        self.rejected(self.changed('building', height_m=None, height_m_status='observed'))
        self.assertEqual(self.fixture['tables']['building']['rows'][2]['source_confidence'], 0)
        self.rejected(self.changed('building', 2, confidence_scale=None))
        self.rejected(self.changed('building', residential_probability=1.1, residential_probability_status='estimated'))

    def test_material_and_capture_unknown_are_preserved(self):
        row = self.fixture['tables']['building']['rows'][0]
        self.assertIsNone(row['material_class']); self.assertIsNone(row['acquired_from'])
        self.rejected(self.changed('building', material_class='thermally_efficient', material_status='estimated'))
        self.rejected(self.changed('building', material_class='traditional', material_status='observed', material_evidence='observed', material_evidence_uri=None))
        self.rejected(self.changed('building', material_class='traditional', material_status='observed', material_evidence='scenario', material_evidence_uri='urn:dhe:synthetic:assumption'))

    def test_capture_intervals_are_nonempty_and_paired(self):
        self.rejected(self.changed('building', acquired_from='2026-01-01T00:00:00Z', acquired_to=None, date_precision='day'))
        self.rejected(self.changed('building', acquired_from='2026-01-02T00:00:00Z', acquired_to='2026-01-01T00:00:00Z', date_precision='day'))
        self.rejected(self.changed('terrain_tile', acquired_from='2026-01-01T00:00:00Z', acquired_to='2026-01-01T00:00:00Z', date_precision='day'))

    def test_source_raw_record_hash_and_asset_are_immutable(self):
        rows = self.fixture['tables']['building']['rows']
        lines = (ROOT/'fixtures/indoor/buildings.jsonl').read_bytes().splitlines(keepends=True)
        for index, row in enumerate(rows):
            self.assertEqual(hashlib.sha256(lines[index]).hexdigest(), row['raw_id_mapping']['source_record_sha256'])
        wrong = self.changed('building');wrong['tables']['building']['rows'][0]['raw_id_mapping']['source_asset_sha256'] = '0'*64
        self.rejected(wrong)

    def test_duplicate_keys_and_unmarked_exact_duplicate_footprints_rejected(self):
        wrong = deepcopy(self.fixture);wrong['tables']['building']['rows'].append(deepcopy(wrong['tables']['building']['rows'][0]));self.rejected(wrong)
        self.rejected(self.changed('building', 1, duplicate_group_id=None))

    def test_terrain_unknown_metadata_is_not_flat_or_ahd(self):
        row = self.fixture['tables']['terrain_tile']['rows'][1]
        self.assertIsNone(row['nodata_encoding']);self.assertEqual(row['nodata_status'], 'unknown')
        self.assertIsNone(row['vertical_crs']);self.assertIsNone(row['height_unit'])
        self.assertIn('0 -3', (ROOT / row['asset_uri']).read_text())
        self.rejected(self.changed('terrain_tile', pixel_size_x=0))
        self.rejected(self.changed('terrain_tile', 1, nodata_encoding='0'))
        self.rejected(self.changed('terrain_tile', 1, vertical_crs='AHD'))

    def test_terrain_asset_and_crs_match_source_receipt(self):
        self.rejected(self.changed('terrain_tile', asset_sha256='f'*64))
        self.rejected(self.changed('terrain_tile', horizontal_crs='EPSG:7844'))

    def test_population_conservation_and_source_support(self):
        self.rejected(self.changed('indoor_viability', 1, unevaluated_population_persons=0))
        self.rejected(self.changed('indoor_viability', eligible_population_persons=101, evaluated_population_persons=101))
        self.rejected(self.changed('indoor_viability', 5, eligible_population_persons=0, eligible_population_persons_status='observed'))

    def test_unknown_or_suppressed_population_is_not_zero(self):
        row = self.fixture['tables']['indoor_viability']['rows'][5]
        self.assertIsNone(row['eligible_population_persons']);self.assertEqual(row['eligible_population_persons_status'], 'unknown')
        wrong = deepcopy(self.fixture)
        wrong['tables']['population']['rows'][1]['source_count_status'] = 'suppressed'
        wrong['tables']['population']['rows'][1]['value_status'] = 'suppressed'
        self.rejected(wrong)
        for field in ['eligible_population_persons','evaluated_population_persons','unevaluated_population_persons']:
            wrong['tables']['indoor_viability']['rows'][5][field+'_status'] = 'suppressed'
        self.assertEqual(self.errors(wrong), [])

    def test_observed_zero_population_is_valid_without_a_score(self):
        bundle=deepcopy(self.fixture)
        bundle['tables']['population']['rows'][0].update(source_count=0, source_count_status='observed', value_status='observed')
        row=bundle['tables']['indoor_viability']['rows'][4]
        for field in ['eligible_population_persons','evaluated_population_persons','unevaluated_population_persons']:
            row[field]=0;row[field+'_status']='observed'
        bundle['tables']['indoor_viability']['rows']=[row]
        self.assertEqual(self.errors(bundle), [])
        self.assertIsNone(row['calibrated_score'])

    def test_zero_evaluated_cannot_have_score(self):
        self.rejected(self.changed('indoor_viability', evaluated_population_persons=0, unevaluated_population_persons=100))
        self.rejected(self.changed('indoor_viability', calibrated_score=101))

    def test_uncalibrated_never_acquires_score_or_interval(self):
        self.rejected(self.changed('indoor_viability', 2, calibrated_score=56, calibrated_score_status='estimated'))
        self.rejected(self.changed('indoor_viability', 2, score_lower=50, score_lower_status='estimated'))
        self.rejected(self.changed('indoor_viability', 2, interval_level=0.95, interval_level_status='estimated'))

    def test_calibration_requires_synthetic_reference_and_exact_equation(self):
        self.rejected(self.changed('indoor_viability', validation_receipt_uri=None))
        self.rejected(self.changed('indoor_viability', calibrated_score=80))
        wrong = deepcopy(self.fixture);wrong['tables']['source_release']['rows'][0]['access_status'] = 'public_download';self.rejected(wrong)

    def test_ordered_bounds_and_support(self):
        self.rejected(self.changed('indoor_viability', 2, attenuation_lower_db=40))
        self.rejected(self.changed('indoor_viability', 2, exposed_population_upper_persons=101))
        self.rejected(self.changed('indoor_viability', 2, exposed_population_upper_persons=None, exposed_population_upper_persons_status='unknown'))
        self.rejected(self.changed('indoor_viability', score_lower=60, score_upper=70, score_lower_status='estimated', score_upper_status='estimated'))

    def test_ordinal_tier_does_not_create_numeric_attenuation(self):
        self.rejected(self.changed('indoor_viability', 3, attenuation_lower_db=20, attenuation_upper_db=30, attenuation_lower_db_status='estimated', attenuation_upper_db_status='estimated', attenuation_statistic='invented_from_tier'))

    def test_not_estimable_is_successful_explicit_missingness(self):
        rows = self.fixture['tables']['indoor_viability']['rows']
        self.assertEqual(rows[4]['assessment_status'], 'not_estimable')
        self.assertEqual(rows[4]['unevaluated_population_persons'],100)
        self.assertIsNone(rows[4]['calibrated_score'])
        self.rejected(self.changed('indoor_viability', 4, attenuation_lower_db=0, attenuation_upper_db=0, attenuation_lower_db_status='estimated', attenuation_upper_db_status='estimated'))

    def test_network_footprints_are_identity_not_physical_independence(self):
        scopes = self.fixture['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes']
        self.assertNotEqual(scopes[0]['network_scope_id'],scopes[1]['network_scope_id'])
        self.assertEqual(scopes[0]['definition']['members'][0]['host_network_id'],scopes[1]['definition']['members'][0]['host_network_id'])
        wrong=deepcopy(self.fixture);wrong['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes'][0]['definition']['members'][0]['footprint_id']='changed';self.rejected(wrong)

    def test_empty_network_scope_does_not_invent_carrier(self):
        scope = self.fixture['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes'][2]
        self.assertEqual(scope['definition']['members'],[])
        self.assertEqual(scope['definition']['aggregation_rule'],'not_assessed')
        self.assertEqual(self.fixture['tables']['indoor_viability']['rows'][2]['network_scope_id'],scope['network_scope_id'])
        wrong=deepcopy(self.fixture)
        item=wrong['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes'][2]
        item['definition']['aggregation_rule']='any_eligible_member';item['network_scope_id']=scope_id(item['definition']);self.rejected(wrong)

    def test_scope_order_is_normalized_but_duplicates_are_not(self):
        scope=deepcopy(self.fixture['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes'][0]['definition'])
        other=deepcopy(scope['members'][0]);other['footprint_id']='OTHER';scope['members'].append(other);scope['aggregation_rule']='any_eligible_member'
        first=scope_id(scope);scope['members'].reverse();self.assertEqual(scope_id(scope),first)
        wrong=deepcopy(self.fixture);item=wrong['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['network_scopes'][0];item['definition']['members']*=2;item['network_scope_id']=scope_id(item['definition']);self.rejected(wrong)

    def test_manifest_hashes_period_and_scope_bind_rows(self):
        self.rejected(self.changed('indoor_viability', scenario_manifest_sha256='f'*64))
        self.rejected(self.changed('indoor_viability', network_scope_id='invented'))
        self.rejected(self.changed('indoor_viability', period_end='2026-07-01T00:00:00Z'))
        self.rejected(self.changed('indoor_viability', period_start='2026-07-02T00:00:00Z'))
        wrong=deepcopy(self.fixture);wrong['tables']['run_manifest']['rows'][0]['parameters']['indoor_contracts']['scenarios'][2]['definition']['model_parameters']['entry_loss_lower_db']=21;self.rejected(wrong)

    def test_source_hashes_and_licence_receipts_are_not_metadata_only(self):
        wrong=deepcopy(self.fixture);wrong['tables']['indoor_viability']['rows'][0]['feature_source_hashes'][0]['sha256']='0'*64;self.rejected(wrong)
        self.rejected(self.changed('building', source_release_id='fixture_metadata_only'))

    def test_duplicate_result_key_and_wrong_area_vintage_rejected(self):
        wrong=deepcopy(self.fixture);wrong['tables']['indoor_viability']['rows'].append(deepcopy(wrong['tables']['indoor_viability']['rows'][0]));self.rejected(wrong)
        self.rejected(self.changed('indoor_viability', geography_version='ASGS2099'))

    def test_raw_record_and_asset_aliases_are_rejected(self):
        for table,field,identity,error in [('building','source_building_id','alias','duplicate original building record identity'),('terrain_tile','asset_id','alias','duplicate immutable terrain asset')]:
            value=deepcopy(self.fixture);row=deepcopy(value['tables'][table]['rows'][0]);row[field]=identity;value['tables'][table]['rows'].append(row)
            self.assertIn(error,self.errors(value))

    def test_raw_null_confidence_cannot_be_invented(self):
        value=self.changed('building',source_confidence=.75,source_confidence_status='observed',confidence_scale='invented probability')
        self.assertIn('source missing confidence cannot become observed',self.errors(value))

    def test_scenario_measures_are_estimates(self):
        value=self.changed('indoor_viability',2,attenuation_lower_db_status='observed')
        self.assertIn('scenario-derived indoor measures must be estimated',self.errors(value))

    def test_reference_receipt_binds_population_concept_and_period(self):
        value=deepcopy(self.fixture);pop=deepcopy(value['tables']['population']['rows'][0]);pop.update(population_concept='different_cohort',reference_period='2020-Q1');value['tables']['population']['rows'].append(pop)
        value['tables']['indoor_viability']['rows'][0].update(population_concept='different_cohort',reference_period='2020-Q1')
        self.assertIn('synthetic reference does not match result support',self.errors(value))

    def test_consumed_population_lineage_cannot_be_omitted(self):
        value=deepcopy(self.fixture);source=deepcopy(value['tables']['source_release']['rows'][0]);source['source_release_id']='unrecorded-population';value['tables']['source_release']['rows'].append(source)
        value['tables']['population']['rows'][0]['source_release_id']='unrecorded-population'
        self.assertIn('population lineage is absent from indoor source support',self.errors(value))

    def test_versioned_hash_vectors_cover_numeric_types_and_unicode(self):
        vectors=read(ROOT/'fixtures/indoor/hash-vectors.json')
        self.assertEqual(vectors['algorithm'],HASH_ALGORITHM)
        for vector in vectors['vectors']:
            self.assertEqual(typed_bytes(vector['value']).hex(),vector['canonical_hex'],vector['name'])
            self.assertEqual(fingerprint(vector['value']),vector['sha256'],vector['name'])
        self.assertNotEqual(fingerprint(1),fingerprint(1.0))
        self.assertNotEqual(fingerprint(True),fingerprint(1))
        self.assertNotEqual(fingerprint(0.0),fingerprint(-0.0))
        self.assertEqual(fingerprint({'z':1,'a':'雪'}),fingerprint({'a':'雪','z':1}))

    def test_oversized_authored_integers_fail_without_rounding(self):
        with self.assertRaises(ValueError):json.loads('-0',parse_int=checked_integer)
        self.assertEqual(json.loads('0',parse_int=checked_integer),0)
        self.assertEqual(typed_bytes(json.loads('-0.0',parse_int=checked_integer)),typed_bytes(-0.0))
        for value in [1<<64, -(1<<63)-1]:
            with self.assertRaises(ValueError):typed_bytes(value)
            with self.assertRaises(ValueError):json.loads(str(value),parse_int=checked_integer)
        self.assertEqual(json.loads('"18446744073709551616"',parse_int=checked_integer),'18446744073709551616')
        self.assertEqual(json.loads('1e20',parse_int=checked_integer),1e20)

    def test_permutation_changes_no_semantic_contract(self):
        wrong=deepcopy(self.fixture)
        for table in wrong['tables'].values():table['rows'].reverse()
        self.assertEqual(self.errors(wrong),[])


if __name__ == '__main__':
    unittest.main()

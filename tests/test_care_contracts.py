"""Track 02 contract checks; synthetic boundaries, not empirical validation."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from jsonschema import Draft202012Validator
from referencing import Registry
from tools.check_contracts import FORMATS

ROOT = Path(__file__).resolve().parents[1]

class CareContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = json.loads((ROOT / 'contracts/0.1.0/schema.json').read_text())
        cls.extension = json.loads((ROOT / 'contracts/track-02/0.1.0/schema.json').read_text())
        cls.catalogue = json.loads((ROOT / 'contracts/track-02/0.1.0/catalogue.json').read_text())
        cls.fixture = json.loads((ROOT / 'fixtures/care/minimal.json').read_text())
        definitions = {**cls.shared['$defs'], **cls.extension['$defs']}
        cls.validators = {}
        for name in ['facility', 'workforce_area', 'service_use_area', *cls.catalogue['tables']]:
            schema = {'$schema':'https://json-schema.org/draft/2020-12/schema', '$defs':definitions, '$ref':f'#/$defs/{name}'}
            Draft202012Validator.check_schema(schema)
            cls.validators[name] = Draft202012Validator(schema, registry=Registry(), format_checker=FORMATS)

    def row(self, table):
        return deepcopy(self.fixture['tables'][table]['rows'][0])

    def accepted(self, table, row):
        self.assertEqual([e.message for e in self.validators[table].iter_errors(row)], [])

    def rejected(self, table, row):
        self.assertTrue(list(self.validators[table].iter_errors(row)))

    def test_adopts_shared_contracts_without_replacement(self):
        self.assertFalse(set(self.shared['$defs']) & set(self.extension['$defs']))
        self.assertEqual(set(self.catalogue['tables']), {'care_origin', 'care_access'})

    def test_all_rows_are_valid(self):
        for table, envelope in self.fixture['tables'].items():
            for row in envelope['rows']:
                with self.subTest(table=table): self.accepted(table, row)

    def test_colocated_services_have_distinct_identity(self):
        a,b = self.fixture['tables']['facility']['rows'][:2]
        self.assertEqual(a['source_location_id'], b['source_location_id'])
        self.assertNotEqual(a['source_service_id'], b['source_service_id'])
        self.assertNotEqual(a['facility_id'], b['facility_id'])

    def test_unknown_hours_are_not_24h(self):
        r=self.row('facility');r['opening_hours']='24/7'
        self.rejected('facility', r)

    def test_suppressed_fte_is_null(self):
        r=self.row('workforce_area');self.assertEqual(r['headcount'],8);self.assertIsNone(r['fte'])
        r['fte']=0;self.rejected('workforce_area',r)

    def test_phone_services_do_not_imply_patient_counts(self):
        r=self.row('service_use_area');self.assertEqual(r['modality'],'telephone');self.assertEqual(r['services'],100)
        self.assertIsNone(r['patients']);r['patients']=100;self.rejected('service_use_area',r)

    def test_origin_preserves_population_grain(self):
        fks=self.catalogue['tables']['care_origin']['foreign_keys']
        p=next(fk for fk in fks if fk['table']=='population')
        self.assertEqual(p['fields'],['area_type','area_code','geography_version','population_concept','reference_period'])

    def test_coverage_reference_targets_source_primary_key(self):
        fks=self.catalogue['tables']['care_access']['foreign_keys']
        ref=next(fk for fk in fks if fk['fields']==['coverage_source_release_id'])
        self.assertEqual(ref['table'],'source_release')
        self.assertEqual(ref['references'],['source_release_id'])

    def test_unknown_population_cannot_be_zero(self):
        r=self.row('care_origin');r['population_status']='unknown'
        self.rejected('care_origin',r);r['population']=None;self.accepted('care_origin',r)

    def test_origin_method_is_explicit(self):
        r=self.row('care_origin');del r['origin_method'];self.rejected('care_origin',r)

    def test_access_rejects_measured_performance_label(self):
        r=self.row('care_access');r['metric_id']='measured_telehealth_readiness';self.rejected('care_access',r)

    def test_missing_population_propagates_null_metrics(self):
        r=self.row('care_access');r['population_status']='unknown';self.rejected('care_access',r)

    def test_fraction_above_one_rejected(self):
        r=self.row('care_access');r['joint_fraction_total']=1.1;self.rejected('care_access',r)

    def test_unknown_fraction_cannot_be_zero(self):
        r=self.row('care_access');r['joint_fraction_evaluable_status']='unknown';self.rejected('care_access',r)

    def test_zero_denom_requires_null_fraction(self):
        r=self.row('care_access');r['joint_evaluable_population']=0;self.rejected('care_access',r)

    def test_profile_hash_and_facility_scope_required(self):
        for f in ['route_profile_hash','facility_scope']:
            r=self.row('care_access');del r[f];self.rejected('care_access',r)

    def test_known_answer_fixtures_document_exact_thresholds(self):
        e=self.fixture['expectations']
        self.assertEqual(e['thresholds_s'],[1800,1801,3600,3601])
        self.assertEqual(e['populations'],[40,30,20,30])
        self.assertEqual(e['drive30']['joint_flagged_population'],50)
        self.assertEqual(e['drive60']['joint_flagged_population'],20)
        self.assertEqual(e['drive30']['unknown_population'],30)
        self.assertEqual(e['unreachable']['unreachable_population'],10)
        self.assertIsNone(e['unreachable']['joint_fraction_evaluable'])

if __name__ == '__main__': unittest.main()

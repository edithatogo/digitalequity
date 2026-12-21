# SPDX-License-Identifier: Apache-2.0
"""Synthetic known answers; no real source admission, network or clinical data."""
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import outage_validation as ov


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def iso(hour):
    return f"2023-12-18T{hour:02}:00:00+00:00"


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sources = []
        self.asset('terms', b'synthetic permitted local terms')
        self.asset('identity', b'synthetic version and cohort link')
        self.asset('state', b'synthetic continuous direct observations')
        self.asset('match', b'synthetic reviewed exact event match')
        self.asset('population', b'synthetic time-specific population')
        self.asset('partition', b'synthetic complete disjoint membership')
        self.asset('review', b'synthetic independent admission review')
        self.asset('capture', b'synthetic provider export')
        self.asset('landing', b'synthetic landing page')
        self.asset('rights', b'synthetic resource permissions')
        self.asset('rules', b'synthetic reporting rules')
        cap = self.descriptor('capture')
        self.receipt = {
            'format': 'vodafone_outage_qualification_v1',
            'captures': [{**cap, 'path': 'first.csv', 'retrieved_at': iso(10)},
                         {**cap, 'path': 'second.csv', 'retrieved_at': iso(11)}],
            'landing_page': self.descriptor('landing'),
            'terms_asset': self.descriptor('rights'),
            'reporting_rules': self.descriptor('rules'),
            'rights': {'research_copy': 'permitted', 'analytical_use': 'permitted',
                       'redistribution': 'unreviewed'},
            'capture_bytes_stable': True, 'complete_http_responses_retained': True,
            'complete_register_acquired': None, 'analytical_admission': False,
            'parsed_events': 1, 'qualified_records': 1,
            'events': [self.event('2023-001', 1, 5)]}
        self.plan = {'format': 'outage_validation_v1',
                     'scope': {'provider': 'Vodafone', 'service': 'Mobile data',
                               'geography_version': 'synthetic-v1', 'population_concept': 'synthetic residents'},
                     'provider_receipt_id': 'receipt', 'record_review': self.ref('review'),
                     'windows': [{'id': 'primary', 'start': iso(0), 'end': iso(8)},
                                 {'id': 'narrow', 'start': iso(2), 'end': iso(6)}],
                     'units': [self.unit('A', 'asset-1', 10), self.unit('B', 'asset-2', 0)],
                     'partition': {'unit_ids': ['A', 'B'], 'total_population': 10, 'start': iso(0), 'end': iso(8),
                                   'evidence': self.ref('partition')},
                     'observations': [self.observation('out-1', 'asset-1', 'outage', 1, 4),
                                      self.observation('out-2', 'asset-1', 'outage', 3, 5),
                                      self.observation('up-1', 'asset-1', 'available', 5, 7)]}

    def asset(self, name, raw):
        path = self.root / (name + '.bin')
        path.write_bytes(raw)
        self.sources = [x for x in self.sources if x['id'] != name]
        self.sources.append({'id': name, 'path': path.name, 'sha256': sha(raw), 'bytes': len(raw),
                             'url': 'https://example.invalid/' + name, 'attribution': 'synthetic fixture',
                             'reference_period': 'fixture', 'native_support': 'synthetic only',
                             'rights': {'local_research_use': 'permitted', 'redistribution': 'not_assessed',
                                        'license': 'synthetic', 'terms_source_id': 'terms'}})

    def descriptor(self, name):
        s = next(x for x in self.sources if x['id'] == name)
        return {'path': s['path'], 'url': s['url'], 'byte_count': s['bytes'], 'sha256': s['sha256']}

    def ref(self, name):
        s = next(x for x in self.sources if x['id'] == name)
        return {'source_id': name, 'sha256': s['sha256'], 'locator': 'fixture row 1'}

    def event(self, reference, start, end):
        return {'provider': 'Vodafone', 'provider_reference': reference,
                'start_utc': iso(start), 'end_utc': iso(end), 'duration_seconds': (end-start)*3600,
                'reported_duration_seconds': (end-start)*3600, 'source_record_qualified': True, 'issues': [],
                'source_fields': {'Reference': reference, 'Types of services affected': 'Mobile data; Mobile voice',
                                  'Carrier or carriage service provider responsible for resolving outage': 'Vodafone'},
                'unique_people_affected': None, 'tower_assignment': None, 'household_footprint': None}

    def unit(self, name, asset, people):
        return {'id': name, 'asset': {'id': asset, 'version': 'v1', 'start': iso(0), 'end': iso(8)},
                'identity_evidence': self.ref('identity'),
                'population': {'status': 'observed', 'count': people, 'start': iso(0), 'end': iso(8),
                               'evidence': self.ref('population')}}

    def observation(self, name, asset, state, start, end):
        return {'id': name, 'provider': 'Vodafone', 'service': 'Mobile data',
                'asset_id': asset, 'asset_version': 'v1', 'state': state, 'basis': 'continuous_observation',
                'start': iso(start), 'end': iso(end), 'evidence': self.ref('state'),
                'event': {'receipt_id': 'receipt', 'reference': '2023-001', 'link_evidence': self.ref('match')}
                         if state == 'outage' else None}

    def prepare(self):
        self.asset('receipt', json.dumps(self.receipt).encode())
        self.plan['source_lock'] = {'schema_version': '1.0.0', 'sources': self.sources}
        raw = json.dumps(self.plan).encode()
        path = self.root / 'plan.json'
        path.write_bytes(raw)
        return path, sha(raw)

    def replay(self):
        path, digest = self.prepare()
        return ov.replay(path, digest, self.root)

    def primary(self):
        return self.replay()['windows']['primary']

    def test_overlap_counts_once_and_preserves_gaps(self):
        r = self.primary()
        self.assertEqual(r['units']['A']['seconds'], {'outage':14400, 'available':7200, 'unknown':7200, 'conflict':0})
        self.assertEqual(r['units']['B']['seconds']['unknown'], 28800)
        self.assertEqual(r['conditional_service_person_seconds'], [144000,216000])
        self.assertIsNone(self.replay()['empirical_person_hours_lost'])
        self.assertIsNone(self.replay()['regional_resilience'])

    def test_sensitivity_clips_half_open_window(self):
        r = self.replay()['windows']['narrow']
        self.assertEqual(r['units']['A']['seconds'], {'outage':10800, 'available':3600, 'unknown':0, 'conflict':0})
        self.assertEqual(r['conditional_service_person_seconds'], [108000,108000])

    def test_conflicting_observations_are_unknown_not_outage_or_available(self):
        self.plan['observations'].append(self.observation('up-overlap', 'asset-1', 'available', 3, 5))
        r = self.primary()
        self.assertEqual(r['units']['A']['seconds'], {'outage':7200, 'available':7200, 'unknown':7200, 'conflict':7200})
        self.assertEqual(r['conditional_service_person_seconds'], [72000,216000])

    def test_missing_population_is_not_zero(self):
        self.plan['units'][1]['population'] = {'status':'suppressed','count':None}
        r = self.primary()
        self.assertIsNone(r['conditional_service_person_seconds'])
        self.assertEqual(r['units']['B']['population_status'], 'suppressed')

    def test_population_vintage_must_cover_window(self):
        self.plan['units'][0]['population']['end'] = iso(7)
        r = self.primary()
        self.assertIsNone(r['conditional_service_person_seconds'])
        self.assertEqual(r['units']['A']['population_status'], 'outside_population_validity')
        self.assertEqual(self.replay()['windows']['narrow']['conditional_service_person_seconds'], [108000,108000])

    def test_no_partition_no_aggregate(self):
        self.plan['partition'] = None
        self.assertIsNone(self.primary()['conditional_service_person_seconds'])

    def test_incomplete_partition_refused(self):
        self.plan['partition']['unit_ids'] = ['A']
        with self.assertRaisesRegex(ValueError,'partition'):
            self.replay()

    def test_duplicate_unit_refused(self):
        self.plan['units'].append(copy.deepcopy(self.plan['units'][0]))
        with self.assertRaisesRegex(ValueError,'duplicate unit'):
            self.replay()

    def test_population_total_mismatch_refused(self):
        self.plan['partition']['total_population'] = 11
        with self.assertRaisesRegex(ValueError,'population total'):
            self.replay()

    def test_bool_population_refused(self):
        self.plan['units'][1]['population']['count'] = False
        with self.assertRaisesRegex(ValueError,'population count'):
            self.replay()

    def test_rights_unreviewed_no_event_promotion(self):
        self.receipt['rights']['analytical_use'] = 'unreviewed'
        r = self.replay()
        self.assertEqual(r['records']['source_qualified'], 0)
        self.assertEqual(r['windows']['primary']['units']['A']['seconds']['outage'], 0)
        self.assertEqual(r['observations']['held']['out-1'], 'provider_record_not_qualified')

    def test_unreviewed_record_no_event_promotion(self):
        self.plan['record_review'] = None
        self.assertEqual(self.replay()['records']['source_qualified'], 0)

    def test_preview_even_full_visible_count_not_admitted(self):
        cap = self.descriptor('capture')
        self.receipt = {'format': 'optus_outage_local_preview_v1', 'source_sha256':cap['sha256'],
                        'source_bytes':cap['byte_count'], 'source_url':cap['url'], 'parsed_events':1,
                        'register_total_displayed':1, 'complete_register_acquired':True,
                        'analytical_admission':False, 'events':[{'provider':'Optus','provider_reference':'IM123'}]}
        self.plan['scope']['provider'] = 'Optus'
        self.plan['observations'] = []
        r = self.replay()
        self.assertEqual(r['records']['source_qualified'],0)
        self.assertEqual(r['records']['held']['IM123'], 'preview_not_admitted')
        self.assertEqual(r['windows']['primary']['units']['A']['seconds']['unknown'],28800)

    def test_duplicate_provider_reference_refused(self):
        self.receipt['events'].append(copy.deepcopy(self.receipt['events'][0]))
        self.receipt.update(parsed_events=2, qualified_records=2)
        with self.assertRaisesRegex(ValueError,'duplicate provider reference'):
            self.replay()

    def test_duration_and_timezone_mismatch_quarantined(self):
        self.receipt['events'][0]['duration_seconds'] += 60
        self.assertEqual(self.replay()['records']['held']['2023-001'],'invalid_record_time_or_duration')
        self.receipt['events'][0]['start_utc'] = '2023-12-18T01:00:00'
        self.assertEqual(self.replay()['records']['held']['2023-001'],'invalid_record_time_or_duration')

    def test_source_issue_not_overridden_by_qualified_flag(self):
        self.receipt['events'][0]['issues'] = ['synthetic unresolved issue']
        self.assertEqual(self.replay()['records']['held']['2023-001'],'provider_record_not_qualified')

    def test_outage_clock_cannot_extend_provider_event(self):
        self.plan['observations'][0]['start'] = iso(0)
        self.assertEqual(self.replay()['observations']['held']['out-1'],'outside_provider_event')

    def test_mismatched_asset_version_scope_and_milestone_held(self):
        self.plan['observations'][0]['asset_version'] = 'v2'
        self.plan['observations'][1]['service'] = 'Mobile voice'
        self.plan['observations'][2]['basis'] = 'milestone'
        r = self.replay()
        self.assertEqual(r['observations']['held'], {'out-1':'unlinked_asset_version','out-2':'scope_mismatch',
                                                    'up-1':'not_continuous_observation'})
        self.assertEqual(r['windows']['primary']['units']['A']['seconds']['unknown'], 28800)

    def test_no_event_match_evidence_no_outage(self):
        self.plan['observations'][0]['event']['link_evidence'] = None
        self.assertEqual(self.replay()['observations']['held']['out-1'],'missing_event_link_evidence')

    def test_source_receipt_cannot_self_corroborate(self):
        path, _ = self.prepare()
        self.plan['observations'][0]['event']['link_evidence'] = self.ref('receipt')
        with self.assertRaisesRegex(ValueError,'separate evidence'):
            self.replay()

    def test_source_original_missing_or_changed_refused(self):
        path, digest = self.prepare()
        (self.root / 'capture.bin').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source bytes differ'):
            ov.replay(path,digest,self.root)

    def test_wrong_plan_hash_refused(self):
        path, _ = self.prepare()
        with self.assertRaises(ValueError):
            ov.replay(path,'0'*64,self.root)

    def test_wrong_captured_original_identity_refused(self):
        for capture in self.receipt['captures']:
            capture['sha256'] = '1'*64
        with self.assertRaisesRegex(ValueError,'provider original'):
            self.replay()

    def test_unknown_mapping_keeps_population(self):
        self.plan['units'][0]['asset'] = None
        self.plan['units'][0]['identity_evidence'] = None
        r = self.primary()
        self.assertEqual(r['units']['A']['seconds']['unknown'],28800)
        self.assertEqual(r['conditional_service_person_seconds'],[0,288000])

    def test_overlapping_asset_versions_refused(self):
        self.plan['units'][1]['asset'].update(id='asset-1',version='v2')
        with self.assertRaisesRegex(ValueError,'overlapping asset versions'):
            self.replay()

    def test_observation_within_wrong_asset_validity_held(self):
        self.plan['units'][0]['asset']['start'] = iso(2)
        self.assertEqual(self.replay()['observations']['held']['out-1'],'outside_asset_validity')

    def test_source_labels_not_inferred_from_resolving_carrier(self):
        self.receipt['events'][0]['source_fields']['Carrier or carriage service provider responsible for resolving outage'] = 'Other carrier'
        self.assertEqual(self.replay()['records']['held']['2023-001'],'native_scope_not_exact')

    def test_no_future_event_relative_to_source_capture(self):
        self.receipt['captures'][0]['retrieved_at'] = iso(4)
        self.assertEqual(self.replay()['records']['held']['2023-001'],'invalid_record_time_or_duration')

    def test_partition_without_independent_total_is_not_aggregate(self):
        self.plan['partition']['total_population'] = None
        r = self.primary()
        self.assertIsNone(r['conditional_service_person_seconds'])
        self.assertEqual(r['units']['A']['conditional_service_person_seconds'], [144000,216000])

    def test_observed_zero_population_is_valid_zero_not_missing(self):
        self.plan['units'][0]['population']['count'] = 0
        self.plan['partition']['total_population'] = 0
        r = self.primary()
        self.assertEqual(r['conditional_service_person_seconds'],[0,0])
        self.assertTrue(r['all_population_counts_available'])
        self.assertEqual(r['units']['A']['population_status'],'observed')

    def test_partition_temporal_scope_must_cover_window(self):
        self.plan['partition']['start'] = iso(2)
        r = self.replay()['windows']
        self.assertIsNone(r['primary']['conditional_service_person_seconds'])
        self.assertEqual(r['narrow']['conditional_service_person_seconds'], [108000,108000])

    def test_provider_capture_fractional_seconds_supported(self):
        # The actual retained Track 08 producer receipts include subsecond
        # retrieval times. Event/observation clocks still require whole seconds.
        self.receipt['captures'][0]['retrieved_at'] = '2023-12-18T10:00:00.493320+00:00'
        self.receipt['captures'][1]['retrieved_at'] = '2023-12-18T10:00:00.935955+00:00'
        self.assertEqual(self.primary()['conditional_service_person_seconds'],[144000,216000])
        with self.assertRaises(ValueError):
            ov.timestamp('2023-12-18T10:00:00.493320+00:00')

    def test_bad_iso_offset_minutes_refused(self):
        # Direct check as normalization can accidentally conceal malformed offsets.
        with self.assertRaises(ValueError):
            ov.timestamp('2023-12-18T00:00:00+00:60')

    def test_wrong_evidence_digest_refused(self):
        self.plan['observations'][0]['evidence']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'verified source'):
            self.replay()

    def test_no_source_rows_no_zero_outage(self):
        self.receipt.update(events=[], parsed_events=0, qualified_records=0)
        self.plan['observations'] = []
        r = self.primary()
        self.assertEqual(r['units']['A']['seconds']['unknown'],28800)
        self.assertEqual(r['conditional_service_person_seconds'],[0,288000])

    def test_double_counting_same_asset_disjoint_units_only(self):
        self.plan['units'][1] = self.unit('B', 'asset-1', 5)
        self.plan['partition']['total_population'] = 15
        r = self.primary()
        self.assertEqual(r['conditional_service_person_seconds'],[216000,324000])
        self.plan['partition'] = None
        self.assertIsNone(self.primary()['conditional_service_person_seconds'])

    def test_out_of_primary_sensitivity_refused(self):
        self.plan['windows'][1]['end'] = iso(9)
        with self.assertRaisesRegex(ValueError,'outside primary'):
            self.replay()

    def test_nbn_receipt_cannot_promote_outages_in_full_replay(self):
        source_assets = {}
        urls = {
            'csv': 'https://www.nbnco.com.au/content/dam/nbnco/acma-content/nbn_outage_register.csv',
            'landing_page': 'https://www.nbnco.com.au/utility/major-significant-local-outages-register',
            'terms_asset': 'https://www.nbnco.com.au/utility/terms-and-conditions-of-use',
            'reporting_rules': 'https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html',
        }
        for role,url in urls.items():
            self.asset(role, ('synthetic '+role).encode())
            entry = next(s for s in self.sources if s['id'] == role)
            entry['url'] = url
            source_assets[role] = self.descriptor(role)
        self.receipt = {'format':'nbn_outage_local_review_v1', 'source_assets':source_assets,
                        'parsed_events':1,'qualified_records':0,'analytical_admission':False,
                        'events':[{'provider':'NBN','provider_reference':'ACM000000000001',
                                   'source_record_qualified':False,'issues':[]}]}
        self.plan['scope'].update(provider='NBN', service='Fixed wireless')
        self.plan['observations'] = [self.observation('held','asset-1','outage',1,5)]
        self.plan['observations'][0].update(provider='NBN',service='Fixed wireless')
        self.plan['observations'][0]['event']['reference'] = 'ACM000000000001'
        result = self.replay()
        self.assertEqual(result['records']['source_qualified'],0)
        self.assertEqual(result['observations']['held'],{'held':'provider_record_not_qualified'})
        self.assertEqual(result['windows']['primary']['conditional_service_person_seconds'],[0,288000])
        self.assertIsNone(result['empirical_person_hours_lost'])
        self.receipt['events'][0]['source_record_qualified'] = True
        with self.assertRaisesRegex(ValueError,'unexpected NBN review qualification'):
            self.replay()

    def test_counting_oracle(self):
        # Separate brute-force per-second oracle, including duplicate reports,
        # adjacent endpoints, cross-state conflicts and window clipping.
        import itertools
        base = dt.datetime(2023,12,18,tzinfo=dt.timezone.utc)
        def point(n):
            return base + dt.timedelta(seconds=n)
        spans = [(a,b,s) for a in range(5) for b in range(a+1,6)
                 for s in ('outage','available')]
        window = (point(1),point(5))
        for first, second in itertools.product(spans, repeat=2):
            model = [first,second]
            expected = dict(outage=0,available=0,unknown=0,conflict=0)
            for i in range(1,5):
                flags = {s for a,b,s in model if a <= i < b}
                label = 'conflict' if len(flags)==2 else next(iter(flags)) if flags else 'unknown'
                expected[label] += 1
            got = ov.duration_partition(window,[(point(a),point(b),s) for a,b,s in model])
            self.assertEqual(got,expected)

    def test_cli_replay_is_deterministic_and_non_overwriting(self):
        path,digest = self.prepare()
        tool = Path(ov.__file__)
        command = [sys.executable,str(tool),'--offline','--plan',str(path),'--plan-sha256',digest,'--source-root',str(self.root)]
        a,b = self.root/'a.json',self.root/'b.json'
        for target in (a,b):
            p = subprocess.run(command+['--output',str(target)],capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr.decode())
            self.assertNotIn(b'asset-1',p.stdout)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertNotEqual(subprocess.run(command+['--output',str(a)],capture_output=True).returncode,0)
        self.assertEqual(a.read_bytes(),b.read_bytes())

class NbnReviewTests(unittest.TestCase):
    COLUMNS = (
        'Outage title', 'Reference', 'Outage type', 'Start date of outage', 'Start time of outage',
        'End date of outage', 'End time of outage', 'Duration of outage', 'Affected suburb(s)/towns',
        'Affected State(s)/Territories', 'Affected postcode(s)', 'Types of services affected',
        'Number of each type of service affected', 'Number of premises affected',
        'Carrier or carriage service provider responsible for resolving outage', 'Cause (high-level)',
        'Cause (related to a natural event or weather)', 'Additional information',
        'Date entry first published', 'Date entry last rectified (if relevant)',
    )
    URLS = {
        'csv': 'https://www.nbnco.com.au/content/dam/nbnco/acma-content/nbn_outage_register.csv',
        'landing_page': 'https://www.nbnco.com.au/utility/major-significant-local-outages-register',
        'terms_asset': 'https://www.nbnco.com.au/utility/terms-and-conditions-of-use',
        'reporting_rules': 'https://www.legislation.gov.au/F2024L01447/2026-03-31/2026-03-31/text/original/epub/OEBPS/document_1/document_1.html',
    }

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = {'format':'nbn_outage_capture_v1', 'rights': {
            'research_copy':'retained_for_source_review', 'analytical_use':'unreviewed',
            'redistribution':'unreviewed'}}
        self.values = ['Synthetic event', 'ACM000000000001', 'Significant local outage',
                       '18/12/2026', '23:00 AEST', '19/12/2026', '01:40 AEST', '2.40',
                       'Synthetic locality', 'QLD', '0000', 'Fixed wireless', 'Unknown', 'Unknown',
                       'NBN', 'Unknown', 'Unknown', '', '19/12/2026', '']
        self.set_capture('terms_asset', b'<html>synthetic terms</html>')
        self.set_capture('reporting_rules', b'<html>synthetic rules</html>')
        self.tables([self.values])

    def set_capture(self, role, raw):
        suffix = '.csv' if role == 'csv' else '.html'
        path = self.root/(role+suffix)
        path.write_bytes(raw)
        mime = 'text/csv; charset=ISO-8859-1' if role == 'csv' else 'text/html; charset=UTF-8'
        self.manifest[role] = {'path':path.name,'url':self.URLS[role], 'final_url':self.URLS[role],
                               'status':200,'bytes':len(raw),'sha256':sha(raw),
                               'retrieved_at_utc':'2026-12-20T11:34:19.324344+00:00',
                               'headers':{'content-type':mime,'content-length':str(len(raw))}}

    def tables(self, csv_rows, html_rows=None, columns=None):
        import csv
        import html
        import io
        columns = self.COLUMNS if columns is None else columns
        output = io.StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow(columns)
        writer.writerows(csv_rows)
        self.set_capture('csv', output.getvalue().encode('iso-8859-1'))
        hr = csv_rows if html_rows is None else html_rows
        header = '<tr>' + ''.join('<th>'+html.escape(c)+'</th>' for c in columns) + '</tr>'
        body = ''.join('<tr>'+''.join('<td>'+html.escape(c)+'</td>' for c in row)+'</tr>' for row in hr)
        table = ('<table class="new-acma-table__table"><thead>'+header+'</thead>'
                 '<tbody id="new-acma-table-body">'+body+'</tbody></table>')
        self.set_capture('landing_page', table.encode())

    def prepare(self):
        raw = json.dumps(self.manifest).encode()
        path = self.root/'manifest.json'
        path.write_bytes(raw)
        return path, sha(raw)

    def review(self):
        path, digest = self.prepare()
        return ov.review_nbn_capture(path, digest, self.root)

    def test_consistent_cross_midnight_record_still_held(self):
        result = self.review()
        self.assertEqual(result['format'], 'nbn_outage_local_review_v1')
        self.assertEqual(result['parsed_events'], 1)
        self.assertEqual(result['diagnostics']['rows_requiring_review'], 0)
        self.assertTrue(result['diagnostics']['membership_equal'])
        self.assertTrue(result['diagnostics']['normalized_rows_equal'])
        self.assertFalse(result['analytical_admission'])
        self.assertFalse(result['complete_register_established'])
        self.assertFalse(result['events'][0]['source_record_qualified'])
        self.assertIsNone(result['events'][0]['unique_people_affected'])
        self.assertNotIn('Synthetic locality', json.dumps(result))

    def test_ambiguous_duration_not_decimal_hours(self):
        self.values[7] = '2.4'
        self.tables([self.values])
        self.assertEqual(self.review()['diagnostics']['issue_counts'],
                         {'ambiguous_duration_representation':1})

    def test_duration_mismatch_and_invalid_publication_retained(self):
        self.values[7] = '2.39'
        self.values[18] = '19/12/20026'
        self.tables([self.values])
        r = self.review()['diagnostics']
        self.assertEqual(r['rows_requiring_review'],1)
        self.assertEqual(r['issue_counts'], {'duration_disagreement':1,'invalid_first_publication_date':1})

    def test_timezone_is_explicit_and_different_offsets_compared_in_utc(self):
        self.values[3:8] = ['03/10/2026','23:00 AEST','04/10/2026','03:00 AEDT','3.00']
        self.tables([self.values])
        self.assertEqual(self.review()['diagnostics']['rows_requiring_review'],0)
        self.values[4] = '23:00'
        self.tables([self.values])
        self.assertIn('invalid_or_unzoned_outage_timestamp', self.review()['diagnostics']['issue_counts'])

    def test_missing_membership_or_changed_row_refused(self):
        other = self.values.copy()
        other[1] = 'ACM000000000002'
        self.tables([self.values], [other])
        with self.assertRaisesRegex(ValueError,'membership'):
            self.review()
        other[1] = self.values[1]
        other[7] = '2.39'
        self.tables([self.values], [other])
        with self.assertRaisesRegex(ValueError,'row content'):
            self.review()

    def test_duplicate_and_empty_register_refused(self):
        for rows in ([self.values,self.values], []):
            with self.subTest(count=len(rows)):
                self.tables(rows)
                with self.assertRaises(ValueError):
                    self.review()

    def test_unknown_columns_or_width_refused(self):
        self.tables([self.values],columns=self.COLUMNS[:-1]+('Different label',))
        with self.assertRaisesRegex(ValueError,'columns'):
            self.review()
        self.tables([self.values[:-1]])
        with self.assertRaisesRegex(ValueError,'width'):
            self.review()

    def test_capture_identity_corruption_and_wrong_url_refused(self):
        p,digest = self.prepare()
        (self.root/self.manifest['csv']['path']).write_bytes(b'changed')
        with self.assertRaises(ValueError):
            ov.review_nbn_capture(p,digest,self.root)
        self.tables([self.values])
        self.manifest['csv']['url'] = 'https://example.invalid/not-nbn.csv'
        with self.assertRaisesRegex(ValueError,'source identity'):
            self.review()

    def test_all_rows_held_even_if_rights_claimed_permitted(self):
        self.manifest['rights'] = {'research_copy':'permitted','analytical_use':'permitted','redistribution':'permitted'}
        r = self.review()
        eligible, summary = ov.qualify_records(r, {'provider':'NBN','service':'Fixed wireless'}, True)
        self.assertEqual(eligible,{})
        self.assertEqual(summary['held'],{'ACM000000000001':'nbn_review_not_admitted'})
        self.assertFalse(summary['analytical_admission'])

    def test_no_review_if_copy_prohibited(self):
        self.manifest['rights']['research_copy'] = 'prohibited'
        with self.assertRaisesRegex(ValueError,'source review'):
            self.review()

    def test_end_after_capture_and_revision_chronology_flagged(self):
        self.values[3:8] = ['21/12/2026','01:00 AEST','21/12/2026','02:00 AEST','1.00']
        self.values[18:20] = ['20/12/2026','19/12/2026']
        self.tables([self.values])
        flags = self.review()['diagnostics']['issue_counts']
        self.assertEqual(flags, {'event_after_capture':1,'publication_precedes_outage':1,
                                 'rectification_precedes_publication':1})

    def test_missing_native_context_and_counts_remain_distinct(self):
        self.values[8] = ''
        self.values[12] = 'Suppressed'
        self.values[13] = '0'
        self.tables([self.values])
        r = self.review()['events'][0]
        self.assertIn('missing_native_context:Affected suburb(s)/towns', r['issues'])
        self.assertEqual(r['service_count_status'], 'suppressed')
        self.assertEqual(r['premises_count_status'], 'reported_zero')
        self.assertIsNone(r['unique_people_affected'])

    def test_cli_review_is_offline_and_non_overwriting(self):
        path,digest = self.prepare()
        command = [sys.executable,str(Path(ov.__file__)),'--offline','--nbn-manifest',str(path),
                   '--manifest-sha256',digest,'--source-root',str(self.root)]
        a,b = self.root/'a.json',self.root/'b.json'
        for out in (a,b):
            p = subprocess.run(command+['--output',str(out)],capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr.decode())
            self.assertNotIn(b'ACM000000000001',p.stdout)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        self.assertNotEqual(subprocess.run(command+['--output',str(a)],capture_output=True).returncode,0)
        self.assertEqual(a.read_bytes(),b.read_bytes())


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Actual offline native Track04 analysis qualification; authored independent oracles.

Geometry, canonical Parquet, and the final static road-closure check use native
engines through dhe. Python authors small sources and checks known arithmetic;
it does not implement a production overlay, graph, routing or scenario model.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import shlex
import struct
import subprocess
import sys

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1] if (HERE.parents[1]/'contracts/0.1.0/schema.json').exists() else Path('/workspace/scratch/d26a21322449/digital-health-equity')
STAGED = Path('/workspace/scratch/d26a21322449/track04-staging')
sys.path.insert(0, str(ROOT/'tests'))
from qualify_care_access import Qualification as Base, read, save, sha, literal, close

GRAPH = 'SYN-DISASTER-G1'
PROFILE = 'c'*64
FACILITY = 'FAC-SYN-DISASTER'
VERSION = 'native-v1'
SERVICE_VERSION = 'synthetic-service-v1'
START, END = '2026-07-01T00:00:00Z', '2026-07-01T16:00:00Z'


def point(x,y):
    return struct.pack('<BIdd',1,1,x,y).hex()


def polygon(x0,y0,x1,y1):
    pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
    inner=struct.pack('<BIII',1,3,1,len(pts))+b''.join(struct.pack('<dd',*p) for p in pts)
    return (struct.pack('<BII',1,6,1)+inner).hex()


def ref(kind, identity, version=None):
    return {'asset_type':kind,'asset_id':identity,'asset_version':version}


def state(kind, identity, before=True, after=True, version=None):
    return {'asset':ref(kind,identity,version),'baseline_available':before,'disrupted_available':after,
            'evidence_state':'assumed','assumption_note':'Explicit synthetic availability assumption; not an observed source claim.'}


class Qualification(Base):
    def __init__(self,binary,runtime,work,existing=False):
        self.work=work.resolve();self.work.mkdir(parents=True,exist_ok=False)
        (self.work/'sources').mkdir();(self.work/'jobs').mkdir()
        self.binary=binary.resolve() if existing else self.work/'dhe-under-test'
        if not existing: shutil.copy2(binary.resolve(),self.binary)
        self.binary_sha=sha(self.binary);self.runtime=runtime.resolve();self.config=read(self.runtime)
        self.base=read(ROOT/'fixtures/contracts/minimal.json');self.care=read(ROOT/'fixtures/care/minimal.json')
        fixture=ROOT/'fixtures/disaster/minimal.json'
        self.fixture=read(fixture if fixture.exists() else STAGED/'fixtures/disaster/minimal.json')
        self.results=[];self.terms=self.work/'sources/terms.txt'
        self.terms.write_text('Project-authored synthetic disaster qualification, CC0-1.0. No people, outage observations, engineering topology or clinical capability are empirical.\n')
        self.region=polygon(144.99,-17.1,145.3,-16.8)
        self.burn=polygon(144.995,-17.025,145.05,-16.995)
        self.points=[point(145.0,-17.0),point(145.02,-17.01),point(145.2,-17.01)]
        self.facility_point=point(145.02,-17.0)

    def run(self,name,job,error=None):
        assert sha(self.binary)==self.binary_sha, 'Frozen binary changed'
        return super().run(name,job,error)

    def source_bundle(self,label,solo=False,missing=False,shuffle=False,site_outside=False):
        source_id='disaster-native-'+label
        tables={name:copy.deepcopy(self.fixture['tables'][name]) for name in ['area','population','facility','hazard_extent']}
        for t in tables.values():
            for r in t['rows']:r.update(source_release_id=source_id,run_id=None)
        tables['area']['rows']=tables['area']['rows'][:1]
        tables['area']['rows'][0].update(geometry=self.region)
        pop=tables['population']['rows'][0]
        pop.update(source_count=40 if solo else 100)
        if missing:
            pop.update(source_count=None,source_count_status='unknown',value_status='unknown')
        f=tables['facility']['rows'][0]
        f.update(facility_version=VERSION,geometry=self.facility_point,valid_to='2027-01-01',
                 capability_code='emergency_department',capability_status='observed',
                 opening_hours='24/7',hours_status='observed',verification_date='2026-06-01')
        hazard=tables['hazard_extent']['rows'][0]
        hazard.update(hazard_id='SYN-FIRE',feature_id='FIRE-1',geometry=self.burn,
                      observed_start=START,observed_end=END,time_status='estimated',
                      date_precision='second',time_basis='source_timestamp',temporal_status='valid_interval',
                      quality_status='source_reported',observation_state='positive_extent')
        tables['hazard_extent']['rows']=[hazard]
        site_template=copy.deepcopy(self.base['tables']['radio_site']['rows'][0])
        sites=[]
        for site_id,xy in [('SITE-SHARED',(145.2,-17.02) if site_outside else (145.015,-17.01)),('SITE-Z',(145.21,-17.01))]:
            site=copy.deepcopy(site_template);site.update(source_release_id=source_id,run_id=None,site_id=site_id,source_site_id=site_id,geometry=point(*xy),site_status='synthetic_authorised_only',valid_from='2026-01-01',valid_to=None)
            sites.append(site)
        tables['radio_site']={'rows':sites,'geo':copy.deepcopy(self.base['tables']['radio_site']['geo'])}
        if solo:
            covariates=[]
            for variable,n in [('older_alone',20),('chronic_condition',30)]:
                c=copy.deepcopy(self.base['tables']['covariate']['rows'][0]);c.update(source_release_id=source_id,run_id=None,area_type=pop['area_type'],area_code=pop['area_code'],geography_version=pop['geography_version'],variable_id=variable,reference_period=pop['reference_period'],period_type='quarter',date_precision='quarter',stratum_id='all',value=n,value_status='observed',numerator=n,numerator_status='observed',denominator=40,denominator_status='observed',unit='persons',native_support='Exact authored40-person native support',definition_version='synthetic-v1');covariates.append(c)
            tables['covariate']={'rows':covariates}
        if shuffle:
            for t in tables.values():t['rows'].reverse()
        payload=self.work/'sources'/f'{source_id}.source.json'
        save(payload,{'fixture_kind':'synthetic','terms':self.terms.read_text(),'tables':tables})
        receipt=copy.deepcopy(self.fixture['tables']['source_release']['rows'][0])
        receipt.update(source_release_id=source_id,source_id=source_id,asset_uri=str(payload),sha256=sha(payload),terms_sha256=sha(payload),redistribution_status='permitted')
        tables['source_release']={'rows':[receipt]}
        path=self.work/'sources'/f'{source_id}.bundle.json';save(path,{'schema_version':'0.1.0','bundle_kind':'canonical','tables':tables})
        return {'source_dep':{'path':str(path),'sha256':sha(path)},'source_id':source_id,'tables':tables,'solo':solo,'missing':missing,'shuffle':shuffle}

    def cohort(self,label,solo=False,missing=False,shuffle=False,site_outside=False):
        c=self.source_bundle(label,solo,missing,shuffle,site_outside)
        origins=copy.deepcopy(self.fixture['tables']['care_origin']['rows'][:1 if solo else 3])
        for i,o in enumerate(origins):
            o.update(geometry=self.points[i],population=40 if solo else [40,35,25][i],sampling_weight=1 if solo else [.4,.35,.25][i])
        if missing:
            # All origins allocate the same native population source. Missing
            # source mass cannot leave selected weighted origin counts known.
            for origin in origins:origin.update(population=None,population_status='unknown')
        if shuffle: origins.reverse()
        origin_dep=self.canonical(label+'-origins','care_origin',origins,[c['source_dep']])
        route_template=self.fixture['tables']['route_time']['rows'][0]
        route_rows=[]
        for scenario,ds in [('baseline',[1200,2400,900]),('bridge-closed',[1200,None,900]),('improving',[600,None,900]),('already-failed',[1200,None,900]),('unknown-baseline',[1200,'unknown',900]),('longer',[1500,2700,1200])]:
            for origin in origins:
                i=['ORIGIN-X','ORIGIN-Y','ORIGIN-Z'].index(origin['origin_id']);duration=ds[i]
                status='unknown' if duration=='unknown' else 'unreachable' if duration is None else 'reachable'
                actual=duration if isinstance(duration,int) else None
                row=copy.deepcopy(route_template);row.update(graph_version=GRAPH,profile_hash=PROFILE,scenario_id=scenario,facility_id=FACILITY,facility_version=VERSION,origin_id=origin['origin_id'],duration_s=actual,duration_s_status='estimated' if status=='reachable' else 'unknown' if status=='unknown' else 'not_applicable',distance_m=1000 if actual is not None else None,distance_m_status='estimated' if status=='reachable' else 'unknown' if status=='unknown' else 'not_applicable',route_status=status,origin_snap_distance_m=0,origin_snap_distance_m_status='estimated',destination_snap_distance_m=0,destination_snap_distance_m_status='estimated',closure_set_hash=None,geometry=None)
                route_rows.append(row)
        if shuffle:route_rows.reverse()
        route_dep=self.canonical(label+'-routes','route_time',route_rows,[origin_dep])
        base=[copy.deepcopy(r) for r in self.fixture['tables']['infrastructure_dependency']['rows'] if r['dependency_version']=='D-COMPLETE']
        edges=[]
        for kind in ['known','incomplete','power','backhaul']:
            version='NATIVE-'+kind.upper()
            current=[]
            for i,e in enumerate(base):
                if solo and e['downstream_asset_type']=='care_origin' and e['downstream_asset_id']!='ORIGIN-X':continue
                e=copy.deepcopy(e);e.update(dependency_version=version,dependency_edge_id=f'{version}-{i}',scenario_id=kind,assumption_set_id='ASSUMPTIONS-'+kind)
                if kind=='incomplete' and e['downstream_asset_id']=='ORIGIN-Y':e.update(upstream_asset_id=None,evidence_state='unknown',topology_complete=False)
                current.append(e)
            for i,(site,ran,group) in enumerate([('SITE-SHARED','RAN-SHARED','SHARED-RAN'),('SITE-Z','RAN-Z','INDEPENDENT-Z')]):
                e=copy.deepcopy(base[0]);e.update(dependency_version=version,dependency_edge_id=f'{version}-site-{i}',scenario_id=kind,assumption_set_id='ASSUMPTIONS-'+kind,upstream_asset_type='radio_site',upstream_asset_id=site,downstream_asset_type='ran',downstream_asset_id=ran,dependency_group_id=ran+':site',group_rule='all_of',common_failure_group=group);current.append(e)
            if kind=='power':
                for upstream,typ in [('GRID','grid_supply'),('BATTERY','backup_supply')]:
                    e=copy.deepcopy(current[0]);e.update(dependency_edge_id=f'{version}-{upstream}',upstream_asset_type=typ,upstream_asset_id=upstream,downstream_asset_type='ran',downstream_asset_id='RAN-SHARED',dependency_group_id='RAN-SHARED:power',group_rule='any_of',relation_type='backup' if typ=='backup_supply' else 'grid',common_failure_group=None);current.append(e)
            if kind=='backhaul':
                e=copy.deepcopy(current[0]);e.update(dependency_edge_id=f'{version}-backhaul',upstream_asset_type='backhaul',upstream_asset_id=None,downstream_asset_type='ran',downstream_asset_id='RAN-SHARED',dependency_group_id='RAN-SHARED:backhaul',group_rule='all_of',relation_type='backhaul',common_failure_group=None,evidence_state='unknown',topology_complete=False);current.append(e)
            for edge in current:
                for side in ['upstream','downstream']:
                    if edge[side+'_asset_type']=='service':
                        edge[side+'_asset_version']=SERVICE_VERSION
            edges.extend(current)
        if shuffle:edges.reverse()
        c['dependency']=self.canonical(label+'-dependencies','infrastructure_dependency',edges,[route_dep]);c['route_dep']=route_dep;c['origins']=origins;c['edges']=edges
        return c

    def parameters(self,c,scenario,kind='known',exposure=False):
        return {'scenario_id':scenario,'evidence_mode':'hazard_exposure_screening' if exposure else 'conditional_infrastructure_scenario','scenario_start':START,'scenario_end':END,'temporal_alignment':'synthetic_same_period',
                'hazard_refs':[{'source_release_id':c['source_id'],'hazard_id':'SYN-FIRE','feature_id':'FIRE-1'}],'hazard_time_rule':'selected_historical_footprints',
                'origin_ids':sorted(o['origin_id'] for o in c['origins']),'origin_run_id':None,'population_concept':'usual_residence','reference_period':'2026-Q1','population_basis':'source_count','origin_method':'qualified_population_point',
                'service_id':'ordinary_mobile_voice_or_data','access_threshold_s':3600,'required_host_ids':[] if exposure else ['HOST-A','HOST-B'] if c['solo'] else ['HOST-A','HOST-B','HOST-Z'],'coverage_release_set_id':'synthetic-mobile-context-v1','coverage_regime':'acma_2026',
                'dependency_version':'NATIVE-'+kind.upper(),'dependency_scenario_id':kind,'assumption_set_id':'ASSUMPTIONS-'+kind,'failure_model_id':None if exposure else 'declared-'+kind,
                'exposure_population_basis':'declared_serving_asset_context','exposure_assets':[ref('radio_site','SITE-SHARED'),ref('radio_site','SITE-Z'),ref('facility',FACILITY,VERSION)],
                'facility_receipt_id':c['dependency']['sha256'],'facility_versions':[{'facility_id':FACILITY,'facility_version':VERSION}],'facility_service_type':'hospital','required_capability_code':'emergency_department','capability_scenario_date':'2026-07-01','opening_hours_policy':'reported_status','freshness_max_days':None,
                'baseline_route':{'graph_version':GRAPH,'profile_hash':PROFILE,'scenario_id':'baseline'},'disrupted_route':{'graph_version':GRAPH,'profile_hash':PROFILE,'scenario_id':'bridge-closed'},
                'route_change_basis':'not_assessed' if exposure else 'closures_only_same_static_graph','max_snap_distance_m':100,'vulnerability_covariates':[]}

    def assumptions(self,p,failed=True,power_hours=None):
        states=[state('radio_site','SITE-SHARED'),state('radio_site','SITE-Z')]+[state('care_origin',o,True,None) for o in p['origin_ids']]
        exposure=p['evidence_mode']=='hazard_exposure_screening'
        if exposure:
            for s in states:s['disrupted_available']=None
        bindings=[]
        for host in p['required_host_ids']:
            service=None if p['dependency_version']=='no_admitted_topology' else ref('service',{'HOST-A':'SERVICE-A','HOST-B':'SERVICE-B','HOST-Z':'SERVICE-Z'}[host],SERVICE_VERSION)
            bindings.append({'host_network_id':host,'service_asset':service,
                             'evidence_state':'unknown' if service is None else 'assumed',
                             'assumption_note':'Explicit authored host/service identity, or explicit unavailable topology; not an inferred operator identity.'})
        a={'assumption_set_id':p['assumption_set_id'],'failure_model_id':p['failure_model_id'],'purpose':'Synthetic concurrent failure-phase qualification; no observed or real topology claim.','host_service_bindings':bindings,'asset_states':states,'failed_common_groups':['SHARED-RAN'] if failed and not exposure else [],'backup_model':None}
        if power_hours is not None:
            grid,backup=power_hours;a['failed_common_groups']=[];a['asset_states'] +=[state('grid_supply','GRID'),state('backup_supply','BATTERY')]
            a['backup_model']={'grid_asset':ref('grid_supply','GRID'),'backup_asset':ref('backup_supply','BATTERY'),'grid_outage_duration_s':grid*3600,'backup_duration_lower_s':backup*3600,'backup_duration_upper_s':backup*3600,'grid_duration_raw':f'{grid}hours','backup_duration_raw':f'{backup}hours','assumption_note':'Common outage start, fixed load, no recharge, grid restored at declared end; uniform power branch is the sole mobile-failure mechanism.'}
        return a

    def protocol(self,name,params):
        return self.source(name,{'protocol_id':name,'created_at':'2026-06-01T00:00:00Z','scope':'Authored software qualification, not prospective empirical preregistration.','scenarios':[{'scenario_id':p['scenario_id'],'settings':p} for p in params]},'protocol')

    def job(self,name,c,p,a,protocol=None):
        return {'operation':'disaster-analyse','parameters':p,'assets':[protocol or self.protocol(name+'-protocol',[p]),self.source(name+'-assumptions',a,'assumptions')],'dependencies':[c['dependency']]}

    def one(self,out):
        rows=read(out/'bundle.json')['tables']['isolation_scenario']['rows'];run=read(out/'manifest.json')['run_id'];rows=[r for r in rows if r['run_id']==run];assert len(rows)==1;return rows[0]

    def verify(self,out):
        proc=subprocess.run([str(self.binary),'--runtime',str(self.runtime),'--offline','manifest','verify','--input',str(out/'manifest.json')],cwd=ROOT,capture_output=True,text=True);assert proc.returncode==0,proc.stderr
        m=read(out/'manifest.json');i=next(r for r in m['outputs'] if r['table']=='isolation_scenario')
        assert sha(out/i['path'])==i['sha256'];assert m['parameters']['executable_sha256']==self.binary_sha
        assert self.native('SELECT type FROM parquet_schema('+literal(out/i['path'])+") WHERE name='geometry';")==[{'type':'BYTE_ARRAY'}]
        meta=self.native('SELECT decode(value) v FROM parquet_kv_metadata('+literal(out/i['path'])+") WHERE decode(key)='geo';")
        assert read_geo(meta)==7844
        assert sha(out/'disaster-scientific-projection.json')==m['parameters']['adapter_diagnostics']['scientific_projection_sha256']
        dependency=next(r for r in m['outputs'] if r['table']=='infrastructure_dependency')
        path=out/dependency['path'];assert path.exists() and sha(path)==dependency['sha256']
        assert self.native('SELECT type FROM parquet_schema('+literal(path)+") WHERE name='geometry';")==[{'type':'BYTE_ARRAY'}]
        dependency_meta=self.native('SELECT decode(value) v FROM parquet_kv_metadata('+literal(path)+") WHERE decode(key)='geo';")
        assert read_geo(dependency_meta)==7844
        canonical=read(out/'bundle.json')['tables']['infrastructure_dependency']['rows']
        projection=[{key:r[key] for key in ['dependency_version','dependency_edge_id','source_release_id','run_id']} for r in canonical]
        projection.sort(key=lambda r:(r['dependency_version'],r['dependency_edge_id']))
        actual=self.native('SELECT dependency_version,dependency_edge_id,source_release_id,run_id FROM read_parquet('+literal(path)+') ORDER BY dependency_version,dependency_edge_id;')
        assert actual==projection,'Physical dependency provenance differs from unchanged canonical rows'
        return i['content_sha256']

    def expected(self,out,values):
        row=self.one(out)
        for k,v in values.items():
            if v is None:assert row[k] is None,(k,row[k])
            else:close(row[k],v)
        return row


def read_geo(meta):
    return json.loads(meta[0]['v'])['columns']['geometry']['crs']['id']['code']


def synthetic(q):
    cohort=q.cohort('common')
    definitions=[('known','known',False),('incomplete','incomplete',False),('exposure','known',True),('power','power',False),('power-zero','power',False),('backhaul','backhaul',False),('already-failed','known',False),('unknown-baseline','known',False)]
    parameters={name:q.parameters(cohort,name,kind,exp) for name,kind,exp in definitions}
    parameters['already-failed']['baseline_route']['scenario_id']='already-failed'
    parameters['unknown-baseline']['baseline_route']['scenario_id']='unknown-baseline'
    protocol=q.protocol('disaster-core-frozen-protocol',list(parameters.values()))
    outputs={};jobs={}
    for name,kind,exp in definitions:
        p=parameters[name]
        a=q.assumptions(p,failed=name!='backhaul',power_hours=(16,12) if name=='power' else (8,12) if name=='power-zero' else None)
        jobs[name]=q.job(name,cohort,p,a,protocol)
    out,diagnostics=q.run('known',jobs['known']);outputs['known']=out
    q.expected(out,{'baseline_population':100,'scenario_population':100,'exposed_population_lower':75,'exposed_population_upper':75,'mobile_loss_lower':75,'mobile_loss_upper':75,'ground_route_loss_lower':35,'ground_route_loss_upper':35,'joint_isolation_lower':35,'joint_isolation_upper':35,'unknown_population':0,'comparable_route_population':65,'mean_route_change_s':0})
    assert diagnostics['engine']=='native_duckdb_spatial_with_shared_care'
    assert diagnostics['scientific_review_state']=='conditional_and_exposure_scenarios_not_empirically_validated'
    known_origins=read(out/'disaster-origin-evidence.json')['origins']
    assert [r['baseline_duration_s'] for r in known_origins]==[1200,2400,900]
    assert all(r['baseline_route_status']=='reachable' and r['baseline_ground_eligible'] is True for r in known_origins)
    q.record('known_100people_75mobile_35ground_35joint',{'mobile':75,'ground':35,'intersection':35,'not_sum':110,'selected_population':100,'shared_finite_helper_preserved':True})
    digest=q.verify(out);repeat,_=q.run('known-replay',jobs['known']);assert q.verify(repeat)==digest
    q.record('exact_replay_physical_GeoParquet_and_manifest',{'content_sha256':digest,'crs':7844})
    evidence=read(out/'disaster-exposure-evidence.json')
    assert any(x['asset']['asset_id']=='SITE-SHARED' and x['exposure_state'] is True for x in evidence['objects'])
    assert any(x['asset']['asset_id']=='SITE-Z' and x['exposure_state'] is False for x in evidence['objects'])
    assert evidence['hazard_failure_inferred'] is False
    q.record('native_site_intersection_and_shared_RAN_not_two_independent_failures',{'shared_site_exposed':True,'independent_Z_exposed':False,'independence_probabilities':False})
    out,_=q.run('incomplete',jobs['incomplete']);outputs['incomplete']=out
    q.expected(out,{'mobile_loss_lower':40,'mobile_loss_upper':75,'ground_route_loss_lower':35,'ground_route_loss_upper':35,'joint_isolation_lower':0,'joint_isolation_upper':35,'unknown_population':35})
    q.record('unknown_Y_serving_link_bounds40to75_joint0to35',{'unknown_people':35})
    out,_=q.run('exposure',jobs['exposure']);outputs['exposure']=out
    q.expected(out,{'exposed_population_lower':75,'exposed_population_upper':75,'mobile_loss_lower':None,'ground_route_loss_lower':None,'joint_isolation_lower':None,'unknown_population':100,'conditional_person_hours_lower':None})
    assert q.one(out)['required_host_ids']==[]
    q.record('exposure75_is_not_an_outage75',{'losses':None,'actual_outage_claim':False,'required_host_ids':[],'no_fictional_host':True})
    out,_=q.run('power',jobs['power']);outputs['power']=out
    q.expected(out,{'mobile_loss_lower':75,'mobile_loss_upper':75,'mobile_outage_duration_lower_s':14400,'mobile_outage_duration_upper_s':14400,'conditional_person_hours_lower':300,'conditional_person_hours_upper':300})
    q.record('sixteen_hours_grid_twelve_backup_gives300_person_hours',{'grid_seconds':57600,'backup_seconds':43200,'outage_seconds':14400,'people':75,'person_hours':300})
    out,_=q.run('power-zero',jobs['power-zero'])
    q.expected(out,{'mobile_loss_lower':0,'mobile_loss_upper':0,'mobile_outage_duration_lower_s':0,'mobile_outage_duration_upper_s':0,'conditional_person_hours_lower':0,'conditional_person_hours_upper':0})
    q.record('eight_hour_grid_twelve_hour_backup_preserves_mobile',{'outage_seconds':0,'person_hours':0})
    p=q.parameters(cohort,'power-unknown-baseline','power');a=q.assumptions(p,power_hours=(16,12))
    next(r for r in a['asset_states'] if r['asset']['asset_id']=='ORIGIN-Y')['baseline_available']=None
    out,_=q.run('power-unknown-baseline',q.job('power-unknown-baseline',cohort,p,a))
    q.expected(out,{'mobile_loss_lower':40,'mobile_loss_upper':75,'joint_isolation_lower':0,'joint_isolation_upper':35,'conditional_person_hours_lower':160,'conditional_person_hours_upper':300,'unknown_population':35})
    q.record('backup_duration_preserves_unknown_baseline_loss_bounds',{'mobile_bounds':[40,75],'person_hour_bounds':[160,300]})
    out,_=q.run('backhaul',jobs['backhaul'])
    q.expected(out,{'mobile_loss_lower':0,'mobile_loss_upper':75,'ground_route_loss_lower':35,'joint_isolation_lower':0,'joint_isolation_upper':35,'unknown_population':75})
    q.record('incomplete_backhaul_is_not_proven_failed',{'mobile_bounds':[0,75],'unknown':75})
    out,_=q.run('already-failed',jobs['already-failed'])
    q.expected(out,{'mobile_loss_lower':75,'ground_route_loss_lower':0,'ground_route_loss_upper':0,'joint_isolation_lower':0,'joint_isolation_upper':0})
    origins=read(out/'disaster-origin-evidence.json')['origins'];y=next(r for r in origins if r['origin_id']=='ORIGIN-Y')
    assert y['baseline_ground_deficit'] is True and y['disrupted_ground_deficit'] is True and y['ground_route_loss_state'] is False
    q.record('already_unreachable_baseline_is_not_new_ground_loss',{'new_ground_loss':0,'baseline_deficit_preserved':True})
    out,_=q.run('unknown-baseline',jobs['unknown-baseline'])
    q.expected(out,{'mobile_loss_lower':75,'ground_route_loss_lower':0,'ground_route_loss_upper':35,'joint_isolation_lower':0,'joint_isolation_upper':35,'unknown_population':35})
    q.record('unknown_baseline_plus_disrupted_failure_remains_bounded',{'ground_bounds':[0,35],'unknown':35})

    # A real no-topology input still emits a valid empty physical dependency table.
    no_links=copy.deepcopy(cohort);no_links['dependency']=cohort['route_dep']
    p=q.parameters(no_links,'no-links-exposure',exposure=True)
    p.update(dependency_version='no_admitted_topology',dependency_scenario_id=None,assumption_set_id=None,
             exposure_population_basis='origin_hazard_intersection')
    job={'operation':'disaster-analyse','parameters':p,'assets':[q.protocol('no-links-exposure-protocol',[p])],'dependencies':[no_links['dependency']]}
    out,_=q.run('no-links-exposure',job)
    q.expected(out,{'exposed_population_lower':75,'exposed_population_upper':75,'mobile_loss_lower':None,'unknown_population':100})
    assert read(out/'bundle.json')['tables']['infrastructure_dependency']['rows']==[]
    q.verify(out)
    q.record('no_topology_emits_empty_native_dependency_GeoParquet',{'rows':0,'geometry_physical_type':'BYTE_ARRAY','crs':7844,'no_invented_links':True})
    p=q.parameters(no_links,'no-links-conditional')
    p.update(dependency_version='no_admitted_topology',dependency_scenario_id=None,
             assumption_set_id='ASSUMPTIONS-no-links',exposure_population_basis='origin_hazard_intersection')
    a=q.assumptions(p,failed=False)
    out,_=q.run('no-links-conditional',q.job('no-links-conditional',no_links,p,a))
    q.expected(out,{'mobile_loss_lower':0,'mobile_loss_upper':100,'ground_route_loss_lower':35,
                    'joint_isolation_lower':0,'joint_isolation_upper':35,'unknown_population':100})
    unknown_origins=read(out/'disaster-origin-evidence.json')['origins']
    assert all(r['baseline_mobile_available'] is None and r['disrupted_mobile_available'] is None
               and r['mobile_unknown_reason']=='explicit_unknown_host_service_binding' for r in unknown_origins)
    q.verify(out)
    q.record('explicit_unknown_host_bindings_without_topology_remain_unknown',{'mobile_bounds':[0,100],'joint_bounds':[0,35],'unknown_population':100,'baseline_and_disrupted_mobile':'unknown'})
    bad=copy.deepcopy(a);next(r for r in bad['asset_states'] if r['asset']['asset_id']=='ORIGIN-X')['disrupted_available']=False
    q.run('direct-origin-failure-no-links',q.job('direct-origin-failure-no-links',no_links,p,bad),'direct disrupted origin')
    p=q.parameters(cohort,'direct-origin-failure-incomplete','incomplete');a=q.assumptions(p)
    next(r for r in a['asset_states'] if r['asset']['asset_id']=='ORIGIN-Y')['disrupted_available']=False
    q.run('direct-origin-failure-incomplete',q.job('direct-origin-failure-incomplete',cohort,p,a),'direct disrupted origin')

    # Protocol is frozen with each intentional perturbation. An unmatched edit is a rejection.
    bad=copy.deepcopy(jobs['known']);bad['parameters']['access_threshold_s']=3601
    q.run('protocol-mismatch',bad,'protocol')
    p=q.parameters(cohort,'conditional-empty-hosts');p['required_host_ids']=[]
    q.run('conditional-empty-hosts',q.job('conditional-empty-hosts',cohort,p,q.assumptions(p)),'conditional scenarios require at least one named host')
    p=q.parameters(cohort,'host-set-mismatch');a=q.assumptions(p)
    p['required_host_ids']=['HOST-NOT-IN-ADMITTED-TOPOLOGY']
    q.run('host-set-mismatch',q.job('host-set-mismatch',cohort,p,a),'required hosts differ from explicit host service bindings')
    p=q.parameters(cohort,'silent-missing-host-bindings');a=q.assumptions(p);a.pop('host_service_bindings')
    q.run('silent-missing-host-bindings',q.job('silent-missing-host-bindings',cohort,p,a),'required hosts differ from explicit host service bindings')
    p=q.parameters(cohort,'uncovered-service-node');a=q.assumptions(p)
    p['required_host_ids'].remove('HOST-B');a['host_service_bindings']=[b for b in a['host_service_bindings'] if b['host_network_id']!='HOST-B']
    q.run('uncovered-service-node',q.job('uncovered-service-node',cohort,p,a),'do not cover every reachable service node')
    p=q.parameters(cohort,'unversioned-service-binding');a=q.assumptions(p)
    a['host_service_bindings'][0]['service_asset']['asset_version']=None
    q.run('unversioned-service-binding',q.job('unversioned-service-binding',cohort,p,a),'explicitly assumed versioned service node')
    unknown_binding={'host_network_id':'HOST-EXPLICITLY-UNKNOWN','service_asset':None,'evidence_state':'unknown',
                     'assumption_note':'Selected host has no admitted serving-service identity; preserve uncertainty, not inferred failure.'}
    p=q.parameters(cohort,'mixed-known-unknown-host');a=q.assumptions(p)
    p['required_host_ids'].append(unknown_binding['host_network_id']);a['host_service_bindings'].append(copy.deepcopy(unknown_binding))
    out,_=q.run('mixed-known-unknown-host',q.job('mixed-known-unknown-host',cohort,p,a))
    q.expected(out,{'mobile_loss_lower':0,'mobile_loss_upper':100,'ground_route_loss_lower':35,
                    'ground_route_loss_upper':35,'joint_isolation_lower':0,'joint_isolation_upper':35,'unknown_population':100})
    assert all(r['baseline_mobile_available'] is None and r['disrupted_mobile_available'] is None
               for r in read(out/'disaster-origin-evidence.json')['origins'])
    q.record('unknown_host_binding_cannot_coexist_with_definite_mobile_loss',{'mobile_bounds':[0,100],'ground_loss':35,'joint_bounds':[0,35],'unknown_population':100})
    p=q.parameters(cohort,'unknown-host-with-backup','power');a=q.assumptions(p,power_hours=(16,12))
    p['required_host_ids'].append(unknown_binding['host_network_id']);a['host_service_bindings'].append(copy.deepcopy(unknown_binding))
    q.run('unknown-host-with-backup',q.job('unknown-host-with-backup',cohort,p,a),'uniform backup duration cannot cover an unknown host service binding')
    p=q.parameters(cohort,'static-route-improvement');p['disrupted_route']['scenario_id']='improving'
    q.run('static-route-improvement',q.job('static-route-improvement',cohort,p,q.assumptions(p)),'improved')
    p=q.parameters(cohort,'invalid-window');p['scenario_end']=p['scenario_start']
    q.run('invalid-window',q.job('invalid-window',cohort,p,q.assumptions(p)),'interval')
    p=q.parameters(cohort,'unknown-facility-version');p['facility_versions'][0]['facility_version']='absent'
    q.run('unknown-facility-version',q.job('unknown-facility-version',cohort,p,q.assumptions(p)),'facility')
    p=q.parameters(cohort,'mixed-backup-failures','power');a=q.assumptions(p,power_hours=(16,12));a['failed_common_groups']=['SHARED-RAN']
    q.run('mixed-backup-failures',q.job('mixed-backup-failures',cohort,p,a),'mixed failure')
    for variant in ['all-of','unbacked-branch','nonleaf-target']:
        edges=copy.deepcopy([r for r in cohort['edges'] if r['dependency_version']=='NATIVE-POWER'])
        version='NATIVE-POWER-'+variant.upper()
        for e in edges:e['dependency_version']=version;e['dependency_edge_id']=variant+'-'+e['dependency_edge_id']
        power=[e for e in edges if e['dependency_group_id']=='RAN-SHARED:power']
        if variant=='all-of':
            for e in power:e['group_rule']='all_of'
        else:
            extra=copy.deepcopy(next(e for e in power if e['upstream_asset_type']=='grid_supply'))
            extra.update(dependency_edge_id=variant+'-extra',group_rule='all_of')
            if variant=='unbacked-branch':
                extra.update(downstream_asset_type='ran',downstream_asset_id='RAN-Z',dependency_group_id='RAN-Z:unbacked-grid')
            else:
                extra.update(upstream_asset_type='radio_site',upstream_asset_id='SITE-SHARED',downstream_asset_type='grid_supply',downstream_asset_id='GRID',dependency_group_id='GRID:upstream-supply')
            edges.append(extra)
        c=copy.deepcopy(cohort);c['dependency']=q.canonical('backup-'+variant+'-edges','infrastructure_dependency',edges,[cohort['dependency']])
        p=q.parameters(c,'backup-'+variant,'power');p['dependency_version']=version
        q.run('backup-'+variant,q.job('backup-'+variant,c,p,q.assumptions(p,power_hours=(8,12))),'uniform backup topology')
    p=q.parameters(cohort,'exposure-with-failure',exposure=True);a=q.assumptions(p);a['failed_common_groups']=['SHARED-RAN']
    q.run('exposure-with-failure',q.job('exposure-with-failure',cohort,p,a),'exposure-only')

    # Required groups cannot act as alternatives to unrelated RAN groups.
    p=q.parameters(cohort,'working-power-but-failed-ran','power');a=q.assumptions(p)
    a['asset_states'] += [state('grid_supply','GRID',True,False),state('backup_supply','BATTERY',True,True)]
    out,_=q.run('working-power-but-failed-ran',q.job('working-power-but-failed-ran',cohort,p,a))
    q.expected(out,{'mobile_loss_lower':75,'mobile_loss_upper':75})
    q.record('backup_alternative_cannot_substitute_for_required_failed_RAN',{'loss':75})
    p=q.parameters(cohort,'working-backup','power');a=q.assumptions(p,failed=False)
    a['asset_states'] += [state('grid_supply','GRID',True,False),state('backup_supply','BATTERY',True,True)]
    out,_=q.run('working-backup',q.job('working-backup',cohort,p,a));q.expected(out,{'mobile_loss_lower':0,'mobile_loss_upper':0})
    q.record('within_group_backup_alternative_satisfies_power_requirement',{'loss':0})

    # Add a real cycle to otherwise canonical scenario edges; graph must fail closed.
    edges=copy.deepcopy([r for r in cohort['edges'] if r['dependency_version']=='NATIVE-KNOWN'])
    for e in edges:e['dependency_version']='NATIVE-CYCLE';e['dependency_edge_id']='cycle-'+e['dependency_edge_id']
    cycle=copy.deepcopy(edges[0]);cycle.update(dependency_edge_id='cycle-return',upstream_asset_type='ran',upstream_asset_id='RAN-SHARED',upstream_asset_version=None,downstream_asset_type='radio_site',downstream_asset_id='SITE-SHARED',downstream_asset_version=None,dependency_group_id='SITE-SHARED:return')
    edges.append(cycle)
    typed_edges={
        (tuple(e['upstream_asset_'+field] for field in ('type','id','version')),
         tuple(e['downstream_asset_'+field] for field in ('type','id','version'))) for e in edges}
    site=('radio_site','SITE-SHARED',None);ran=('ran','RAN-SHARED',None)
    assert (site,ran) in typed_edges and (ran,site) in typed_edges, 'Cyclic fixture must contain the two exact reversed type/id/version edges'
    c=copy.deepcopy(cohort);c['dependency']=q.canonical('cycle-edges','infrastructure_dependency',edges,[cohort['dependency']])
    p=q.parameters(c,'cyclic');p['dependency_version']='NATIVE-CYCLE'
    q.run('cyclic',q.job('cyclic',c,p,q.assumptions(p)),'cycle')

    outside=q.cohort('site-outside',site_outside=True)
    p=q.parameters(outside,'serving-site-context',exposure=True)
    out,_=q.run('serving-site-context',q.job('serving-site-context',outside,p,q.assumptions(p)))
    q.expected(out,{'exposed_population_lower':0,'exposed_population_upper':0})
    p=q.parameters(outside,'direct-origin-context',exposure=True);p['exposure_population_basis']='origin_hazard_intersection'
    out,_=q.run('direct-origin-context',q.job('direct-origin-context',outside,p,q.assumptions(p)))
    q.expected(out,{'exposed_population_lower':75,'exposed_population_upper':75})
    q.record('serving_asset_context_does_not_mix_origin_hazard_membership',{'site_context':0,'origin_context':75})

    solo=q.cohort('vulnerability',solo=True);p=q.parameters(solo,'vulnerability')
    p['vulnerability_covariates']=[{'variable_id':v,'reference_period':'2026-Q1','definition_version':'synthetic-v1','stratum_id':'all'} for v in ['older_alone','chronic_condition']]
    out,_=q.run('vulnerability',q.job('vulnerability',solo,p,q.assumptions(p)));outputs['vulnerability']=out
    q.expected(out,{'scenario_population':40,'vulnerability_union_lower':30,'vulnerability_union_upper':40})
    q.record('overlapping20_and30_of40_are_union30to40_not50',{'union':[30,40]})
    p=copy.deepcopy(p);p['scenario_id']='vulnerability-wrong-period';p['vulnerability_covariates'][0]['reference_period']='2025-Q1'
    out,_=q.run('vulnerability-wrong-period',q.job('vulnerability-wrong-period',solo,p,q.assumptions(p)))
    q.expected(out,{'vulnerability_union_lower':None,'vulnerability_union_upper':None})
    q.record('vulnerability_mismatched_period_is_unavailable',{'union':None})

    missing=q.cohort('missing-population',missing=True);p=q.parameters(missing,'missing-population')
    out,_=q.run('missing-population',q.job('missing-population',missing,p,q.assumptions(p)));outputs['missing_population']=out
    q.expected(out,{'scenario_population':None,'baseline_population':None,'partial_known_population':0,'mobile_loss_lower':None,'ground_route_loss_lower':None,'joint_isolation_lower':None,'exposed_population_lower':None,'unknown_population':None})
    assert q.one(out)['unknown_population_origins']==3
    q.record('missing_population_does_not_become_zero_or_known_total',{'partial_known':0,'missing_origins':3,'native_source_count':None,'full_population_is_not_zero':True})
    p=q.parameters(missing,'exposure-missing-population',exposure=True)
    out,_=q.run('exposure-missing-population',q.job('exposure-missing-population',missing,p,q.assumptions(p)))
    row=q.expected(out,{'scenario_population':None,'baseline_population':None,'partial_known_population':0,'exposed_population_lower':None,'exposed_population_upper':None,'unknown_population':None})
    assert row['unknown_population_origins']==3
    unassessed=['mobile_loss_lower','mobile_loss_upper','ground_route_loss_lower','ground_route_loss_upper','joint_isolation_lower','joint_isolation_upper','comparable_route_population','mean_route_change_s','mobile_outage_duration_lower_s','mobile_outage_duration_upper_s','conditional_person_hours_lower','conditional_person_hours_upper']
    assert all(row[k] is None and row[k+'_status']=='not_applicable' for k in unassessed)
    assert row['scenario_population_status']=='unknown' and row['exposed_population_lower_status']=='unknown'
    q.verify(out)
    q.record('missing_population_does_not_make_unassessed_methods_applicable',{'partial_known':0,'missing_origins':3,'native_source_count':None,'full_exposure_unknown':True,'all_unassessed_metrics':'null/not_applicable'})
    p=q.parameters(cohort,'conditional-route-change-unassessed');p['route_change_basis']='not_assessed'
    out,_=q.run('conditional-route-change-unassessed',q.job('conditional-route-change-unassessed',cohort,p,q.assumptions(p)))
    row=q.expected(out,{'mobile_loss_lower':75,'ground_route_loss_lower':35,'comparable_route_population':None,'mean_route_change_s':None})
    assert row['comparable_route_population_status']==row['mean_route_change_s_status']=='not_applicable'
    assert all(r['route_change_s'] is None for r in read(out/'disaster-origin-evidence.json')['origins'])
    q.record('conditional_loss_can_leave_route_change_method_unassessed',{'new_mobile_loss':75,'new_ground_loss':35,'route_change':'null/not_applicable'})

    shuffled=q.cohort('shuffled',shuffle=True);p=q.parameters(shuffled,'known')
    out,_=q.run('shuffled',q.job('shuffled',shuffled,p,q.assumptions(p)));outputs['shuffled']=out
    assert sha(out/'disaster-scientific-projection.json')==sha(outputs['known']/'disaster-scientific-projection.json')
    q.record('row_permutation_preserves_scientific_projection',{'sha256':sha(out/'disaster-scientific-projection.json'),'provenance_identity_changes_retained':True})
    for path in outputs.values():q.verify(path)
    save(q.work/'report-producer-handoff.json',{key:str(path/'bundle.json') for key,path in outputs.items()})
    native_closure(q)


def native_closure(q):
    c=q.cohort('native-closure',solo=True)
    fixtures=ROOT/'fixtures/foundation/routing';assets=copy.deepcopy(read(fixtures/'receipts.json')['assets'])
    assets=[a for a in assets if a['role'] in ['osm','profile']]
    for a in assets:a['path']=str(fixtures/a['path']);a['terms_path']=str(fixtures/a['terms_path'])
    profile=next(a for a in assets if a['role']=='profile')
    profile_dir=q.work/'sources/native-profile';profile_dir.mkdir()
    profile_path=profile_dir/Path(profile['path']).name
    shutil.copy2(profile['path'],profile_path);profile['path']=str(profile_path)
    points=q.source('native-closure-points',{'source_crs':'EPSG:4326','synthetic':True,'origins':[{'origin_id':'ORIGIN-X','coordinates':[145.0,-17.0]}],'facilities':[{'facility_id':FACILITY,'facility_version':VERSION}]},'points')
    points['receipt']['source_crs']='EPSG:4326';assets.append(points)
    ops=[{'source_crs':s,'target_crs':t,'operation_id':'Native PROJ CRS-to-CRS automatic selection; WGS84 ensemble and epoch unresolved','accuracy_m':None,'accuracy_m_status':'unknown','grid_files':[],'axis_order':'xy'} for s,t in [('EPSG:4326','EPSG:7844'),('EPSG:7844','EPSG:4326')]]
    paths=[];routes=[]
    for name,closures in [('native-baseline',[]),('native-closed',['102'])]:
        job={'operation':'route','assets':assets,'parameters':{'profile_model':'synthetic_duration_v1','scenario_id':name,'max_snap_distance_m':100,'closed_way_ids':closures,'crs_operations':ops},'dependencies':[c['dependency']]}
        out,d=q.run(name,job);paths.append(out)
        routes.append({'graph_version':d['graph_version'],'profile_hash':d['profile_hash'],'scenario_id':name})
    p=q.parameters(c,'native-static-closure');p['access_threshold_s']=1800;p['baseline_route'],p['disrupted_route']=routes
    a=q.assumptions(p,failed=False);job=q.job('native-static-closure',c,p,a)
    job['dependencies'] += [{'path':str(path/'bundle.json'),'sha256':sha(path/'bundle.json')} for path in paths]
    out,d=q.run('native-static-closure',job)
    q.expected(out,{'scenario_population':40,'mobile_loss_lower':0,'ground_route_loss_lower':40,'ground_route_loss_upper':40,'joint_isolation_lower':0,'mean_route_change_s':1200,'comparable_route_population':40})
    origins=read(out/'disaster-origin-evidence.json')['origins'];assert origins[0]['baseline_duration_s']==1200 and origins[0]['disrupted_duration_s']==2400
    q.verify(out)
    q.record('native_OSRM_closure_1200to2400_seconds_preserves_static_monotonicity',{'before_s':1200,'after_s':2400,'threshold_s':1800,'new_ground_loss':40,'same_source_profile_receipts_verified':True})

    # Preserve both valid native input modes and reject a reused label at a
    # different query point. Origin population/support never moves with a label.
    original_baseline_job=read(q.work/'jobs/native-baseline.json')
    mismatched=copy.deepcopy(original_baseline_job)
    original_points=next(a for a in mismatched['assets'] if a['role']=='points')
    wrong_points=read(Path(original_points['path']))
    wrong_points['origins'][0]['coordinates']=[145.02,-17.0]
    wrong_asset=q.source('native-mismatched-origin-points',wrong_points,'points')
    wrong_asset['receipt']['source_crs']=wrong_points['source_crs']
    mismatched['assets']=[wrong_asset if a['role']=='points' else a for a in mismatched['assets']]
    mismatched['parameters']['scenario_id']='native-mismatched-origin'
    changed,d=q.run('native-mismatched-origin',mismatched)
    changed_p=copy.deepcopy(p);changed_p['scenario_id']='reject-mismatched-native-origin'
    changed_p['baseline_route']={'graph_version':d['graph_version'],'profile_hash':d['profile_hash'],'scenario_id':'native-mismatched-origin'}
    changed_job=q.job('reject-mismatched-native-origin',c,changed_p,q.assumptions(changed_p,failed=False))
    changed_job['dependencies'] += [{'path':str(path/'bundle.json'),'sha256':sha(path/'bundle.json')} for path in [changed,paths[1]]]
    q.run('reject-mismatched-native-origin',changed_job,'native route origin coordinates differ from selected canonical care_origin')
    canonical=copy.deepcopy(original_baseline_job)
    canonical['assets']=[a for a in canonical['assets'] if a['role']!='points']
    canonical['parameters'].update(scenario_id='native-canonical-origin',care_origin_ids=['ORIGIN-X'],
                                    facility_versions=[{'facility_id':FACILITY,'facility_version':VERSION}])
    changed,d=q.run('native-canonical-origin',canonical)
    changed_p=copy.deepcopy(p);changed_p['scenario_id']='canonical-native-origin-binding'
    changed_p['baseline_route']={'graph_version':d['graph_version'],'profile_hash':d['profile_hash'],'scenario_id':'native-canonical-origin'}
    changed_job=q.job('canonical-native-origin-binding',c,changed_p,q.assumptions(changed_p,failed=False))
    changed_job['dependencies'] += [{'path':str(path/'bundle.json'),'sha256':sha(path/'bundle.json')} for path in [changed,paths[1]]]
    out,d=q.run('canonical-native-origin-binding',changed_job)
    q.expected(out,{'scenario_population':40,'ground_route_loss_lower':40,'mean_route_change_s':1200,'comparable_route_population':40})
    bindings=[v['input_binding'] for selection in d['route_provenance']['selections'] for v in selection['native']]
    assert {b['origin_source'] for b in bindings}=={'canonical_care_origin_dependency','qualified_points_asset'}
    assert all(b['origin_count']==1 and b['facility_version_count']==1 for b in bindings)
    q.record('both_native_origin_modes_bind_exact_population_point_and_destination',{'before_s':1200,'after_s':2400,'coordinate_tolerance_degrees':1e-9,'facility_version':VERSION})
    base_route_job=read(q.work/'jobs/native-closed.json')
    helper_path=profile_dir/'qualified-helper.lua'
    helper_path.write_text('-- Synthetic receipt control: changing an admitted helper changes the route model identity.\nreturn { synthetic_control = true }\n')
    helper=q.source('native-changed-profile-helper',{'purpose':'Native profile helper identity control'},'profile_helper_qualification')
    helper.update(path=str(helper_path));helper['receipt'].update(asset_uri=str(helper_path),sha256=sha(helper_path))
    helper_job=copy.deepcopy(base_route_job)
    helper_job['parameters']['scenario_id']='native-changed-helper';helper_job['assets'].append(helper)
    changed,d=q.run('native-changed-helper',helper_job)
    changed_p=copy.deepcopy(p);changed_p['scenario_id']='reject-changed-helper';changed_p['disrupted_route']={'graph_version':d['graph_version'],'profile_hash':d['profile_hash'],'scenario_id':'native-changed-helper'}
    changed_job=q.job('reject-changed-helper',c,changed_p,q.assumptions(changed_p,failed=False))
    changed_job['dependencies'] += [{'path':str(path/'bundle.json'),'sha256':sha(path/'bundle.json')} for path in [paths[0],changed]]
    q.run('reject-changed-helper',changed_job,'native source/profile/helper/tool identity: profile_files')

    # The same pinned native partition work is invoked through a distinct
    # recorded executable. This tests producer identity, not another OSRM version.
    original_runtime=q.runtime
    runtime=copy.deepcopy(q.config);underlying=runtime['tools']['osrm_partition']
    wrapper=q.work/'sources/osrm-partition-identity-control.sh'
    wrapper.write_text('#!/bin/sh\nexec '+shlex.quote(underlying['path'])+' "$@"\n');wrapper.chmod(0o755)
    runtime['tools']['osrm_partition']={**underlying,'path':str(wrapper),'sha256':sha(wrapper)}
    changed_runtime=q.work/'sources/runtime-changed-partition-identity.json';save(changed_runtime,runtime)
    save(q.work/'sources/native-pin-control-receipt.json',{'purpose':'Changed producing-tool identity, same underlying pinned OSRM work; not another OSRM-version qualification','original_runtime':str(original_runtime),'original_runtime_sha256':sha(original_runtime),'case_runtime':str(changed_runtime),'case_runtime_sha256':sha(changed_runtime),'underlying_tool':underlying,'wrapper':{'path':str(wrapper),'sha256':sha(wrapper),'bytes':wrapper.read_text()}})
    pin_job=copy.deepcopy(base_route_job);pin_job['parameters']['scenario_id']='native-changed-tool-pin'
    try:
        q.runtime=changed_runtime
        changed,d=q.run('native-changed-tool-pin',pin_job)
    finally:
        q.runtime=original_runtime
    changed_p=copy.deepcopy(p);changed_p['scenario_id']='reject-changed-tool-pin';changed_p['disrupted_route']={'graph_version':d['graph_version'],'profile_hash':d['profile_hash'],'scenario_id':'native-changed-tool-pin'}
    changed_job=q.job('reject-changed-tool-pin',c,changed_p,q.assumptions(changed_p,failed=False))
    changed_job['dependencies'] += [{'path':str(path/'bundle.json'),'sha256':sha(path/'bundle.json')} for path in [paths[0],changed]]
    q.run('reject-changed-tool-pin',changed_job,'native source/profile/helper/tool identity: native_pins')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--binary',type=Path,required=True);parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--existing-binary',action='store_true');args=parser.parse_args()
    q=Qualification(args.binary,args.runtime,args.output,args.existing_binary)
    try:
        synthetic(q)
        save(q.work/'qualification.json',{'status':'passed','checks_passed':len(q.results),'checks':q.results,'binary':str(q.binary),'binary_sha256':q.binary_sha,'runtime':str(q.runtime),'runtime_sha256':sha(q.runtime),'network_acquisition':False,'publication_performed':False,'scope':'Synthetic-only native geometric exposure, three-valued dependency and new-loss bounds, backup arithmetic, source/rights/protocol boundaries, and one actual native OSRM closure. No empirical resilience or outage validation.'})
    except Exception as exc:
        save(q.work/'qualification-failure.json',{'status':'failed','checks_passed':len(q.results),'checks':q.results,'binary_sha256':q.binary_sha,'error':repr(exc)});raise


if __name__=='__main__':main()

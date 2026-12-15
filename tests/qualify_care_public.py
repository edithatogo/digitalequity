#!/usr/bin/env python3
"""Prepare or execute the bounded hospital-access qualification from local inputs.

Preparation reads identities/hashes only and freezes settings before empirical
origin/routing/access execution. This developer driver acquires no data and uses
the production Rust CLI for every spatial, routing and access operation.
"""
from __future__ import annotations
import argparse,copy,datetime,hashlib,json,subprocess
from pathlib import Path
from tests.qualify_connectivity_compare import Qualification,read,save,sha,ROOT

def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def dep(path):return {'path':str(path.resolve()),'sha256':sha(path)}

def profile_assets(args, duration=False):
    assets=[copy.deepcopy(a) for a in read(args.base_route_job)['assets'] if a['role']=='profile' or a['role'].startswith('profile_helper')]
    if duration:
        base=next(a for a in assets if a['role']=='profile')
        assert args.duration_profile.parent.resolve()==Path(base['path']).parent.resolve(),'duration wrapper must share the pinned helper directory'
        base['path']=str(args.duration_profile.resolve());base['receipt'].update(source_release_id='OSRM_AU_DURATION_'+sha(args.duration_profile)[:16],sha256=sha(args.duration_profile),asset_uri=str(args.duration_profile.resolve()),release_label='Project duration-weight sensitivity around unchanged upstream OSRM car profile',limitations='Local sensitivity wrapper sets left-hand traffic and duration weight; it is not a calibrated emergency transport model.')
    for a in assets:assert sha(a['path'])==a['receipt']['sha256']
    return assets

def graph_identity(args, assets, roads):
    base=next(a for a in assets if a['role']=='profile');parent=Path(base['path']).parent
    helpers=sorted([{'relative_path':str(Path(a['path']).relative_to(parent)),'sha256':a['receipt']['sha256']} for a in assets if a['role'].startswith('profile_helper')],key=lambda x:x['relative_path'])
    profile_hash=canonical_hash({'base_profile_name':Path(base['path']).name,'base_profile_sha256':base['receipt']['sha256'],'helper_inputs':helpers,'closed_way_ids':[],'profile_model':'external_car','wrapper_definition':'exclude_way_ids_before_base_process_way_v1'})
    runtime=read(args.runtime)
    pins=[{'name':name,'sha256':runtime['tools'][name]['sha256'],'version':runtime['tools'][name]['version']} for name in ['osrm_extract','osrm_partition','osrm_customize','osrm_node']]
    graph='osrm_'+canonical_hash({'source_sha256':next(a for a in roads if a['role']=='osm')['receipt']['sha256'],'profile_hash':profile_hash,'algorithm':'MLD','small_component_size':1,'threads':1,'native_pins':pins})
    return profile_hash,graph

def configuration(args):
    roads=read(args.road_assets)
    for a in roads:assert sha(a['path'])==a['receipt']['sha256'] and sha(a['terms_path'])==a['receipt']['terms_sha256']
    facility=next(r for r in read(args.facility_bundle)['tables']['facility']['rows'] if r['facility_id']=='AIHW_MYHOSPITALS:H0494')
    versions=[{k:facility[k] for k in ['facility_id','facility_version']}]
    coverage=read(args.coverage_bundle)['tables']['coverage_prediction']['rows'][0]
    fields=['source_release_id','operator_id','host_network_id','brand_id','network_sharing_group','footprint_id','technology','service_type','coverage_regime','model_version','map_reference_date','indoor_outdoor']
    selected={k:coverage[k] for k in fields}
    graphs={mode:graph_identity(args,profile_assets(args,mode=='duration'),roads) for mode in ['routability','duration']}
    base={'scenario_id':'drive30-basic-or-none','graph_version':graphs['routability'][1],'profile_hash':graphs['routability'][0],'route_scenario_id':'bounded-hospital-routability','facility_versions':versions,'service_type':'hospital','facility_scope':'bounded_hospital_selection','as_of_date':'2026-12-15','origin_method':'point_on_surface','population_basis':'source_count','population_concept':'usual_resident_persons','reference_period':'2021-08-10','threshold_s':1800,'coverage_definition':'basic_or_none','max_snap_distance_m':250.0,'opening_hours_policy':'reported_status','freshness_max_days':None,'coverage_selection':selected,'target_area_type':'SA1','target_geography_version':'ASGS2021','crosswalk_weight_basis':'area','crosswalk_reference_period':'2021','context':{'workforce_reference_period':None,'service_use_reference_period':None,'covariates':[],'classifications':[{'classification_id':'MMM','classification_version':'MMM2023'}]}}
    variants=[{}, {'scenario_id':'drive60-basic-or-none','threshold_s':3600}, {'scenario_id':'drive30-moderate-inclusive','coverage_definition':'basic_moderate_or_none'}, {'scenario_id':'drive30-centroid','origin_method':'centroid'}, {'scenario_id':'drive30-verified-24h','opening_hours_policy':'verified_24h'}, {'scenario_id':'drive30-verified-within365','freshness_max_days':365}, {'scenario_id':'drive30-strict-snap50','max_snap_distance_m':50.0}, {'scenario_id':'drive30-duration-profile','graph_version':graphs['duration'][1],'profile_hash':graphs['duration'][0],'route_scenario_id':'bounded-hospital-duration'}]
    scenarios=[]
    for changes in variants:
        setting=copy.deepcopy(base);setting.update(changes);scenarios.append({'scenario_id':setting['scenario_id'],'settings':setting})
    return roads,versions,graphs,scenarios

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ['runtime','facility-bundle','population-bundle','crosswalk-bundle','mmm-bundle','coverage-bundle','road-assets','base-route-job','duration-profile','protocol']:
        ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--prepare-protocol',action='store_true');ap.add_argument('--binary',type=Path);ap.add_argument('--output',type=Path)
    args=ap.parse_args();roads,versions,graphs,scenarios=configuration(args)
    if args.prepare_protocol:
        assert not args.protocol.exists(),'protocol is immutable; choose a new version for changed design'
        population=read(args.population_bundle)['tables']['population']['rows']
        document={'protocol_id':'TRACK02-FNQ-HOSPITAL-20261215-v1','created_at':datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),'scope':'Source-bounded demonstration: two2021 Brinsmead Mesh Blocks, Cairns Hospital reporting unit, December2026 bounded local OSM network. Not complete regional health-service access.','pre_analysis_disclosure':['Source schema, identifiers, public terms, raw coordinates, footprint geometry and population counts were inspected before this freeze. No real population origins, travel durations or access outcomes were calculated before protocol preparation.','Five hospital locations were qualified; this bounded road scenario selects Cairns Hospital only. No nearest-service claim extends beyond that selection.','Population totals refer to2021, facilities/road snapshots to2026, and the admitted TPG5G map to2025. This mixed-vintage model cannot estimate contemporary2026 population prevalence.','The admitted carrier-legacy map cannot supply ACMA standard tiers; real joint concern is expected to remain unqualified/unknown where no compatible tier exists. Sensitivity machinery is independently tested on synthetic standard-tier support.','Point-on-surface and centroid represent an area, not observed homes. Hospital grounds point is not a verified entrance. All native road snaps are bounded; no straight-line replacement.'],'origin_design':{'area_type':'MB','geography_version':'ASGS2021','area_codes':['30182690000','30184210000'],'population_source_rows':[{k:r[k] for k in ['area_code','source_count','source_count_status','reference_period']} for r in population],'methods':['point_on_surface','centroid'],'sampling_weight':1.0},'routing_graphs':{mode:{'profile_hash':v[0],'graph_version':v[1]} for mode,v in graphs.items()},'road_source_sha256':next(a for a in roads if a['role']=='osm')['receipt']['sha256'],'runtime_sha256':sha(args.runtime),'scenarios':scenarios,'uncertainty':'Report observed-data unknowns, source incompleteness and model sensitivities separately. No statistical confidence interval or causal/clinical-readiness inference.','sharing':'Local review only. Preserve all original source, noncommercial/share-alike and conditional reuse decisions; no geometry or real raw-source publication.'}
        args.protocol.parent.mkdir(parents=True,exist_ok=True);save(args.protocol,document);print(json.dumps({'status':'prepared_before_empirical_execution','protocol':str(args.protocol),'sha256':sha(args.protocol),'scenarios':len(scenarios)}));return
    assert args.binary and args.output
    protocol=read(args.protocol);assert protocol['scenarios']==scenarios,'settings differ from frozen protocol'
    q=Qualification(args.binary,args.runtime,args.output)
    origin_dependencies=[];origin_ids=[]
    for method in ['point_on_surface','centroid']:
        job={'operation':'care-origins','assets':[],'dependencies':[dep(args.population_bundle)],'parameters':{'area_type':'MB','geography_version':'ASGS2021','area_codes':['30182690000','30184210000'],'population_concept':'usual_resident_persons','reference_period':'2021-08-10','population_basis':'source_count','origin_method':method}}
        out,diag=q.run('origins-'+method,job);origin_dependencies.append(dep(out/'bundle.json'));origin_ids.extend(r['origin_id'] for r in read(out/'bundle.json')['tables']['care_origin']['rows'])
    routes={};route_summary={}
    for mode in ['routability','duration']:
        job={'operation':'route','assets':roads+profile_assets(args,mode=='duration'),'dependencies':origin_dependencies+[dep(args.facility_bundle)],'parameters':{'profile_model':'external_car','scenario_id':'bounded-hospital-'+mode,'max_snap_distance_m':250.0,'closed_way_ids':[],'crs_operations':read(args.base_route_job)['parameters']['crs_operations'],'care_origin_ids':sorted(origin_ids),'facility_versions':versions}}
        out,diag=q.run('route-'+mode,job);assert diag['profile_hash']==graphs[mode][0] and diag['graph_version']==graphs[mode][1],diag
        routes[mode]=dep(out/'bundle.json');route_summary[mode]={'graph_version':diag['graph_version'],'profile_hash':diag['profile_hash'],'route_status_counts':diag['route_status_counts'],'restriction_relations_retained':diag['restriction_relations_retained']};q.record('real_native_route_'+mode,route_summary[mode])
    outputs=[];summaries=[]
    for scenario in scenarios:
        p=copy.deepcopy(scenario['settings']);p['protocol']={'path':str(args.protocol.resolve()),'sha256':sha(args.protocol)}
        mode='duration' if scenario['scenario_id']=='drive30-duration-profile' else 'routability'
        job={'operation':'care-access','assets':[],'dependencies':[routes[mode],dep(args.crosswalk_bundle),dep(args.mmm_bundle),dep(args.coverage_bundle)],'parameters':p}
        out,diag=q.run(scenario['scenario_id'],job);assert diag['protocol_binding']['status']=='matched';outputs.append(dep(out/'bundle.json'));rows=read(out/'bundle.json')['tables']['care_access']['rows'];assert all(r['facility_scope']=='bounded_hospital_selection' for r in rows)
        summaries.append({'scenario_id':scenario['scenario_id'],'rows':[{k:r[k] for k in ['area_type','area_code','total_population','joint_flagged_population','joint_evaluable_population','unknown_population','unreachable_population','travel_concern_population','joint_fraction_evaluable']} for r in rows],'facility_selection':diag['facility_selection'],'route_summary':diag['route_summary'],'allocation':diag['allocation']})
        q.record('real_access_'+scenario['scenario_id'],{'rows':len(rows),'protocol':'matched'})
    job={'operation':'care-report','assets':[],'dependencies':outputs,'parameters':{'title':'Bounded Brinsmead-to-Cairns Hospital access scenarios','research_question':'What can qualified local sources establish about modelled hospital travel and compatible coverage concern for two selected population supports?','population':'Two selected2021 Brinsmead Mesh Blocks:94 recorded residents in one,0 in the other; this is not the full population of either reporting SA1.','period':'2021 population;2025 legacy prediction;December2026 hospital, location and road snapshots','use_scope':'local_review','export_geometry':False,'output_licence_url':None}}
    out,_=q.run('report',job)
    repeated,_=q.run('report-repeat',job)
    files={str(f.relative_to(out/'report')):sha(f) for f in (out/'report').rglob('*') if f.is_file()};again={str(f.relative_to(repeated/'report')):sha(f) for f in (repeated/'report').rglob('*') if f.is_file()};assert files==again
    q.record('public_report_replay_identical',{'files':files})
    check=subprocess.run([str(q.binary),'--runtime',str(q.runtime),'--offline','manifest','verify','--input',str(out/'manifest.json')],cwd=ROOT,text=True,capture_output=True);assert check.returncode==0,check.stderr
    q.record('public_report_manifest_verified',{'status':'passed'})
    save(q.work/'qualification.json',{'status':'passed','checks':q.results,'protocol_sha256':sha(args.protocol),'scenarios':summaries,'routing':route_summary,'report_files':files,'executable_sha256':sha(q.binary),'runtime_sha256':sha(q.runtime),'scope':'Actual staged public sources, bounded hospital-only local model; no publication or clinical readiness claim.'})
if __name__=='__main__':main()

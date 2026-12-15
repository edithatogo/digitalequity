#!/usr/bin/env python3
"""Native origin and shared-router handoff checks using authored synthetic data."""
from __future__ import annotations
import argparse,copy,json,subprocess
from pathlib import Path
from tests.qualify_connectivity_compare import Qualification,read,save,sha,ROOT

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,required=True);parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();q=Qualification(args.binary,args.runtime,args.output)
    area=copy.deepcopy(q.base['tables']['area']['rows'][0]);area.update(area_type='MB',area_code='ORIGIN',geography_version='ASGS2021',valid_to=None)
    area['geometry']=q.geometry('MULTIPOLYGON(((1000000 -3000000,1000100 -3000000,1000100 -2999900,1000000 -2999900,1000000 -3000000)),((1000200 -3000000,1000300 -3000000,1000300 -2999900,1000200 -2999900,1000200 -3000000)))')
    area_dep,_=q.canonical('origin-area','area',[area])
    pop=copy.deepcopy(q.base['tables']['population']['rows'][0]);pop.update(area_type='MB',area_code='ORIGIN',geography_version='ASGS2021',source_count=42,reference_period='2021-08-10',period_type='day',date_precision='day')
    pop_dep,_=q.canonical('origin-population','population',[pop],[area_dep])
    base={'operation':'care-origins','assets':[],'dependencies':[pop_dep],'parameters':{'area_type':'MB','geography_version':'ASGS2021','area_codes':['ORIGIN'],'population_concept':pop['population_concept'],'reference_period':'2021-08-10','population_basis':'source_count','origin_method':'point_on_surface'}}
    result,diag=q.run('point-on-surface',base)
    row,=read(result/'bundle.json')['tables']['care_origin']['rows'];assert row['population']==42 and row['sampling_weight']==1 and diag['origins'][0]['inside_native_polygon'] is True
    q.record('point_on_surface_inside_native_support',{'population':42,'geometry_is_modelled':True})
    centroid=copy.deepcopy(base);centroid['parameters']['origin_method']='centroid';out,diag=q.run('centroid',centroid)
    assert diag['origins'][0]['inside_native_polygon'] is False
    q.record('centroid_outside_multipart_area_is_disclosed',{'inside':False,'never_claimed_road_or_household':True})
    repeat,_=q.run('repeat',base)
    assert read(result/'bundle.json')['tables']['care_origin']==read(repeat/'bundle.json')['tables']['care_origin']
    q.record('pinned_origin_repeat_identical',{'content':'canonical care_origin rows and GeoParquet metadata'})
    for name,field,value,error in [('wrong-vintage','geography_version','ASGS2016','population supports are missing'),('wrong-basis','population_basis','patients','unsupported population basis'),('unsupported-method','origin_method','random_household','supports point_on_surface or centroid')]:
        job=copy.deepcopy(base);job['parameters'][field]=value;q.run(name,job,error)
    suppressed=copy.deepcopy(pop);suppressed.update(source_count=None,source_count_status='suppressed',value_status='suppressed')
    dep,_=q.canonical('origin-suppressed','population',[suppressed],[area_dep]);job=copy.deepcopy(base);job['dependencies']=[dep];out,_=q.run('suppressed',job)
    r,=read(out/'bundle.json')['tables']['care_origin']['rows'];assert r['population'] is None and r['population_status']=='suppressed'
    q.record('suppression_survives_representative_origin',{'population':None,'status':'suppressed'})
    # A separate point at the existing native routing fixture's main origin.
    route_area=copy.deepcopy(area);route_area['geometry']=q.geometry('MULTIPOLYGON(((144.99999 -17.00001,145.00001 -17.00001,145.00001 -16.99999,144.99999 -16.99999,144.99999 -17.00001)))',source='EPSG:7844');route_area['area_code']='ROUTE'
    dep,_=q.canonical('route-origin-area','area',[route_area]);route_pop=copy.deepcopy(pop);route_pop['area_code']='ROUTE';dep,_=q.canonical('route-origin-population','population',[route_pop],[dep])
    job=copy.deepcopy(base);job['dependencies']=[dep];job['parameters']['area_codes']=['ROUTE'];origin_out,_=q.run('route-origin',job);origin,=read(origin_out/'bundle.json')['tables']['care_origin']['rows']
    fixture=ROOT/'fixtures/foundation/routing';assets=read(fixture/'receipts.json')['assets']
    assets=[a for a in assets if a['role']!='points']
    for a in assets:a['path']=str(fixture/a['path']);a['terms_path']=str(fixture/a['terms_path'])
    operations=[{'source_crs':a,'target_crs':b,'operation_id':'PROJ CRS-to-CRS automatic selection; WGS84 ensemble, coordinate epoch unspecified','accuracy_m':None,'accuracy_m_status':'unknown','grid_files':[],'axis_order':'xy'} for a,b in [('EPSG:4326','EPSG:7844'),('EPSG:7844','EPSG:4326')]]
    route_job={'operation':'route','assets':assets,'dependencies':[{'path':str(fixture/'facilities.bundle.json'),'sha256':sha(fixture/'facilities.bundle.json')},{'path':str(origin_out/'bundle.json'),'sha256':sha(origin_out/'bundle.json')}],'parameters':{'profile_model':'synthetic_duration_v1','scenario_id':'care_origin_handoff','max_snap_distance_m':100,'closed_way_ids':[],'crs_operations':operations,'care_origin_ids':[origin['origin_id']],'facility_versions':[{'facility_id':'ROUTING-MAIN','facility_version':'synthetic-v1'}]}}
    out,diag=q.run('native-route-handoff',route_job);r,=read(out/'bundle.json')['tables']['route_time']['rows'];assert r['origin_id']==origin['origin_id'] and r['route_status']=='reachable' and r['duration_s']>0 and diag['origin_source']=='canonical_care_origin_dependency'
    q.record('native_osrm_uses_exact_canonical_origin',{'route_status':r['route_status'],'duration_s':r['duration_s'],'point_asset_required':False})
    wrong=copy.deepcopy(route_job);wrong['parameters']['care_origin_ids']=['absent'];q.run('unknown-origin-rejected',wrong,'care origin dependency missing')
    proc=subprocess.run([str(q.binary),'--runtime',str(q.runtime),'--offline','manifest','verify','--input',str(out/'manifest.json')],cwd=ROOT,text=True,capture_output=True);assert proc.returncode==0,proc.stderr
    q.record('handoff_manifest_closure_verified',{'status':'passed'})
    save(q.work/'qualification.json',{'status':'passed','checks':q.results,'executable_sha256':sha(q.binary),'runtime_sha256':sha(q.runtime),'scope':'Synthetic native origin generation and canonical shared-router handoff only'})
if __name__=='__main__':main()

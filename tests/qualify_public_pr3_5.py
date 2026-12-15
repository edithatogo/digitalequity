#!/usr/bin/env python3
"""Six bounded public-source checks through the Rust/native PR3–5 adapters.

No acquisition is performed. --source-dir contains the preserved acquisition
layout: acquisition_assets.json, abs_{mb,sa1,sa2}_2021_gda2020.zip and their
abs_*_2021_metadata.xml snapshots; abs_mb_counts_2021.xlsx;
abs_gcp_sa2_qld_2021.zip; abs_seifa_sa2_2021.xlsx; abs_copyright.html;
gcp_terms.txt; mmm_brinsmead_2023.json; and mmm_item.json.

Every asset and terms file is read locally. All resolved jobs, canonical outputs,
regenerated descriptors and the qualification receipt are written under --output.
"""
from pathlib import Path
import argparse
import importlib.util,json,hashlib,subprocess
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--binary',type=Path,default=root/'target/release/dhe')
parser.add_argument('--runtime',type=Path,default=root/'runtime.local.json')
parser.add_argument('--source-dir',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
base=args.source_dir.resolve()
spec=importlib.util.spec_from_file_location('qualify',root/'tests/qualify_pr3_5.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
q=mod.Qualification(args.binary,args.runtime,args.output)
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
acq={Path(v['path']).name:v for v in json.load(open(base/'acquisition_assets.json'))}
landing='https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files'
def source(filename,sourceid,native,terms,landing_url,period='2021',crs=None,url=None):
 p=base/filename; meta=acq.get(filename,{})
 if meta: assert meta['sha256']==h(p)
 return {'schema_version':'0.1.0','source_release_id':sourceid+'_'+h(p)[:12],'source_id':sourceid,'publisher':'Australian Bureau of Statistics','landing_url':landing_url,'asset_uri':url or meta['url'],'release_label':sourceid+' pinned '+h(p)[:12],'retrieved_at':meta.get('retrieved_at','2026-12-14T20:43:57.942575+00:00').replace('+00:00','Z'),'published_at':None,'observed_start':None,'observed_end':None,'reference_period':period,'period_type':'calendar_year','date_precision':'year','sha256':h(p),'source_crs':crs,'native_geography':native,'native_resolution':'Publisher native support; bounded codes selected locally','licence_name':'Creative Commons Attribution 4.0 International (data fields; documented exceptions retained)','licence_url':'https://www.abs.gov.au/website-privacy-copyright-and-disclaimer','terms_sha256':h(base/terms),'attribution':'Based on Australian Bureau of Statistics data. ABS data used with permission from the Australian Bureau of Statistics. Source product and access date retained in this receipt.','receipt_status':'verified_asset','analysis_eligibility':'eligible','analysis_eligibility_reason':'Public asset and archived terms bytes inspected; mapped public data fields under CC BY4.0','access_status':'public_download','reuse_status':'permitted','redistribution_status':'conditional','evidence_url':landing_url,'limitations':'Only mapped public data fields are admitted; logos, third-party content and microdata exceptions are not licensed by this receipt. ABS counts are perturbed. A bounded local validation is not a national release qualification.'}
def job(role,op,file,receipt,terms,params,deps=()):return {'operation':op,'assets':[{'role':role,'path':str(base/file),'terms_path':str(base/terms),'receipt':receipt}],'parameters':params,'dependencies':[{'path':str(p/'bundle.json'),'sha256':h(p/'bundle.json')} for p in deps]}
mbcodes=['30182690000','30184210000']; sa1codes=[f'306011138{n:02d}' for n in range(1,15)]
outputs={}; descriptors=[]
for at,codes in [('SA2',['306011138']),('SA1',sa1codes),('MB',mbcodes)]:
 low=at.lower();file=f'abs_{low}_2021_gda2020.zip';terms=f'abs_{low}_2021_metadata.xml'
 receipt=source(file,'ABS_ASGS2021_'+at,at+':ASGS2021',terms,landing,crs='EPSG:7844')
 params={'layer':at+'_2021_AUST_GDA2020','area_type':at,'geography_version':'ASGS2021','code_column':at+'_CODE21','codes':codes,'nonspatial_codes':[],'valid_from':'2021-07-01','valid_to':'2026-07-01'}
 if at=='SA2':params['name_column']='SA2_NAME21'
 outputs[at]=q.run('public-boundaries-'+low,job('boundaries','abs-boundaries',file,receipt,terms,params))
 descriptors.append({'dataset':at+'_2021_GDA2020','asset_url':receipt['asset_uri'],'asset_sha256':receipt['sha256'],'terms_sha256':receipt['terms_sha256'],'crs':'EPSG:7844','native_geography':receipt['native_geography'],'bounded_validation_codes':codes,'adapter':'abs-boundaries','limitations':receipt['limitations']})
q.record('public_abs_geography',{'SA2_rows':1,'SA1_rows':14,'MB_rows':2,'canonical_crs':'EPSG:7844'})
receipt=source('abs_mb_counts_2021.xlsx','ABS_MB_COUNTS2021','MB:ASGS2021','abs_copyright.html','https://www.abs.gov.au/census/guide-census-data/mesh-block-counts/latest-release')
counts=q.run('public-mb-counts',job('covariates','abs-covariates','abs_mb_counts_2021.xlsx',receipt,'abs_copyright.html',{'dataset':'mesh_block_counts','area_type':'MB','geography_version':'ASGS2021','reference':'2021','area_codes':mbcodes,'sheets':['Table 3','Table 3.1']},[outputs['MB']]))
values={r['area_code']:r['source_count'] for r in q.rows(counts,'population')}; assert values=={'30182690000':94,'30184210000':0};q.record('public_mb_counts',values)
descriptors.append({'dataset':'MB_COUNTS2021','asset_url':receipt['asset_uri'],'asset_sha256':receipt['sha256'],'terms_sha256':receipt['terms_sha256'],'native_geography':receipt['native_geography'],'mapping':{'code':'Field1','dwellings':'Field4','persons':'Field5','sheets':['Table 3','Table 3.1']},'limitations':receipt['limitations']})
receipt=source('abs_gcp_sa2_qld_2021.zip','ABS_GCP2021_QLD_SA2','SA2:ASGS2021','gcp_terms.txt','https://www.abs.gov.au/census/find-census-data/datapacks')
gcp=q.run('public-gcp',job('covariates','abs-covariates','abs_gcp_sa2_qld_2021.zip',receipt,'gcp_terms.txt',{'dataset':'gcp','area_type':'SA2','geography_version':'ASGS2021','reference':'2021','area_codes':['306011138'],'state':'QLD'},[outputs['SA2']]))
pop=q.rows(gcp,'population')[0];assert pop['source_count']==5537
v={r['variable_id']:r for r in q.rows(gcp,'covariate')}
for var,n in [('age_65_plus_count',656),('core_activity_assistance_count',202),('one_or_more_long_term_conditions_count',1292),('age_65_plus_living_alone_count',112),('assistance_not_stated_count',243)]: assert v[var]['value']==n,(var,v[var])
assert v['age_65_plus_living_alone_share']['denominator']==5265
q.record('public_gcp_native_values',{'usual_residents':5537,'age65plus':656,'assistance':202,'one_or_more_conditions':1292,'older_living_alone':112,'private_dwelling_denominator':5265})
descriptors.append({'dataset':'GCP2021_QLD_SA2','asset_url':receipt['asset_uri'],'asset_sha256':receipt['sha256'],'terms_sha256':receipt['terms_sha256'],'native_geography':receipt['native_geography'],'tables':['G01','G18','G20A','G20B','G27B'],'limitations':receipt['limitations']})
receipt=source('abs_seifa_sa2_2021.xlsx','ABS_SEIFA2021_SA2','SA2:ASGS2021','abs_copyright.html','https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/2021')
seifa=q.run('public-seifa',job('covariates','abs-covariates','abs_seifa_sa2_2021.xlsx',receipt,'abs_copyright.html',{'dataset':'seifa','area_type':'SA2','geography_version':'ASGS2021','reference':'2021','area_codes':['306011138']},[outputs['SA2']]))
v=q.rows(seifa,'covariate')[0];mod.near(v['value'],1059.603666,1e-6)
dec={r['classification_id']:r['class_code'] for r in q.rows(seifa,'classification')};assert dec=={'IRSD_NATIONAL_DECILE':'8','IRSD_STATE_DECILE':'9'}
q.record('public_seifa',{'irsd_score':v['value'],'national_decile':8,'state_decile':9})
descriptors.append({'dataset':'SEIFA2021_SA2','asset_url':receipt['asset_uri'],'asset_sha256':receipt['sha256'],'terms_sha256':receipt['terms_sha256'],'native_geography':receipt['native_geography'],'mapping':{'sheet':'Table 2','code':'Field1','irsd_score':'Field4','national_decile':'Field7','state_decile':'Field12','exclusions':'Table 6'},'limitations':receipt['limitations']})
url='https://services5.arcgis.com/OvOcYIrJnM97ABBA/arcgis/rest/services/Modified_Monash_Model_2023/FeatureServer/2/query?where=SA1_CODE21+LIKE+%27306011138%25%27&outFields=SA1_CODE21%2CMMM_CODE23%2CMMM_NAME23%2CSTE_CODE21&returnGeometry=false&orderByFields=SA1_CODE21&resultRecordCount=2000&f=json'
receipt=source('mmm_brinsmead_2023.json','MMM2023_SA1_BOUNDED','SA1:ASGS2021','mmm_item.json','https://services5.arcgis.com/OvOcYIrJnM97ABBA/arcgis/rest/services/Modified_Monash_Model_2023/FeatureServer/2',period='2023',url=url)
receipt.update(publisher='Department of Health, Disability and Ageing',access_status='public_api',licence_url='https://creativecommons.org/licenses/by/4.0/',licence_name='Creative Commons Attribution 4.0 International',attribution='Based on Australian Bureau of Statistics data; Department of Health, Disability and Ageing',limitations='MMM2023 class version, ASGS2021 SA1 support. Bounded public query only; no inference that all health access is equivalent within a class.',redistribution_status='permitted')
mmm=q.run('public-mmm',job('classification','classification','mmm_brinsmead_2023.json',receipt,'mmm_item.json',{'dataset':'mmm2023','native_area_type':'SA1','geography_version':'ASGS2021','classification_version':'MMM2023','area_codes':sa1codes},[outputs['SA1']]))
assert len(q.rows(mmm,'classification'))==14 and {r['class_code'] for r in q.rows(mmm,'classification')}=={'2'}
q.record('public_mmm',{'SA1_rows':14,'class':'2','label':'Regional centres','geography':'ASGS2021','classification':'MMM2023'})
descriptors.append({'dataset':'MMM2023_SA1','asset_url':receipt['asset_uri'],'asset_sha256':receipt['sha256'],'terms_sha256':receipt['terms_sha256'],'terms_url':'https://www.arcgis.com/sharing/rest/content/items/c582d51d0d604e9aba79c2b6786ef72d?f=pjson','native_geography':receipt['native_geography'],'limitations':receipt['limitations']})
cross={'operation':'crosswalk','assets':[],'parameters':{'source_area_type':'MB','source_geography_version':'ASGS2021','source_codes':mbcodes,'target_area_type':'SA1','target_geography_version':'ASGS2021','target_codes':sa1codes,'reference_period':'2021','period_type':'calendar_year','date_precision':'year','verify_candidates':True},'dependencies':[{'path':str(p/'bundle.json'),'sha256':h(p/'bundle.json')} for p in (outputs['MB'],outputs['SA1'])]}
crossout=q.run('public-crosswalk',cross)
alloc={'operation':'abs-covariates','assets':[],'parameters':{'dataset':'allocate_population','geography_version':'ASGS2021','source_area_type':'MB','source_codes':mbcodes,'target_area_type':'SA1','target_geography_version':'ASGS2021','crosswalk_reference_period':'2021'},'dependencies':[{'path':str(p/'bundle.json'),'sha256':h(p/'bundle.json')} for p in (crossout,counts)]}
allocated=q.run('public-allocation',alloc)
d=json.load(open(allocated/'manifest.json'))['parameters']['adapter_diagnostics'];mod.near(d['allocated_population'],94,1e-6);mod.near(d['uncovered_population'],0,1e-6)
q.record('public_exact_crosswalk_allocation',d)
mod.save(q.output/'qualification.json',{'status':'passed','scope':'bounded public native PR3-5 qualification, Brinsmead Queensland','binary_sha256':h(q.binary),'runtime_sha256':h(q.runtime),'cases':q.results,'limitations':'Only one SA2, fourteen SA1s and two MBs. PHN/PHA/ADII real provider assets remain unacquired; native canonical receipt interface qualified with synthetic records.'})
for family,ids in [('geography',lambda s:s['dataset'].endswith('_2021_GDA2020')),('covariates',lambda s:s['dataset'] in ['MB_COUNTS2021','GCP2021_QLD_SA2','SEIFA2021_SA2']),('classification',lambda s:s['dataset']=='MMM2023_SA1')]:
 mod.save(q.output/(family+'-public-source-descriptors.json'),{'acquisition_separate':True,'reviewed_at_utc':'2026-12-14','status':'bounded_native_validation_passed','sources':[s for s in descriptors if ids(s)]})
print(json.dumps({'status':'passed','qualification':str(q.output/'qualification.json')}),flush=True)

import csv, hashlib, io, itertools, json, sqlite3, subprocess, sys
from pathlib import Path
ROOT=Path('/workspace/scratch/045658caebe4/digitalequity')
files=['tools/mobile_audit_support.py','tools/audit_vintages.py','tests/native_audit_vintages.py','tests/test_mobile_audit_support.py','tests/test_audit_vintages.py','tests/test_track07_release.py']
def identities(): return {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files}
before=identities(); sys.path.insert(0,str(ROOT))
from tools.mobile_audit_support import compare_support
from tools import audit_vintages, mobile_audit
assert sys.version_info[:3]==(3,15,1)
def key(n,category=None,release='fixture'):
    r=dict(source_release_id=release,source_record_id=str(n),metric_support_id='fixture-operator-mode-time')
    return r if category is None else dict(r,category=category)
frame=[key(1,'aligned'),key(2,'unknown')]; r=compare_support([],frame)
assert r['selected_count']==0 and r['status']=='consistent_keys_only'
assert r['frame_counts']==dict(aligned=1,nonaligned=0,unknown=1)
assert r['surveyed_metres'] is None and r['outage_count'] is None and r['analytical_admission'] is False
frame.append(key(3,'nonaligned')); a=compare_support([],frame); b=compare_support([key(3)],frame)
assert a['status']=='support_disagreement' and a['unlisted_nonaligned']==1
assert b['status']=='consistent_keys_only' and b['unlisted_nonaligned']==0
for permutation in itertools.permutations(frame):
    assert compare_support([],list(permutation))==a
    assert compare_support([key(3)],list(permutation))==b
refusals=0
for selected,support in [(None,frame),((),frame),({},frame),([],None),([],[]),([],{}),([],[frame[0],frame[0]]),([],[frame[0],key(7,'aligned','other')]),([],[key(9,'not-sampled')]),([],[key(9)])]:
    try: compare_support(selected,support)
    except ValueError: refusals+=1
    else: raise AssertionError('unqualified support accepted')
assert refusals==10
shape='MULTIPOLYGON (((10 -1,11 -1,11 -2,10 -1)))'; other='MULTIPOLYGON (((20 -1,21 -1,21 -2,20 -1)))'; negative='No MNO claimed coverage'
base=[shape,'1','101','Optus','QLD','Fictional area','No audit roads coverage','With MNO claimed coverage','No feedback from MNO','alpha','2026','3','2','202602-y2b3']; rows=[]
for n,edits in enumerate([{}, {7:negative,9:'beta'},{8:'Coverage not found'},{3:'TPG',7:negative},{11:'4',7:negative},{13:'202602-b1',7:negative},{2:'102',7:negative},{0:other,7:negative}],1):
    r=base.copy(); r[1]=str(n)
    for k,v in edits.items(): r[k]=v
    rows.append(r)
def diagnose(items):
    s=io.StringIO(newline=''); w=csv.writer(s); w.writerow(mobile_audit.SEPTEMBER_COLUMNS); w.writerows(items)
    return audit_vintages.diagnose(s.getvalue().encode(),audit_vintages.record())
out=diagnose(rows)
assert out['records']==8 and out['joint']==dict(groups=8,prediction_disagreements=0)
assert out['joint_without_feedback']==dict(groups=6,prediction_disagreements=1)
assert out['feedback_contradictions']==0
assert all(out[k] is None for k in ('independent_observations','map_version_for_rows','complete_survey_frame'))
assert out['analytical_admission'] is False and out['redistribution'] is False
assert 'Fictional area' not in json.dumps(out) and 'alpha' not in json.dumps(out)
with sqlite3.connect(':memory:') as db:
    db.execute('CREATE TABLE audit(shape,fid,tile,op,state,area,audit,prediction,feedback,details,year,day,month,batch)')
    db.executemany('INSERT INTO audit VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
    groups,disagreements=db.execute('SELECT COUNT(*), SUM(n>1) FROM (SELECT COUNT(DISTINCT prediction) n FROM audit GROUP BY shape,tile,op,state,area,year,month,day,batch)').fetchone()
assert (groups,disagreements)==(6,1)
assert diagnose(list(reversed(rows)))==out
changed=[r.copy() for r in rows]
for n,r in enumerate(changed): r[9]=f'unrelated note {n}'; r[8]='No feedback from MNO'
assert diagnose(changed)['joint_without_feedback']==out['joint_without_feedback']
after=identities(); assert before==after
revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
print(json.dumps(dict(status='passed',scope='independent synthetic known answers only',python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,checkout_revision=revision,source_sha256=after,source_unchanged_during_check=True,invalid_support_inputs_refused=refusals,frame_permutations=6,rows=8,support_groups=6,prediction_disagreements=1,historical_conditional_groups=8,historical_conditional_prediction_disagreements=0,native_real_source_replay=False,scientific_acceptance=False),sort_keys=True,indent=2))

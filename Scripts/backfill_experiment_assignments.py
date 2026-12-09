#!/usr/bin/env python3
"""Reconstruct historical synthetic assignments from captured remote evaluation.
No randomization: use the exact server variant already persisted by the generator.
This is simulated historical instrumentation; the SDK did not run in the past.
"""
import hashlib,json
from pathlib import Path
r=Path('Data/Experiment');a=json.loads((r/'assignments.json').read_text());rows=[]
for line in (r/'events.jsonl').read_text().splitlines():
 e=json.loads(line)
 if e['event_type']!='$exposure':continue
 d=e['device_id'];v=a[d]['variant'];key='btgo-guided-onboarding'
 e['event_type']='[Experiment] Assignment';e['time']-=1
 e['insert_id']=hashlib.sha256(('assignment_v1/'+d).encode()).hexdigest()[:32]
 e['event_properties']={'[Experiment] '+key+'.variant':v,'demo_data':True,'data_source':'synthetic_experiment_backfill','experiment_dataset':'historical_simulation','assignment_reconstructed':True,'reconstruction_source':'captured_remote_evaluation','batch_id':'btgo_experiment_assignments_2026_12_09_v1'}
 e['user_properties']={'demo_data':True};rows.append(e)
p=r/'AssignmentHistory';p.mkdir(exist_ok=True)
(p/'events.jsonl').write_text(''.join(json.dumps(e,separators=(',',':'))+'\n' for e in rows))
print('Validated reconstructed assignment events:',len(rows));assert len(rows)==1464

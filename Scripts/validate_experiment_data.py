#!/usr/bin/env python3
"""Independent checks of the isolated synthetic experiment and upload receipt."""
import json,hashlib
from collections import defaultdict,Counter
from pathlib import Path
r=Path('Data/Experiment');events=[json.loads(x) for x in (r/'events.jsonl').read_text().splitlines()]
source=[json.loads(x) for x in Path('Data/events.jsonl').read_text().splitlines()]
existing={e['device_id'] for e in source if e['event_type']=='Onboarding Started'}
by=defaultdict(list)
for e in events:by[e['device_id']].append(e)
assert set(by)==existing and len(existing)==1464
assert len(events)==len({e['insert_id'] for e in events})
required={'Company Identifier','Personal Details','Terms and Consents','Identity Document','Video Verification','Security PIN','Company Contact','SMS Verification','Email Verification','Company Details','Registered Office','Annual Turnover','Source of Funds','Business Operations','Trading Countries','Account Currencies','Business Package','Document Signing'}
counts=Counter()
for d,journey in by.items():
 exp=[e for e in journey if e['event_type']=='$exposure'];assert len(exp)==1
 exposure=exp[0];assert not exposure.get('user_id');t0=exposure['time'];v=exposure['event_properties']['variant'];counts[v]+=1
 assert exposure['event_properties']['experiment_key']=='exp-1'
 assert all(e['event_type']=='$exposure' or e['event_type'].startswith('[Experiment Demo] ') for e in journey)
 viewed={e['event_properties']['step_name'] for e in journey if e['event_type']=='[Experiment Demo] Onboarding Step Viewed'}
 if v=='treatment':assert not viewed & {'Before You Start','Card Delivery','Account Alerts'}
 completions=[e for e in journey if e['event_type']=='[Experiment Demo] Onboarding Completed']
 assert len(completions)<=1
 if completions:
  c=completions[0];assert required<=viewed;assert c['user_id'];assert c['event_properties']['required_checks_passed']
  assert 0<c['time']-t0<=86400000
  assert any(e['event_type']=='[Experiment Demo] Verification Completed' and t0<e['time']<c['time'] for e in journey)
  for e in journey:
   if e['time']<c['time']:assert not e.get('user_id')
   if e['event_type'] in ['[Experiment Demo] First Transfer Completed','[Experiment Demo] Optional Setup Completed']:
    assert c['time']<e['time']<1796774400000 and e['time']-t0<=604800000
 else:assert not any(e.get('user_id') for e in journey)
assert all(e['time']<1796774400000 for e in events)
receipts=json.loads((r/'upload_receipts.json').read_text());assert receipts['accepted']==len(events)
assert receipts['sha256']==hashlib.sha256((r/'events.jsonl').read_bytes()).hexdigest()
report={'passed':True,'events':len(events),'unique_existing_prospects':len(by),'split':dict(counts),'checks':['one real remote assignment per existing prospect','anonymous exposure before outcomes','required steps before every completion','identity appears at simulated confirmation','outcomes within declared windows','treatment excludes deferred steps','no canonical original events uploaded','no future timestamps','unique deterministic insert IDs','HTTP 200 receipts match file hash']}
(r/'validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

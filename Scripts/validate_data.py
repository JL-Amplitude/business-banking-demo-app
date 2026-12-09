#!/usr/bin/env python3
import json,re
from collections import defaultdict, Counter
from datetime import datetime,timezone
from pathlib import Path
p=Path('Data');events=[json.loads(l) for l in (p/'events.jsonl').read_text().splitlines()]
assert len({e['insert_id'] for e in events})==len(events)
dates={datetime.fromtimestamp(e['time']/1000,timezone.utc).date().isoformat() for e in events}
assert len(dates)==45 and min(dates)=='2026-10-25' and max(dates)=='2026-12-08'
bydevice=defaultdict(list);transfers=defaultdict(list)
for e in events:
 assert len(e['device_id'])>=5 and e['session_id']<=e['time']
 assert e['event_properties']['demo_data'] is True
 assert e['time']<=1796774399999
 assert not any(k in e['event_properties'] for k in ['email','phone','iban','pin','otp','balance','amount','full_name','address'])
 if e['event_type']=='Onboarding Started' or e['event_type'].startswith('Onboarding Step'): assert 'user_id' not in e
 if e['event_type']=='Onboarding Completed': assert 'user_id' in e
 if e['event_type'].startswith('[AppsFlyer]'): assert e['event_properties']['integration_simulated']
 if e['event_type']=='[AI Feedback] Feedback': assert e['event_properties']['feedback_text'].startswith('[SYNTHETIC DEMO]')
 bydevice[e['device_id']].append(e)
 if 'transfer_id' in e['event_properties']:transfers[e['event_properties']['transfer_id']].append(e)
for rows in bydevice.values():
 users={e['user_id'] for e in rows if e.get('user_id')};assert len(users)<=1
for rows in transfers.values():
 names=[e['event_type'] for e in rows]
 if 'Transfer Completed' in names: assert 'Transfer Submitted' in names and 'Transfer Started' in names
 if 'Transfer Retried' in names: assert 'Transfer Failed' in names
print(f'PASS: {len(events):,} events, 45 dates, unique insert IDs, anonymous-to-known continuity, transfer ordering, synthetic markers, sensitive-property exclusion.')

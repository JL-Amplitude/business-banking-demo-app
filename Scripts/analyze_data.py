#!/usr/bin/env python3
"""Summarize synthetic intent-level outcomes; never sum daily unique users."""
import json
from pathlib import Path
from collections import defaultdict, Counter
rows=[json.loads(l) for l in Path('Data/events.jsonl').read_text().splitlines()]
onb=defaultdict(list);pay=defaultdict(list)
for e in rows:
 p=e['event_properties']
 if 'onboarding_id' in p:onb[p['onboarding_id']].append(e)
 if 'transfer_id' in p:pay[p['transfer_id']].append(e)
def result(groups,start,finish):
 stats=defaultdict(Counter)
 for events in groups.values():
  first=next((e for e in events if e['event_type']==start),None)
  if not first:continue
  version=first['app_version'];names={e['event_type'] for e in events}
  stats[version]['started']+=1;stats[version]['completed']+=finish in names
  stats[version]['failed_intents']+=('Transfer Failed' in names if start=='Transfer Started' else 'Identity Verification Failed' in names)
  stats[version]['retried_intents']+='Transfer Retried' in names
 return {v:{**dict(c),'conversion_pct':round(100*c['completed']/c['started'],2)} for v,c in stats.items()}
report={'onboarding_by_version':result(onb,'Onboarding Started','Onboarding Completed'),'payment_intents_by_version':result(pay,'Transfer Started','Transfer Completed')}
# Denominator: distinct submitted payment intents. Numerator: intents with timeout.
segments=defaultdict(Counter)
for tid,events in pay.items():
 first=next((e for e in events if e['event_type']=='Transfer Started'),None)
 if not first:continue
 key=first['app_version']+' / '+first['event_properties']['processing_type']+' / '+first['event_properties']['network_type']
 names={e['event_type'] for e in events}
 if 'Transfer Submitted' in names:segments[key]['submitted_intents']+=1
 if 'Transfer Failed' in names:segments[key]['failed_intents']+=1
report['payment_error_segments']={k:{**dict(v),'failed_intent_pct':round(100*v['failed_intents']/v['submitted_intents'],2)} for k,v in sorted(segments.items())}
report['totals']={'onboarding_starts':sum(c['started'] for c in report['onboarding_by_version'].values()),'onboarding_completions':sum(c['completed'] for c in report['onboarding_by_version'].values()),'payment_intents':sum(c['started'] for c in report['payment_intents_by_version'].values()),'completed_payment_intents':sum(c['completed'] for c in report['payment_intents_by_version'].values())}
Path('Data/analysis.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

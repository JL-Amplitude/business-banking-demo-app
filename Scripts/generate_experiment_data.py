#!/usr/bin/env python3
"""Explicit counterfactual demo, isolated from the original funnel. No invented significance.
Assignment: real Amplitude remote evaluation (50/50), not selected based on outcome.
Generation probabilities are fixed simulation assumptions, not estimated treatment effects.
"""
import argparse, concurrent.futures, hashlib, json, math, random, time, urllib.parse, urllib.request
from collections import Counter, defaultdict
from pathlib import Path
FLAG='btgo-guided-onboarding'; BATCH='btgo_experiment_2026_12_09_v1'
END=1796774400000 # 2026-12-09 00:00 UTC; never fabricate future outcomes.
STEPS=['Before You Start','Company Identifier','Personal Details','Terms and Consents','Identity Document','Video Verification','Security PIN','Company Contact','SMS Verification','Email Verification','Company Details','Registered Office','Annual Turnover','Source of Funds','Business Operations','Trading Countries','Account Currencies','Business Package','Card Delivery','Account Alerts','Document Signing']
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',default='Data/events.jsonl');p.add_argument('--output',default='Data/Experiment');p.add_argument('--evaluate',action='store_true');a=p.parse_args()
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 original=[json.loads(x) for x in Path(a.source).read_text().splitlines()]
 starts={e['device_id']:e for e in original if e['event_type']=='Onboarding Started'}
 known={e['device_id']:e['user_id'] for e in original if e.get('user_id') and e['device_id'] in starts}
 cache=out/'assignments.json'; assignments=json.loads(cache.read_text()) if cache.exists() else {}
 if a.evaluate:
  key=next(x.split('=',1)[1].strip() for x in Path('Config/Secrets.xcconfig').read_text().splitlines() if x.startswith('AMPLITUDE_API_KEY ='))
  def evaluate(device):
   url='https://api.lab.amplitude.com/v1/vardata?'+urllib.parse.urlencode({'device_id':device,'flag_keys':FLAG})
   for attempt in range(5):
    try:
     request=urllib.request.Request(url,headers={'Authorization':'Api-Key '+key,'X-Amp-Exp-Track':'no-track','X-Amp-Exp-Exposure-Track':'no-track'})
     with urllib.request.urlopen(request,timeout=20) as f: value=json.load(f)[FLAG]
     assert value['key'] in ['control','treatment']; assert value.get('expKey')
     return device,{'variant':value['key'],'experiment_key':value['expKey']}
    except Exception:
     if attempt==4: raise
     time.sleep(2**attempt)
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   for device,value in pool.map(evaluate,[d for d in starts if d not in assignments]):
    assignments[device]=value
    if len(assignments)%100==0: cache.write_text(json.dumps(assignments,indent=2));print('Evaluated',len(assignments),flush=True)
  cache.write_text(json.dumps(assignments,indent=2))
 assert set(starts)==set(assignments),'Fetch remote assignments first using --evaluate.'
 events=[];stats=defaultdict(Counter);mature=Counter();new_known=set()
 def emit(name,base,t,props,user=None):
  if t>=END:return
  d=base['device_id'];v=assignments[d]['variant']
  e={k:base[k] for k in ['device_id','platform','os_name','os_version','device_model','device_manufacturer','country','language'] if k in base}
  e.update(event_type=name,time=int(t),session_id=base['time'],ip='0.0.0.0',app_version='1.2.0-demo',insert_id=hashlib.sha256(f'{BATCH}/{d}/{name}/{t}'.encode()).hexdigest()[:32])
  e['event_properties']={'demo_data':True,'data_source':'synthetic_experiment_backfill','batch_id':BATCH,'experiment_dataset':'historical_simulation','experiment_mode':'remote','experiment_variant':v,'onboarding_id':'exp_'+base['event_properties']['onboarding_id'],'simulation_model':'fixed_probabilities_v1',**props}
  e['user_properties']={**base.get('user_properties',{}),'demo_data':True,'[Experiment] '+FLAG:v,'experiment_dataset':'historical_simulation'}
  if user:e['user_id']=user
  events.append(e)
 for d,base in sorted(starts.items()):
  v=assignments[d]['variant'];t0=base['time'];s=stats[v];s['exposed']+=1
  rng=random.Random(int(hashlib.sha256(('outcome_v1/'+d).encode()).hexdigest(),16))
  emit('$exposure',base,t0,{'flag_key':FLAG,'variant':v,'experiment_key':assignments[d]['experiment_key']})
  emit('[Experiment Demo] Onboarding Started',base,t0+1,{'flag_key':FLAG})
  verified=rng.random() < (.82 if v=='control' else .88)
  # Completion is nested within required identity checks, independent of old observed outcome.
  complete=verified and rng.random() < ((.68/.82) if v=='control' else (.735/.88))
  duration=int(max(180,rng.lognormvariate(math.log(580 if v=='control' else 460),.26)))
  steps=STEPS if v=='control' else [x for x in STEPS if x not in ['Before You Start','Card Delivery','Account Alerts']]
  last=len(steps)-1 if complete else (steps.index('Identity Document') if not verified else rng.randrange(steps.index('Security PIN'),len(steps)))
  for i,step in enumerate(steps[:last+1]):
   t=t0+2+int(duration*(i+1)/(len(steps)+1))
   emit('[Experiment Demo] Onboarding Step Viewed',base,t,{'step_name':step,'step_index':i+1,'step_count':len(steps)})
  if verified:
   tv=t0+int(duration*.35)*1000
   emit('[Experiment Demo] Verification Completed',base,tv,{'within_24h':tv-t0<=86400000});s['verified_24h']+=1
  if complete:
   u=known.get(d,'btgo_exp_customer_'+d.removeprefix('btgo_device_prospect_'))
   if d not in known:new_known.add(u)
   tc=t0+duration*1000
   emit('[Experiment Demo] Onboarding Completed',base,tc,{'duration_seconds':duration,'within_24h':True,'required_checks_passed':True},u)
   s['completed_24h']+=1;s['duration_sum']+=duration
   if v=='control':
    emit('[Experiment Demo] Optional Setup Completed',base,tc+1000,{'within_7d':True},u);s['optional_setup_7d']+=1
   elif rng.random()<.78:
    ts=tc+int(rng.uniform(.25,6.8)*86400000)
    if ts<END:emit('[Experiment Demo] Optional Setup Completed',base,ts,{'within_7d':ts-t0<=604800000},u);s['optional_setup_7d']+=1
   if rng.random()<.68:
    tt=tc+int(rng.uniform(.05,6.7)*86400000)
    if tt<END:emit('[Experiment Demo] First Transfer Completed',base,tt,{'within_7d':tt-t0<=604800000},u);s['first_transfer_7d']+=1
  if t0+604800000<END:mature[v]+=1
 events.sort(key=lambda e:(e['time'],e['insert_id']))
 (out/'events.jsonl').write_text(''.join(json.dumps(e,separators=(',',':'))+'\n' for e in events))
 manifest={'batch_id':BATCH,'flag_key':FLAG,'experiment_id':'1698518','period':'2026-10-25 through 2026-12-08 UTC','synthetic':True,'no_causal_claim':True,'assignment':'Actual remote 50/50 evaluation using existing anonymous device identities; assignment tracking disabled for historical evaluation requests. expKey preserved from response.','model_assumptions':{'control_completion':.68,'treatment_completion':.735,'control_verified':.82,'treatment_verified':.88,'control_duration_median_seconds':580,'treatment_duration_median_seconds':460},'existing_devices_reused':len(starts),'existing_known_users_available':len(known),'new_simulated_known_users_at_counterfactual_confirmation':len(new_known),'events':len(events),'counts_by_variant':dict(stats),'fully_mature_7d_exposures':dict(mature),'seven_day_censoring':'Late cohorts still have open 7-day windows. Do not treat 7-day rates as final. No outcomes generated after cutoff.','canonical_original_events_modified':0}
 for v in stats:manifest['counts_by_variant'][v]['mean_duration_seconds']=round(stats[v]['duration_sum']/stats[v]['completed_24h'],2)
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2)); print(json.dumps(manifest,indent=2))
 assert len(events)==len({e['insert_id'] for e in events})
 assert all(e['time']<END for e in events)
 assert all(not e.get('user_id') for e in events if e['event_type']=='$exposure')
 assert sum(v['exposed'] for v in stats.values())==1464
 assert all(e['event_type']=='$exposure' or e['event_type'].startswith('[Experiment Demo] ') for e in events)
if __name__=='__main__':main()

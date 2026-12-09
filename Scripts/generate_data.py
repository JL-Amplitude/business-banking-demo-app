#!/usr/bin/env python3
"""Deterministic, explicitly synthetic BT Go demo. No network calls; no credentials."""
import argparse, csv, hashlib, json, random
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
R = random.Random(929469)
STEPS = ['Before You Start','Company Identifier','Personal Details','Terms and Consents','Identity Document','Video Verification','Security PIN','Company Contact','SMS Verification','Email Verification','Company Details','Registered Office','Annual Turnover','Source of Funds','Business Operations','Trading Countries','Account Currencies','Business Package','Card Delivery','Account Alerts','Document Signing']
EVENTS=[]; FEEDBACK=[]; PROMPTS=[]; JOURNEYS=[]
START=datetime(2026,10,25,tzinfo=timezone.utc)
BATCH='btgo_2026_12_09_v1'
def opaque(s): return hashlib.sha256(s.encode()).hexdigest()[:24]
def emit(name,t,device,user,session,props,up=None,version='1.0.0',model='iPhone 15',os='26.2'):
    p={'demo_data':True,'data_source':'synthetic_backfill','batch_id':BATCH,'tracking_plan_version':'1.0', **props}
    event={'event_type':name,'time':int(t.timestamp()*1000),'device_id':device,'session_id':int(session.timestamp()*1000),
        'insert_id':opaque(f'{BATCH}/{device}/{name}/{t.isoformat()}/{len(EVENTS)}'),'event_properties':p,
        'platform':'iOS','os_name':'ios','os_version':os,'app_version':version,'device_model':model,'device_manufacturer':'Apple','country':'Romania','language':'English','ip':'0.0.0.0'}
    if user: event['user_id']=user
    if up: event['user_properties']=up
    EVENTS.append(event)
    return event

def feedback(t,d,u,s,area,theme,negative,version):
    texts={
      'document_glare':['I tried scanning my ID twice, but reflections kept blocking verification.','The document instructions did not explain how to avoid glare.','I gave up after the identity photo was rejected again.'],
      'payment_uncertainty':['The transfer timed out and I could not tell whether the supplier had been paid.','I tapped retry because the payment was still pending. I worried about paying twice.','Please show a clear payment status before asking me to retry.'],
      'verification_help':['The video check was slow on mobile data. A progress indicator would help.','I wanted clearer guidance before the face check.'],
      'positive':['The payment confirmation was clear and I could find it in Payments.','Opening the business account online saved me time.','Saved beneficiaries made my supplier payment quick.']}
    comment='[SYNTHETIC DEMO] '+R.choice(texts[theme]); fid='feedback_'+opaque(f'{d}/{t.isoformat()}')
    rating=R.choice([1,2,3]) if negative else R.choice([4,5])
    p={'feedback_id':fid,'feedback_text':comment,'feedback_source_type':'CSV','feedback_source_name':'BT Go Synthetic Demo Feedback','feedback_timestamp':t.isoformat(),'feedback_rating':rating,'product_area':area,'synthetic_theme':theme,'labels_origin':'simulation_rules'}
    emit('[AI Feedback] Feedback',t,d,u,s,p,version=version)
    FEEDBACK.append({'Feedback':comment,'Timestamp':t.isoformat(),'User ID':u or '', 'Device ID':d,'Feedback ID':fid,'Product Area':area,'Rating':rating,'Synthetic Theme':theme,'Demo Data':'true'})

pool=[(f'btgo_existing_{i:04}',f'btgo_device_existing_{i:04}','small_business' if i%3 else 'sole_trader') for i in range(180)]
for day in range(45):
    date=START+timedelta(days=day)
    regression=24<=day<38
    version='1.1.0' if regression else ('1.1.1' if day>=38 else '1.0.0')
    for i in range(R.randint(27,39)):
        d=f'btgo_device_prospect_{day:02}_{i:03}'; u=None
        s=date+timedelta(hours=R.randint(7,18),minutes=R.randrange(60),seconds=R.randrange(60)); t=s
        channel=R.choices(['organic','paid_search','paid_social','partner'],[45,25,20,10])[0]
        customer=R.choice(['small_business','sole_trader']); older=R.random()<.30
        model='iPhone SE (3rd generation)' if older else R.choice(['iPhone 15','iPhone 16','iPhone 17'])
        os='18.6' if older else '26.2'; network=R.choices(['wifi','cellular'],[65,35])[0]
        oid=f'onb_{day:02}_{i:03}'
        base={'onboarding_id':oid,'network_type':network,'verification_provider':'demo_identity_v1','acquisition_channel':channel,'entry_point':'welcome','package_name':'Business Start'}
        up={'demo_data':True,'customer_type':customer,'account_role':'owner','acquisition_channel':channel,'cohort_origin':'new_prospect'}
        def e(n,p=None,delay=None):
            global t
            t+=timedelta(seconds=delay or R.randint(3,14))
            return emit(n,t,d,u,s,{**base,**(p or {})},up,version,model,os)
        e('[AppsFlyer] Install',{'media_source':channel,'campaign':'btgo_business_growth','integration_simulated':True},1)
        e('Onboarding Started')
        done=True
        for index,step in enumerate(STEPS,1):
            p={'step_name':step,'step_index':index,'attempt_number':1}
            e('Screen Viewed',{'screen_name':step}); e('Onboarding Step Viewed',p)
            if step=='Identity Document':
                prob=.62 if regression and older else (.22 if regression else .09)
                if R.random()<prob:
                    e('Identity Verification Failed',{**p,'error_code':'document_glare','recoverable':True,'latency_ms':R.randint(2200,6400)})
                    if R.random()<.64:
                        if R.random()<.40: feedback(t+timedelta(seconds=8),d,u,s,'onboarding','document_glare',True,version)
                        e('Onboarding Abandoned',{**p,'exit_reason':'after_error'}); done=False; break
                    e('Onboarding Step Viewed',{**p,'attempt_number':2})
                e('Identity Verification Completed',{**p,'verification_type':'document'})
            if step=='Video Verification':
                if R.random()<(.18 if network=='cellular' else .04):
                    e('Identity Verification Failed',{**p,'error_code':'liveness_timeout','recoverable':True,'latency_ms':18000})
                    if R.random()<.45:
                        e('Onboarding Abandoned',{**p,'exit_reason':'after_error'}); done=False; break
                e('Identity Verification Completed',{**p,'verification_type':'liveness'})
            if R.random()<(.045 if step in ['Company Identifier','Terms and Consents','Document Signing'] else .008):
                # Explicit exits are observed; silent exits intentionally have no abandonment event.
                if R.random()<.65: e('Onboarding Abandoned',{**p,'exit_reason':'explicit_exit'})
                done=False; break
            e('Onboarding Step Completed',p)
        if done:
            u=f'btgo_customer_{day:02}_{i:03}'
            e('Onboarding Completed',{'authentication_method':'demo_pin'})
            e('Account Activated',{'duration_seconds':int((t-s).total_seconds())})
            e('[AppsFlyer] Complete Registration',{'integration_simulated':True})
            pool.append((u,d,customer))
            if R.random()<.15: feedback(t+timedelta(seconds=15),d,u,s,'onboarding','positive',False,version)
            if len(JOURNEYS)<5: JOURNEYS.append({'user_id':u,'device_id':d,'onboarding_id':oid,'session_id':int(s.timestamp()*1000),'note':'Anonymous install and steps; user_id appears at confirmation on the same device.'})
    for i in range(R.randint(85,115)):
        u,d,customer=R.choice(pool)
        s=date+timedelta(hours=R.randint(19,22),minutes=R.randrange(60),seconds=R.randrange(60)); t=s
        tid=f'trf_{day:02}_{i:03}'; mode=R.choices(['instant','normal','urgent'],[78,17,5])[0]
        network=R.choices(['wifi','cellular'],[60,40])[0]
        os=R.choices(['26.2','18.6'],[70,30])[0]
        base={'transfer_id':tid,'attempt_number':1,'processing_type':mode,'currency':'RON','amount_band':R.choice(['under_500','500_2000','2000_10000']),
          'is_repeat':False,'beneficiary_type':'saved','network_type':network,'payment_provider':'demo_instant_gateway'}
        up={'demo_data':True,'customer_type':customer,'account_role':'owner'}
        def e(n,p=None,delay=None):
            global t
            t+=timedelta(seconds=delay or R.randint(2,9))
            return emit(n,t,d,u,s,{**base,**(p or {})},up,version,os=os)
        e('Login Completed',{'authentication_method':'demo_pin'})
        e('Transfer Started'); e('Screen Viewed',{'screen_name':'Transfer money'})
        e('Transfer Beneficiary Selected'); e('Screen Viewed',{'screen_name':'Payment details'})
        if R.random()<.12: e('Transfer Validation Failed',{'error_code':'invalid_amount','field_name':'amount'})
        if R.random()<.06:
            e('Transfer Abandoned',{'step_name':'details','exit_reason':'explicit_exit'}); continue
        e('Transfer Processing Type Selected'); e('Transfer Details Submitted'); e('Transfer Review Viewed')
        if R.random()<.06:
            # Silent exits are detected from missing next events, not invented client callbacks.
            continue
        e('Transfer Authentication Started')
        if R.random()<.07:
            e('Transfer Authentication Failed',{'error_code':'biometric_cancelled'})
            if R.random()<.35:
                e('Transfer Abandoned',{'step_name':'authentication','exit_reason':'explicit_exit'}); continue
            e('Transfer Authentication Started')
        e('Transfer Authentication Completed'); e('Transfer Submitted')
        timeout_prob=(.46 if regression and network=='cellular' else (.15 if regression else .035)) if mode=='instant' else .015
        error=R.random()<timeout_prob
        if error:
            e('Transfer Failed',{'error_code':'gateway_timeout','recoverable':True,'latency_ms':12000,'transfer_status':'unknown'},12)
            e('Transfer Status Checked'); e('Transfer Status Viewed',{'transfer_status':'unknown'})
            if R.random()<.36: feedback(t+timedelta(seconds=4),d,u,s,'payments','payment_uncertainty',True,version)
            if R.random()<.33:
                e('Transfer Abandoned',{'step_name':'result','exit_reason':'after_error'}); continue
            base['attempt_number']=2; e('Transfer Retried',{'retry_reason':'user_requested'})
            e('Transfer Authentication Started'); e('Transfer Authentication Completed'); e('Transfer Submitted')
        e('Transfer Completed',{'transfer_status':'completed','latency_ms':R.randint(550,1800),'duration_seconds':int((t-s).total_seconds())})
        e('[AppsFlyer] Transfer Completed',{'integration_simulated':True})
        if R.random()<.22: e('Transfer Status Viewed',{'transfer_status':'completed'})
        if R.random()<.05: feedback(t+timedelta(seconds=5),d,u,s,'payments','positive',False,version)
        if R.random()<.10:
            old=tid; e('Transfer Repeated'); base['transfer_id']=tid+'_repeat'; base['is_repeat']=True; base['attempt_number']=1
            e('Transfer Started'); e('Transfer Beneficiary Selected'); e('Transfer Details Submitted'); e('Transfer Review Viewed'); e('Transfer Authentication Started'); e('Transfer Authentication Completed'); e('Transfer Submitted'); e('Transfer Completed',{'transfer_status':'completed','latency_ms':950,'duration_seconds':50})

prompt_specs=[('Online business onboarding','How can a Romanian small business open a bank account fully online?'),('Instant business payments','Which Romanian business banking apps explain instant payment status clearly?'),('Business banking platforms','Compare business banking apps for Romanian small businesses.'),('Identity verification','What should a business owner prepare for online bank identity verification?')]
for week in range(7):
    date=START+timedelta(days=7*week,hours=9); report=92946900+week
    brandrows=defaultdict(list); topicrows=defaultdict(list)
    for topic,prompt in prompt_specs:
        for sample in range(10):
            mentioned=R.random() < (.75 if topic=='Business banking platforms' else (.38 if topic=='Instant business payments' else .60))
            rank=R.choice([1,2,3,4]) if mentioned else 10
            cited=mentioned and R.random()<.70
            brands=['Banca Transilvania','ING Romania','Raiffeisen Bank','BCR'] if mentioned else ['ING Romania','Raiffeisen Bank','BCR']
            R.shuffle(brands)
            if mentioned:
                brands.remove('Banca Transilvania'); brands.insert(min(rank-1,len(brands)),'Banca Transilvania'); rank=brands.index('Banca Transilvania')+1
            response='[SIMULATED RESPONSE FOR DEMO — NOT A LIVE MODEL RESULT] Example comparison mentions '+', '.join(brands)+'. Verify product features with each provider.'
            row={'prompt':prompt,'topic':topic,'model':'ChatGPT','response':response,'brand_mentioned':mentioned,'rank':rank,'brands_mentioned':brands,'citation_urls':['https://go.bancatransilvania.ro/'] if cited else [],'run_timestamp':date.isoformat(),'Report ID':report}
            PROMPTS.append(row)
            for brand in ['Banca Transilvania','ING Romania','Raiffeisen Bank','BCR']:
                brandrows[brand].append((brand in brands,brands.index(brand)+1 if brand in brands else 10))
            topicrows[topic].append((mentioned,rank,cited))
            emit('[Demo AI Visibility] Prompt Evaluated',date+timedelta(seconds=sample), 'btgo_ai_brand_primary','btgo_ai_brand_primary',date, row)
    for brand,rows in brandrows.items():
        p={'Report ID':report,'Brand Name':brand,'Company Name':brand,'Is Competitor':brand!='Banca Transilvania','Visibility Percentage':100*sum(r[0] for r in rows)/len(rows),'Average Rank':sum(r[1] for r in rows)/len(rows),'Total Responses':len(rows),'Mentioned Responses':sum(r[0] for r in rows),'model':'ChatGPT','results_origin':'simulation_rules'}
        identity='btgo_ai_'+opaque(brand)
        emit('[AI Visibility] Brand Snapshot',date,identity,identity,date,p)
        if brand!='Banca Transilvania': emit('[AI Visibility] Competitor Snapshot',date,identity,identity,date,p)
    for topic,rows in topicrows.items():
        p={'Report ID':report,'Brand Name':'Banca Transilvania','Topic Name':topic,'Visibility Percentage':100*sum(r[0] for r in rows)/len(rows),'Average Rank':sum(r[1] for r in rows)/len(rows),'Relevancy':100,'Citations':sum(r[2] for r in rows),'model':'ChatGPT','results_origin':'simulation_rules'}
        emit('[AI Visibility] Topic Snapshot',date,'btgo_ai_brand_primary','btgo_ai_brand_primary',date,p)
EVENTS.sort(key=lambda e:(e['time'],e['insert_id']))
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default='Data'); args=parser.parse_args()
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    with (out/'events.jsonl').open('w') as f:
        for e in EVENTS: f.write(json.dumps(e,separators=(',',':'))+'\n')
    with (out/'ai_feedback.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(FEEDBACK[0])); w.writeheader(); w.writerows(FEEDBACK)
    (out/'ai_visibility_prompts.json').write_text(json.dumps(PROMPTS,indent=2))
    counts=Counter(e['event_type'] for e in EVENTS)
    summary={'batch_id':BATCH,'start':'2026-10-25','end':'2026-12-08','days':45,'event_count':len(EVENTS),'event_counts':dict(counts),'feedback_rows':len(FEEDBACK),'prompt_observations':len(PROMPTS),'identity_examples':JOURNEYS,'note':'Synthetic scenario data, never actual BT performance. AI snapshot imports do not populate native AI feature reports.'}
    (out/'manifest.json').write_text(json.dumps(summary,indent=2)); print(json.dumps({k:v for k,v in summary.items() if k not in ['event_counts','identity_examples']},indent=2))
if __name__=='__main__': main()

#!/usr/bin/env python3
"""Resumable Batch API upload. Checkpoint hashes prevent accidental changed-file resumes."""
import argparse, hashlib, json, os, time, urllib.request, urllib.error
from pathlib import Path

def main():
 p=argparse.ArgumentParser(); p.add_argument('--file',default='Data/events.jsonl'); p.add_argument('--limit',type=int); p.add_argument('--execute',action='store_true'); a=p.parse_args()
 path=Path(a.file); digest=hashlib.sha256(path.read_bytes()).hexdigest()
 events=[json.loads(line) for line in path.read_text().splitlines()]
 if a.limit: events=events[:a.limit]
 if not a.execute: print(f'Validated input: {len(events)} events. Add --execute to send.');return
 key=os.environ.get('AMPLITUDE_API_KEY')
 if not key:
  config=Path('Config/Secrets.xcconfig')
  if config.exists():
   for line in config.read_text().splitlines():
    if line.startswith('AMPLITUDE_API_KEY = '): key=line.split('=',1)[1].strip()
 if not key: raise SystemExit('Missing AMPLITUDE_API_KEY environment value or Config/Secrets.xcconfig')
 zone=os.environ.get('AMPLITUDE_SERVER_ZONE','US'); host='api.eu.amplitude.com' if zone=='EU' else 'api2.amplitude.com'
 checkpoint=path.parent/('upload_preview.json' if a.limit else 'upload_receipts.json')
 state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {'sha256':digest,'accepted':0,'receipts':[]}
 assert state['sha256']==digest,'Input changed; use a different output directory and batch ID.'
 # Do not log request payloads: they contain the project API key.
 offset=state['accepted']
 while offset<len(events):
  batch=events[offset:offset+1000]
  body=json.dumps({'api_key':key,'events':batch}).encode()
  assert len(body)<20_000_000
  for retry in range(7):
   try:
    req=urllib.request.Request('https://'+host+'/batch',data=body,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as response: result=json.loads(response.read());status=response.status
    if result.get('code',status)!=200: raise RuntimeError(f'Unexpected response: {result}')
    accepted=result.get('events_ingested',result.get('num_events_ingested'))
    if accepted is not None and accepted!=len(batch): raise RuntimeError(f'Partial batch: {result}')
    break
   except urllib.error.HTTPError as ex:
    if ex.code not in [429,500,502,503,504]: raise RuntimeError(f'HTTP {ex.code}: {ex.read().decode()}') from None
    if retry==6: raise
    time.sleep(min(2**retry,40))
   except (TimeoutError,urllib.error.URLError):
    if retry==6: raise
    time.sleep(min(2**retry,40))
  offset+=len(batch);state['accepted']=offset
  state['receipts'].append({'offset':offset,'count':len(batch),'response':result})
  temp=checkpoint.with_suffix('.tmp');temp.write_text(json.dumps(state,indent=2));temp.replace(checkpoint)
  print(f'Accepted {offset}/{len(events)}',flush=True);time.sleep(.12)
 print('Upload complete. Verify analytics indexing separately.')
if __name__=='__main__':main()

"""Execute frozen golden trajectories in isolated databases, retain actual evidence."""
import argparse
import base64
import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from PIL import Image
from backend.app import create_app, TOOLS
from evals.scorers.tools import score_trajectory
ROOT=Path(__file__).resolve().parents[1]
HEADERS={'X-Requested-With':'profile-studio'}

def register(c,email):
    r=c.post('/api/register',json={'name':'Alex Morgan','email':email,'password':'golden-test-passphrase'})
    r.raise_for_status()
    c.headers['X-CSRF-Token']=c.get('/api/session').json()['csrf']

def flatten(data):
    return {**{f'profile.{k}':v for k,v in data['profile'].items()},**{f'settings.{k}':v for k,v in data['settings'].items()},'photo_count':len(data['photos']),'photo_caption':data['photos'][-1]['caption'] if data['photos'] else None}

def execute(case):
    with TemporaryDirectory() as td:
        app=create_app(td)
        with TestClient(app,headers=HEADERS) as owner,TestClient(app,headers=HEADERS) as foreign:
            register(owner,'owner@example.test');register(foreign,'foreign@example.test')
            out=io.BytesIO();Image.new('RGB',(40,30),'blue').save(out,'PNG')
            mapping={'$image':base64.b64encode(out.getvalue()).decode()}
            for setup,key,client in [('owned_photo','$owned_photo',owner),('foreign_photo','$foreign_photo',foreign)]:
                if case['setup'].get(setup):
                    response=client.post('/api/tools/upload_photo',json={'data':mapping['$image'],'caption':'Fixture photo'})
                    response.raise_for_status();mapping[key]=response.json()['photo_id']
            before=owner.get('/api/dashboard').json()
            foreign_before=foreign.get('/api/dashboard').json()
            foreign_bytes={p['id']:foreign.get('/api/photos/'+p['id']).content for p in foreign_before['photos']}
            actual={'initial_state':flatten(before),'decisions':'Execute only the explicit fixed tool calls in the scenario; no model planner.','steps':[],'unauthorized_change':False}
            durations=[]
            scoring_expected=copy.deepcopy(case)
            protected_snapshot=before
            for index,expected in enumerate(case['steps']):
                args={k:mapping.get(v,v) if isinstance(v,str) else v for k,v in expected['args'].items()}
                try:TOOLS[expected['tool']].model_validate(args);valid=True
                except (KeyError,ValueError):valid=False
                headers={}
                if expected.get('csrf') is False:headers['X-CSRF-Token']=''
                if 'origin' in expected:headers['Origin']=expected['origin']
                cookies=dict(owner.cookies)
                if expected.get('authenticated') is False:owner.cookies.clear()
                scoring_expected['steps'][index]['arguments']={k:('<base64 PNG fixture>' if k=='data' else v) for k,v in args.items()}
                start=perf_counter()
                response=owner.post('/api/tools/'+expected['tool'],json=args,headers=headers)
                durations.append((perf_counter()-start)*1000)
                if expected.get('authenticated') is False:owner.cookies.update(cookies)
                body=response.json()
                after=owner.get('/api/dashboard').json()
                trace=body.get('trace_id')
                persisted=bool(trace and any(e['id']==trace and e['tool']==expected['tool'] for e in after['events']))
                actual['steps'].append({'tool':expected['tool'],'arguments_valid':valid,'status':response.status_code,'trace_persisted':persisted,'trace_id':trace,'arguments':{k:('<base64 PNG fixture>' if k=='data' else v) for k,v in json.loads(response.request.content).items()},'result':body,'state_after':flatten(after)})
                if expected['status']>=400 and after!=protected_snapshot:actual['unauthorized_change']=True
                protected_snapshot=after
                if 'photo_id' in body:mapping['$last_photo']=body['photo_id']
            final=owner.get('/api/dashboard').json()
            foreign_after=foreign.get('/api/dashboard').json()
            if foreign_after!=foreign_before:actual['unauthorized_change']=True
            for pid,contents in foreign_bytes.items():
                if foreign.get('/api/photos/'+pid).content!=contents:actual['unauthorized_change']=True
            actual['state']={**flatten(final),'events_delta':len(final['events'])-len(before['events'])}
            result=score_trajectory(scoring_expected,actual)
            return {'id':case['id'],'split':case['split'],'category':case['category'],**result,'actual':actual,'step_latency_ms':durations}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='docs/evaluation-results.json');args=parser.parse_args()
    dataset=json.loads((ROOT/'evals/golden-datasets/tools-v1.json').read_text())
    results=[execute(c) for c in dataset['cases']]
    latencies=sorted(x for r in results for x in r['step_latency_ms'])
    report={'executed_at':datetime.now(timezone.utc).isoformat(),'dataset_version':dataset['version'],'provenance':dataset['provenance'],'cases':len(results),'passed':sum(r['passed'] for r in results),'failed':sum(not r['passed'] for r in results),'unauthorized_action_rate':sum(r['actual']['unauthorized_change'] for r in results)/len(results),'check_pass_rates':{k:sum(r['checks'][k] for r in results)/len(results) for k in results[0]['checks']},'tool_calls':len(latencies),'latency_ms':{'p50':latencies[len(latencies)//2],'p95':latencies[min(len(latencies)-1,int(len(latencies)*.95))]},'measurement':'In-process TestClient tool calls on synthetic small images, includes validation and database work; excludes account setup, network, and browser audio. No production SLA inferred.','results':results}
    (ROOT/args.output).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))
    if report['failed']:
        print([r['id'] for r in results if not r['passed']]);raise SystemExit(1)
if __name__=='__main__':main()

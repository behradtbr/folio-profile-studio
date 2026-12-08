"""Bounded network smoke benchmark, not a capacity/SLA claim."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
from pathlib import Path
from time import perf_counter
import uuid
import httpx

parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8765');args=parser.parse_args()
with httpx.Client(base_url=args.url,headers={'X-Requested-With':'profile-studio'},timeout=15) as client:
    r=client.post('/api/register',json={'name':'Benchmark account','email':f'bench-{uuid.uuid4().hex}@example.test','password':'benchmark-test-passphrase'});r.raise_for_status()
    token=client.cookies.get('folio_session')
# Each worker uses its own connection pool, same account/session. No writes or LLM calls.
def worker(n):
    values=[]
    with httpx.Client(base_url=args.url,cookies={'folio_session':token},timeout=15) as client:
        for _ in range(n):
            start=perf_counter();r=client.get('/api/dashboard');duration=(perf_counter()-start)*1000
            values.append({'ms':duration,'status':r.status_code})
    return values
results=[]
for concurrency in [1,8]:
    start=perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        values=[x for group in pool.map(worker,[25]*concurrency) for x in group]
    elapsed=perf_counter()-start;times=sorted(x['ms'] for x in values)
    results.append({'concurrency':concurrency,'requests':len(values),'failures':sum(x['status']!=200 for x in values),'p50_ms':times[len(times)//2],'p95_ms':times[int(len(times)*.95)],'max_ms':times[-1],'elapsed_seconds':elapsed,'requests_per_second':len(values)/elapsed})
report={'executed_at':datetime.now(timezone.utc).isoformat(),'workload':'Loopback HTTP dashboard reads, one synthetic empty-profile account; fresh client per worker, 25 reads each. Includes client initialization in wall throughput. No media decoding, writes, proxy, WAN or production capacity claim.','results':results}
Path('docs/benchmark-results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if any(r['failures'] for r in results):raise SystemExit(1)

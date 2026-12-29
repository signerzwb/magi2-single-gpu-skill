"""Read-only observer for an isolated, local ComfyUI test. Start before running one job."""
import argparse,csv,datetime,json,subprocess,time,os,sys
from pathlib import Path
import psutil
from probe import fetch

def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def metrics(disk):
    line=subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.used,utilization.gpu,power.draw,temperature.gpu','--format=csv,noheader,nounits'],text=True,timeout=10).strip()
    def number(x):
        try:return float(x)
        except ValueError:return None
    v,u,w,t=map(number,line.split(','))
    dev=psutil.disk_io_counters(perdisk=True).get(disk) if disk else None
    return [now(),v,u,w,t,round(psutil.virtual_memory().available/2**30,2),dev.read_bytes if dev else None,dev.write_bytes if dev else None]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',type=int,required=True)
    p.add_argument('--out',type=Path,required=True,help='New directory for one observation')
    p.add_argument('--disk',help='e.g. PhysicalDrive1, nvme0n1. Omit for GPU/RAM only')
    p.add_argument('--interval',type=int,default=5,choices=range(2,61))
    p.add_argument('--timeout-min',type=int,default=240)
    args=p.parse_args()
    if args.disk and args.disk not in psutil.disk_io_counters(perdisk=True):
        p.error('Choose a disk from '+str(list(psutil.disk_io_counters(perdisk=True))))
    out=args.out
    queue=fetch(args.port,'/queue')
    if queue['queue_pending'] or queue['queue_running']:p.error('Start before a job, using a dedicated idle server.')
    before=set(fetch(args.port,'/history?max_items=4'))
    job=None;started=time.monotonic()
    baseline=metrics(args.disk)
    out.mkdir(parents=True,exist_ok=False)
    frames=[];end=None;status='unobserved';fail=0
    print('Listening on loopback. Sampling starts when one job appears. No jobs submitted.',flush=True)
    with (out/'telemetry.csv').open('x',newline='',encoding='utf-8') as f:
        wr=csv.writer(f)
        wr.writerow(['time','board_MiB','GPU_pct','power_W','temp_C','available_RAM_GiB','disk_read_bytes','disk_write_bytes'])
        wr.writerow(baseline)
        while time.monotonic()-started<args.timeout_min*60:
            try:
                q=fetch(args.port,'/queue')
                hist=fetch(args.port,'/history/'+job) if job else fetch(args.port,'/history?max_items=4')
                fail=0
            except Exception as e:
                fail+=1
                print(now(),type(e).__name__,flush=True)
                if fail>=6:status='connection_lost';break
                time.sleep(5);continue
            ids={x[1] for x in q['queue_running']+q['queue_pending']} | (set(hist)-before)
            if len(ids)>1 or (job and ids and ids!={job}):status='ambiguous';break
            if not job and ids:
                job=next(iter(ids))
                print(now(),'job observed',flush=True)
            if job:
                rec=metrics(args.disk)
                wr.writerow(rec);f.flush();frames.append(rec)
                if job in hist:
                    end=hist[job]['status']
                    status=end.get('status_str','unknown')
                    break
            elif time.monotonic()-started>900:
                print('No job observed within 15 minutes.',flush=True);break
            time.sleep(args.interval if job else 2)
    def vals(i):return [x[i] for x in frames if x[i] is not None]
    times={n:d.get('timestamp') for n,d in end.get('messages',[]) if isinstance(d,dict)} if end else {}
    elapsed=None
    if times.get('execution_success') and times.get('execution_start'):
        elapsed=(times['execution_success']-times['execution_start'])/1000.
    result={'status':status,'complete':bool(end and end.get('completed') and status=='success'),'prompt_id':job,'server_seconds':elapsed,
            'observation_start':baseline[0],'last_sample':frames[-1][0] if frames else None,'samples':len(frames),'nominal_period_s':args.interval,
            'board_baseline_MiB':baseline[1],'board_peak_MiB':max(vals(1),default=None),'board_peak_C':max(vals(4),default=None),
            'min_available_RAM_GiB':min(vals(5),default=None),'disk':args.disk}
    for key,i in [('read',6),('write',7)]:
        v=vals(i)
        result['system_disk_'+key+'_GB']=round((v[-1]-v[0])/1e9,2) if len(v)>1 else None
    print(json.dumps(result,ensure_ascii=False),flush=True)
    (out/'observation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    if not result['complete']:sys.exit(2)
if __name__=='__main__':main()

"""MAGI-2 INT4 weight planner and offline integrity checker. Python 3.10+, standard library."""
import http.client
import argparse,concurrent.futures,hashlib,json,os,shutil,sys,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[1]
def select(mode):
    modes={'t2v':('base',),'i2v':('base','i2v'),'r2v':('base','i2v','r2v')}
    rows=json.loads((ROOT/'references/weights.json').read_bytes())
    return [r for r in rows if r['task'] in modes[mode]]
def digest(path,row):
    h=hashlib.sha256() if len(row['hash'])==64 else hashlib.sha1(b'blob '+str(row['bytes']).encode()+b'\0')
    with path.open('rb') as f:
        for buf in iter(lambda:f.read(4<<20),b''): h.update(buf)
    return h.hexdigest()
def inspect(path,row,deep=False):
    if not path.is_file(): return 'missing'
    if path.stat().st_size!=row['bytes']: return 'size-error'
    if deep and digest(path,row)!=row['hash']:return 'hash-error'
    return 'ok'
def target(base,row):
    t=Path(row['target'])
    if t.is_absolute() or t.drive or '..' in t.parts:raise ValueError(t)
    return base/t
def volume_requirements(base,errors):
    buckets={}
    for _,row in errors:
        dest=target(base,row)
        partial=dest.with_name(dest.name+'.part')
        done=partial.stat().st_size if partial.is_file() and partial.stat().st_size<=row['bytes'] else 0
        volpath=next(a for a in dest.parents if a.exists()).resolve()
        bucket=buckets.setdefault(volpath.stat().st_dev,[volpath,0,shutil.disk_usage(volpath).free])
        bucket[1]+=row['bytes']-done
    return list(buckets.values())
def summary(base,mode,deep=False,verbose=False):
    rows=select(mode)
    needed=0
    errors=[]
    for r in rows:
        t=target(base,r)
        status=inspect(t,r,deep)
        if status!='ok':
            partial=t.with_name(t.name+'.part')
            done=partial.stat().st_size if partial.is_file() and partial.stat().st_size<=r['bytes'] else 0
            needed+=r['bytes']-done
            errors.append((status,r))
            if verbose: print(status,r['target'],f"{done/1e9:.2f}/{r['bytes']/1e9:.2f} GB",flush=True)
    loc=next(s for s in (base,*base.parents) if s.exists())
    free=shutil.disk_usage(loc).free
    print(f"{mode}  {len(rows)-len(errors)}/{len(rows)}  total {sum(r['bytes'] for r in rows)/1e9:.3f} GB  remaining {needed/1e9:.3f} GB  free {free/2**30:.1f} GiB  verify={'hash' if deep else 'size only'}")
    for location,volume_need,volume_free in volume_requirements(base,errors):
        print(f"Target {location}: need {volume_need/2**30:.2f} GiB, free {volume_free/2**30:.2f} GiB before reserve")
    return errors,needed,free
def fetch(base,row,host,reserve_gib=25):
    t=target(base,row)
    t.parent.mkdir(exist_ok=True,parents=True)
    if t.exists() or t.is_symlink(): raise FileExistsError(t)
    tmp=t.with_name(t.name+'.part')
    if tmp.is_symlink():raise ValueError(tmp)
    size=row['bytes']
    for i in range(8):
        offset=tmp.stat().st_size if tmp.is_file() else 0
        if offset==size:break
        if offset>size:raise RuntimeError('oversized partial '+str(tmp))
        url='https://'+host+'/'+row['repo']+'/resolve/'+row['revision']+'/'+quote(row['file'])
        if size>1000000 and host=='hf-mirror.com' and i%2: url='https://'+host+'/'+row['repo']+'/resolve/main/'+quote(row['file'])
        req=urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'magi2-skill/1.0'})
        if offset or size>1000000:req.add_header('Range',f'bytes={offset}-{size-1}')
        try:
            with urllib.request.urlopen(req,timeout=90) as resp:
                if not resp.url.startswith('https://'):raise RuntimeError('unexpected transport')
                if resp.status==206:
                    if resp.headers.get('Content-Range')!=f'bytes {offset}-{size-1}/{size}':raise RuntimeError('invalid range')
                elif resp.status!=200 or offset:raise RuntimeError('no resume support')
                with tmp.open('ab' if tmp.is_file() else 'xb') as f:
                    for b in iter(lambda:resp.read(1<<20),b''):
                        if f.tell()+len(b)>size: raise RuntimeError('oversized response')
                        if f.tell()%(128<<20)<len(b) and shutil.disk_usage(t.parent).free<max(5,reserve_gib)*2**30:
                            raise RuntimeError('disk reserve reached')
                        f.write(b)
        except (urllib.error.URLError,TimeoutError,ConnectionError,http.client.IncompleteRead) as err:
            print(row['target'],type(err).__name__,getattr(err,'code',''),i+1,flush=True)
            if i<7:time.sleep(min(2**i,30))
    if inspect(tmp,row,True)!='ok':raise RuntimeError('Check failed, retained partial: '+str(tmp))
    if t.exists(): raise FileExistsError(t)
    tmp.rename(t)
    print('verified',row['target'],flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['plan','check','fetch'])
    p.add_argument('--dir',required=True,type=Path,help='ComfyUI/models/magi2')
    p.add_argument('--mode',choices=['t2v','i2v','r2v'],default='t2v')
    p.add_argument('--host',choices=['huggingface.co','hf-mirror.com'],default='huggingface.co')
    p.add_argument('--jobs',type=int,choices=range(1,9),default=3)
    p.add_argument('--deep',action='store_true')
    p.add_argument('--noncommercial',action='store_true')
    p.add_argument('--reserve-gib',type=int,default=25)
    a=p.parse_args()
    b=a.dir.resolve()
    errors,need,free=summary(b,a.mode,a.deep,a.action=='check')
    if a.action=='plan':return
    if a.action=='check':sys.exit(1 if errors else 0)
    if not a.noncommercial: p.error('Review MAGI license §III. This downloader supports personal noncommercial use only.')
    if any(status!='missing' for status,r in errors):p.error('Check size/hash errors first; existing files are not replaced.')
    if not errors:return
    for location,volume_need,volume_free in volume_requirements(b,errors):
        if volume_free<volume_need+max(5,a.reserve_gib)*2**30:p.error('insufficient disk space, including reserve: '+str(location))
    b.mkdir(exist_ok=True,parents=True)
    lock=b/'.magi2-skill-download.lock'
    with lock.open('x') as f:f.write(str(os.getpid()))
    try:
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            jobs=[pool.submit(fetch,b,r,a.host,a.reserve_gib) for _,r in errors]
            for j in concurrent.futures.as_completed(jobs):j.result()
    finally:lock.unlink(missing_ok=True)
    if summary(b,a.mode)[0]:sys.exit(1)
if __name__=='__main__': main()

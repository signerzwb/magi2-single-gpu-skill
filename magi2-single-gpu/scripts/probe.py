"""Non-mutating local preflight or MP4 verification. No prompt submission."""
import argparse,json,os,sys,subprocess,time,hashlib,platform,shutil,importlib.metadata as md,urllib.request
from pathlib import Path
from weights import summary
from scene import gpuinfo,verify_node
def fetch(port,path):
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open('http://127.0.0.1:'+str(int(port))+path,timeout=20) as r:return json.load(r)
def queue(port):
    q=fetch(port,'/queue')
    return {k:len(q[k]) for k in ['queue_running','queue_pending']}
def probe_file(file):
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_frames,channels,sample_rate,duration:format=size,duration','-of','json',str(file)]))
    subprocess.run(['ffmpeg','-v','error','-xerror','-nostdin','-i',str(file),'-map','0:v:0','-map','0:a:0?','-f','null','-'],check=True)
    meta['sha256']=hashlib.sha256(file.read_bytes()).hexdigest()
    v=[s for s in meta['streams'] if s['codec_type']=='video']
    a=[s for s in meta['streams'] if s['codec_type']=='audio']
    if not v or not a:raise ValueError('Expected both audio and video')
    meta['track_length_gap_seconds']=abs(float(v[0]['duration'])-float(a[0]['duration'])) if all('duration' in s for s in (a[0],v[0])) else None
    return meta
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--comfy',type=Path)
    p.add_argument('--port',type=int)
    p.add_argument('--mode',choices=['t2v','i2v','r2v'],default='t2v')
    p.add_argument('--clip',type=Path)
    a=p.parse_args()
    if a.clip:
        print(json.dumps(probe_file(a.clip),indent=2));return
    blockers=[]
    print(platform.platform(),'Python',platform.python_version())
    for name in ('torch','torchvision','transformers','gguf','safetensors','tokenizers','huggingface-hub'):
        try:print(name,md.version(name))
        except md.PackageNotFoundError:blockers.append('missing '+name)
    try:
        gpu=gpuinfo();print(gpu)
        if gpu['freeMiB']<8192 or gpu['utilPct']>=50:blockers.append('GPU occupied or low free memory')
    except (OSError,ValueError,subprocess.SubprocessError):blockers.append('Check nvidia-smi and NVIDIA driver')
    try:
        import psutil
        r=psutil.virtual_memory()
        print('RAM total/free GiB',round(r.total/2**30,1),round(r.available/2**30,1))
    except ImportError:print('No psutil in current environment')
    if a.comfy:
        root=a.comfy.resolve()
        print('wrapper',verify_node(root))
        if summary(root/'models/magi2',a.mode)[0]:blockers.append('incomplete weight directory')
    if a.port:
        q=queue(a.port);print('queue',q)
        if any(q.values()):blockers.append('queue busy')
        types=fetch(a.port,'/object_info')
        need=['MAGI2BlockSwap','MAGI2ModelLoader','MAGI2Sampler','MAGI2TextEncode','MAGI2Decode','CreateVideo','SaveVideo']
        if a.mode!='t2v':need+=['LoadImage']
        if a.mode=='i2v':need+=['MAGI2EncodeFrame']
        if a.mode=='r2v':need+=['MAGI2ReferenceImage','MAGI2EncodeReferences']
        blockers.extend(k+' not registered' for k in need if k not in types)
        if 'MAGI2ModelLoader' in types:
            print('loader',str(types['MAGI2ModelLoader']['input']['required']['model'])[:250])
    if blockers:print('Review:',blockers);sys.exit(2)
    print('Checks passed for supplied inputs only. Complete render not tested by this check.')
if __name__=='__main__': main()

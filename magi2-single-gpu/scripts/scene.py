"""Prepare one offline MAGI-2 ComfyUI experiment. No cloud API."""
import argparse,datetime,hashlib,json,shutil,sys,re,subprocess,time,os
from pathlib import Path
from weights import ROOT,summary
PIN='d175746d8b1dec6df2771ec699d4556c76f9d61e'
def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def save(path,obj,exclusive=False):
    if exclusive:
        with path.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2,ensure_ascii=False)
    else:
        t=path.with_name(path.name+'.tmp')
        t.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
        t.replace(path)
def node_path(comfy):
    return comfy/'custom_nodes'/'ComfyUI-MAGI2Wrapper'
def verify_node(comfy):
    node=node_path(comfy)
    for name,val in json.loads((ROOT/'references/wrapper.json').read_bytes()).items():
        f=node/name
        if not f.is_file() or hashlib.sha256(f.read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=val:
            raise SystemExit(f'Check wrapper version {PIN}, mismatch {name}')
    return node
def build(comfy,case,mode,text,seed,img=None,portrait=False,small=False,low=False,streaming=False):
    node=verify_node(comfy)
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',case):raise ValueError('Use a short ASCII case ID')
    if not text.strip():raise ValueError('Missing prompt')
    if mode=='r2v' and 'ref_1' not in text:raise ValueError('R2V needs ref_1 in prompt')
    if bool(img)!=(mode!='t2v'):raise ValueError('I2V/R2V require one local image, T2V none')
    if not 0<=seed<2**63:raise ValueError('Invalid seed')
    g=json.loads((node/'examples/api'/('MAGI-2_INT4-ConvRot_480p_'+mode.upper()+'_api.json')).read_bytes())
    g['3']['inputs']['prompt']=text.strip()
    w,h=(640,352) if small else (848,480)
    if portrait:w,h=h,w
    g['4']['inputs'].update(width=w,height=h,seconds=5.0,fps=12.5,steps=16,seed=seed)
    if streaming and low:raise ValueError('Choose either --low or --streaming')
    if streaming:g['1']['inputs'].update(experts_per_batch=16,token_chunk=512,ram_cache_gb=0,vram_cache_gb=0)
    if low:g['1']['inputs'].update(experts_per_batch=8,token_chunk=256,ram_cache_gb=0,vram_cache_gb=0)
    if mode=='r2v':
        del g['9']
        del g['10']['inputs']['image_2']
    if mode=='i2v':g['9']['inputs'].update(width=w,height=h)
    if img:
        if img.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):raise ValueError('Use PNG, JPEG or WebP')
        name='magi2_'+hashlib.sha256(img.read_bytes()).hexdigest()[:24]+img.suffix.lower()
        g['8']['inputs']['image']=name
    g['7']['inputs']['filename_prefix']='video/MAGI-2/'+case
    return g
def gpuinfo():
    r=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.free,memory.total,utilization.gpu','--format=csv,noheader,nounits','-i','0'],text=True,timeout=15).strip().split(',')
    return dict(name=r[0],freeMiB=int(r[1]),totalMiB=int(r[2]),utilPct=int(r[3]))
def ui(comfy,mode,g):
    p=node_path(comfy)/'examples'/('MAGI-2_INT4-ConvRot_480p_'+mode.upper()+'.json')
    d=json.loads(p.read_bytes())
    if mode=='r2v':
        d['nodes']=[x for x in d['nodes'] if x['id']!=9]
        d['links']=[x for x in d['links'] if x[1]!=9]
    nodes={x['id']:x for x in d['nodes']}
    for x in nodes.values():
        if x['type']=='MarkdownNote':
            x['widgets_values']=['**MAGI-2 · INT4 ConvRot · '+mode.upper()+'**\n\nAI 生成测试 / 非商用。检查显存和磁盘后运行一次。首次编译可能较慢。\n\n'+{'t2v':'文生视频，不需要图片。','i2v':'首帧模式。检查图像方向。','r2v':'单张参考图。用 ref_1 指代图中对象，首帧可以变化。'}[mode]]
        else:
            assert g[str(x['id'])]['class_type']==x['type']
    if mode!='t2v':
        nodes[8]['widgets_values'][0]=g['8']['inputs']['image']
    if mode=='r2v':
        for inp in nodes[10]['inputs']:
            if inp.get('name')=='image_2':inp['link']=None
    if mode=='i2v':nodes[9]['widgets_values'][1:3]=[g['4']['inputs'][k] for k in ('width','height')]
    nodes[1]['widgets_values']=[g['1']['inputs'][k] for k in ('experts_per_batch','token_chunk','prefetch','fast_grouped_mm','ram_cache_gb','vram_cache_gb')]
    nodes[3]['widgets_values'][1]=g['3']['inputs']['prompt']
    nodes[4]['widgets_values']=[g['4']['inputs'][k] for k in ('width','height','seconds','fps','steps','seed')]+['fixed']
    nodes[7]['widgets_values'][0]=g['7']['inputs']['filename_prefix']
    for i,a,outidx,b,inidx,typ in d['links']:
        assert a in nodes and b in nodes and nodes[b]['inputs'][inidx]['link']==i
        assert i in nodes[a]['outputs'][outidx]['links']
        assert g[str(b)]['inputs'][nodes[b]['inputs'][inidx]['name']]==[str(a),outidx]
    return d
def prepare(comfy,out,mode,text,seed,img=None,portrait=False,small=False,low=False,streaming=False):
    g=build(comfy,out.name,mode,text,seed,img,portrait,small,low,streaming)
    workflow=ui(comfy,mode,g)
    out.mkdir(exist_ok=True,parents=True)
    for name,obj in [('graph.json',g),('drag-into-comfy.json',workflow)]:
        f=out/name
        if f.exists() and obj!=json.loads(f.read_bytes()):raise SystemExit('Inputs changed; use a new case directory.')
        if not f.exists():save(f,obj,True)
    if img:
        f=comfy/'input'/g['8']['inputs']['image']
        if not f.exists():
            with f.open('xb') as w,img.open('rb') as r:shutil.copyfileobj(r,w)
        if hashlib.sha256(f.read_bytes()).digest()!=hashlib.sha256(img.read_bytes()).digest():raise RuntimeError('image differs')
    print(out/'drag-into-comfy.json')
    return g
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--comfy',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True,help='one directory per case; ASCII slug')
    p.add_argument('--mode',choices=['t2v','i2v','r2v'],default='t2v')
    p.add_argument('--prompt-file',type=Path,required=True)
    p.add_argument('--image',type=Path)
    p.add_argument('--seed',type=int,default=16431)
    for opt in ['portrait','small','low','streaming']:p.add_argument('--'+opt,action='store_true')
    a=p.parse_args()
    prepare(a.comfy.resolve(),a.out.resolve(),a.mode,a.prompt_file.read_text(encoding='utf-8-sig'),a.seed,a.image,a.portrait,a.small,a.low,a.streaming)
if __name__=='__main__':main()

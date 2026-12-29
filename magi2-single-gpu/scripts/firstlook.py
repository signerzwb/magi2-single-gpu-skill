"""本机只读概览。Python 3.10+ 标准库。不会联网、操作队列、载入推理引擎或下载文件。"""
from pathlib import Path
import argparse,shutil,subprocess,os,sys,platform
import weights

def gib(x):return f"{x/(1<<30):.1f} GiB"
def ram():
    if sys.platform=='win32':
        import ctypes as c
        class PhysicalMemory(c.Structure):
            _fields_=[('length',c.c_uint32),('load',c.c_uint32)]+[(k,c.c_uint64) for k in 'abcdefg']
        x=PhysicalMemory();x.length=c.sizeof(x)
        if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(x)):raise OSError()
        return x.a,x.b
    m={line.split(':')[0]:int(line.split()[1])<<10 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith(('MemTotal:','MemAvailable:'))}
    return m['MemTotal'],m['MemAvailable']
def show(dest):
    print(f'只读概览    {platform.system()} / Python {platform.python_version()}')
    try:
        a,b=ram();print('物理内存',gib(a),'  可用',gib(b))
    except Exception:print('物理内存未读取，请查看系统信息。')
    try:
        exe=shutil.which('nvidia-smi')
        if not exe:raise FileNotFoundError()
        rows=subprocess.check_output([exe,'--query-gpu=index,name,memory.total,memory.free,utilization.gpu','--format=csv,noheader,nounits'],timeout=10,text=True)
        for row in rows.splitlines():
            i,name,total,free,util=[s.strip() for s in row.split(',')]
            print(f'卡 {i}   {name}   总量 {total} MiB   空闲 {free} MiB   当前使用率 {util}%')
    except Exception:print('无法确认 NVIDIA 显卡状态。')
    root=dest.resolve()
    if root.exists() and not root.is_dir():raise SystemExit('目标要用 ComfyUI 的 models/magi2 目录。')
    print('权重目标',root)
    for mode,label in [('t2v','文字出片'),('i2v','首帧出片'),('r2v','参考图出片')]:
        rows=weights.select(mode)
        miss=[('缺少或大小不符',r) for r in rows if weights.inspect(weights.target(root,r),r)!='ok']
        total=sum(r['bytes'] for r in rows)
        print(f'\n{label} ({mode})    总计 {total/1e9:.2f} GB    {len(rows)-len(miss)}/{len(rows)} 个文件长度吻合')
        if not miss:print('下一步请校验哈希。');continue
        for path,need,free in weights.volume_requirements(root,miss):
            print(' ',path,'可用',gib(free),'预计需补',gib(need),'另留 25 GiB 后', '余额不足' if need+25*(1<<30)>free else '空间够本项')
    print('\n三行分别是完整方案，切勿相加。仅核对长度，未做哈希校验；断点文件按已有长度扣除。')
    print('另需预留运行环境、系统及临时文件空间。未检查实时队列、CUDA 兼容性或授权范围。')
    print('有空余显存不代表可以开跑。请先确认队列空闲、没有其他任务且符合非商业使用范围。')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir',required=True,type=Path,help='本地 ComfyUI/models/magi2 路径，不会创建')
    show(p.parse_args().dir)

# 从空目录到第一条样片

适用于已有可用 NVIDIA 版 ComfyUI 的本地电脑。没有安装的用户先看 [ComfyUI 手动安装](https://docs.comfy.org/installation/manual_install)，用独立目录和虚拟环境。先测试 PyTorch 能看见 CUDA。本文脚本从本技能根目录执行。Windows 使用 PowerShell，下文的变量改成实际路径。不要把示例路径当成已有安装。

## 1　选版本、算硬盘

| 目标 | 命令中的模式 | 锁定的文件总量，十进制 GB | 需要的输入 |
|---|---|---:|---|
| 文生视频 | t2v | 262.63 | 提示词 |
| 固定首帧 | i2v | 265.45 | 一张开场图，另需 Wan2.2 VAE |
| 参考图 | r2v | 267.61 | 一张图，另需 Wan2.2 VAE 和 Qwen 视觉模块 |

后两行是包含前一行的总量。分片请留在本地高速 SSD。程序默认给目标卷另留 25 GiB，系统盘和共享盘应按业务需要提高。完整下载器按模式和实际已有文件算空间，缓存、操作系统与额外环境另计。16 步要多次读取权重，整段可能读数 TB。优先考虑硬盘的持续读速和可用内存。模型放硬盘不等于每个 token 都读取全部参数。USB 盘适合归档，实际读速应单测。

使用 [Sand AI 正式版](https://huggingface.co/sand-ai/MAGI-2) 的 [mesmertech INT4 ConvRot](https://huggingface.co/mesmertech/MAGI-2-INT4-ConvRot)，不是 Preview。上游是 482B 总参数、每个 token 激活约 27B 的音视频模型。量化主权重仍约 244.85 GB。不能把第三方开发者的 4090 NVFP4 或 W4A8 记录当成本机 INT4 数据。见 [作者测试条件](https://github.com/mesmerlord/ComfyUI-MAGI2Wrapper/blob/d175746d8b1dec6df2771ec699d4556c76f9d61e/BENCHMARKS.md)。

## 2　隔离安装

节点上游要求 Ampere 或更新架构、CUDA PyTorch 2.8+，以及支持 CreateVideo 和 SaveVideo 的 ComfyUI。Windows 全程需实机复验。只有 CPU、显卡显存不足或 GPU 忙时，先检查，不排队。

如果现有 ComfyUI 同时做其他任务，优先复制一套无其他自定义节点的代码和独立 Python 环境。以下示例仅在新环境内执行。不要在启动器的共享 venv 内直接升级依赖。本文对照环境是 Windows、Python 3.12、ComfyUI 0.48.0（4db96197265414a9a06f6e80221203b706bd8edc）、torch 2.9.1+cu130、torchvision 0.24.1+cu130。选择与自己的驱动匹配的 [PyTorch 安装组合](https://pytorch.org/get-started/locally/)，不直接照抄 CUDA 版本。先验证基础 ComfyUI。

```powershell
$C = 'X:\实验室\ComfyUI'
$Py = 'X:\实验室\venv\Scripts\python.exe'
$M = Join-Path $C 'models\magi2'
$N = Join-Path $C 'custom_nodes\ComfyUI-MAGI2Wrapper'
& $Py -s -c "import torch; print(torch.__version__,torch.cuda.is_available())"
& $Py -s scripts\weights.py plan --dir $M --mode r2v
git clone https://github.com/mesmerlord/ComfyUI-MAGI2Wrapper.git $N
git -C $N checkout --detach d175746d8b1dec6df2771ec699d4556c76f9d61e
& $Py -s -m pip install -r "$N\requirements.txt" "transformers==5.17.0" "gguf==0.19.0"
& $Py -s -m pip check
& $Py -s -c "from transformers import Qwen3_5TextModel,Qwen3_5Config; import gguf,safetensors"
```

若 git 拉取失败，可从 [固定版压缩包](https://github.com/mesmerlord/ComfyUI-MAGI2Wrapper/archive/d175746d8b1dec6df2771ec699d4556c76f9d61e.zip) 解压到 $N，确保 $N 直接包含 nodes.py。权重清单对照此版本，其他版本请重新核对。安装器未检测到现有 Python 时，先确认自己选的是启动 ComfyUI 的解释器。

## 3　下载和校验

先读 [许可全文](https://github.com/SandAI-org/MAGI-2/blob/main/LICENSE) 和附录，核对个人、非商业用途。商业活动、带推广或收益目的的评测、营利机构内部验证等需事先获得单独书面许可。只有确认符合时才使用下面的非商用选项。其他组件也有各自使用条件。

```powershell
& $Py -s scripts\weights.py fetch --dir $M --mode r2v --noncommercial --jobs 3
& $Py -s scripts\weights.py check --dir $M --mode r2v --deep
```

只做文生就把两处模式都改成 t2v。使用 Hugging Face 固定提交。线路受限且认可镜像时可以给 fetch 增加 `--host hf-mirror.com`。仅镜像大文件在连接异常时也尝试 main 路径，最终必须与固定版本的校验值一致。独立清单在 weights.json，按字节数、LFS SHA-256 和普通 Git blob ID 校验。下载中断时先看原下载进程，再复用同一命令与目录。异常关机留下 .magi2-skill-download.lock，只在确认进程已结束且没有其他写入后移开。校验失败先将有问题的单个文件移出，再补对应文件。不要把 .part 强行改名。

也可使用上游 download.py，两种下载方式选一种。上游参数必须显式写 `--format int4 --text-encoder q4_k_m`，先加 `--dry-run`。需要参考模式再加 `--r2v`。上游版本更新后，可能与本清单文件不同。不要因同名就认为两份相同。Qwen3.5-27B 的 Q4_K_M 单文件、分词器、视觉模块分别核对，其他尺寸的 Qwen 不能直接替代。Wan2.2_VAE.pth 用对应原文件，不能给不同格式的文件改后缀。音频权重按清单落盘为 ear_vae.pyt。

## 4　打开本地界面

本轮 Windows 3090 参考图预检在单独的 PowerShell 会话中设置了 $env:TORCH_CUDNN_V8_API_DISABLED = '1' 后完成。该选项仅影响此窗口随后启动的进程。没有做完不设该变量的同条件对照，不能断定这一项必需或一定更快。Qwen 的视觉卷积可能数分钟没有进度更新，先核对进程活动和日志，避免重复提交。

在一个新终端定义好 $C 与 $Py，保证端口空闲，按各自环境替换。

```powershell
Set-Location -LiteralPath $C
$env:HF_HUB_OFFLINE = '1'
& $Py -s main.py --listen 127.0.0.1 --port 18293 --disable-all-custom-nodes --whitelist-custom-nodes ComfyUI-MAGI2Wrapper --disable-xformers --offline --disable-cuda-malloc --disable-dynamic-vram --disable-pinned-memory --preview-method none
```

回到技能目录，在另一终端检查。无需把服务暴露到公网。

```powershell
& $Py -s scripts\probe.py --comfy $C --port 18293 --mode r2v
& $Py -s scripts\scene.py --comfy $C --mode t2v --prompt-file references\water.txt --seed 2026122404 --out .\runs\water --streaming
& $Py -s scripts\scene.py --comfy $C --mode r2v --image 'X:\参考图\投篮.png' --prompt-file references\basketball.txt --seed 2026122401 --out .\runs\basketball --streaming
```

在 Windows 3090 上建议先使用示例里的 --streaming，以每批 16 个专家、512 token 分块、零额外缓存起步。独立服务的启动参数也配套关闭了异步分配、动态显存和 ComfyUI 自身锁页策略，节点内部仍有逐层预取。它会更多地依赖 SSD。省略 --streaming 将恢复上游自动分配，在我们的首轮测试里造成了大量共享显存占用。--small 可另行搭配，--low 和 --streaming 只能选一个。

选择其一。用浏览器访问 http://127.0.0.1:18293 ，拖入对应目录的 drag-into-comfy.json。核对选择的模型、图像和种子后运行一次，在 ComfyUI/output/video/MAGI-2 查原片。若用 i2v，提示词直接描述首帧之后的动作。Windows 便携版应选其 python_embeded 下实际解释器。含其他新依赖的共享环境请先隔离。

## 5　排错顺序

- 缺节点或 Qwen3_5 导入报错，先核解释器和节点启动日志，核对 transformers、gguf、tokenizers、safetensors。看到 Python 后备计算警告不等于失败。
- 模型看不见，查模型目录是否套了两层，索引、41 个主分片、音频统计和解码器是否齐。节点列出模型名不能作为完整性证明。
- 采样显存不足，尝试新实验编号加 --small 和 --low，降到 640×352、8 个专家、256 token、关闭手设缓存。速度可能下降，不承诺所有显卡都能运行。解码先用 tile_size 256。
- 显卡占用忽高忽低，检查 SSD 读速、可用内存、进度和节点日志。首次 Triton 编译耗时单列。看见长时间等待先查原任务，不能重复点运行。
- 提示词和输入图相同但参考模式首帧不同是可能的。想锁住第一帧应改用 i2v 并同步设置编码与采样尺寸。导出视频后仍要实看动作和听声画同步。


## 6　可选的实测记录

在专用端口空闲时，从技能目录另开一个终端。下列工具只读本地队列和显卡指标，没有提交或停止任务的功能。先启动记录，在十五分钟内手动运行一条工作流。使用独立的记录路径，每条片分别记。指定 --disk 前用 Get-Partition -DriveLetter D 确认磁盘编号，以下磁盘参数默认省略。

```powershell
& $Py -s scripts\observe.py --port 18293 --out .\records\water01 --interval 5
& $Py -s scripts\probe.py --clip 'X:\实际路径\原片.mp4'
```

记录器需要 psutil 和 nvidia-smi，检测设备 0。整卡占用含桌面。多卡时要核实运行卡号，不能照抄默认。输出检查需要已加入 PATH 的 ffmpeg 和 ffprobe。运行超过四小时可提前设置 --timeout-min 480。观察结束或退出并不会取消生成。帧数、音轨、时长和完整解码通过后，还须人工看原片。

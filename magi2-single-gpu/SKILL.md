---
name: magi2-single-gpu
description: 在单张 NVIDIA GPU 上检查、隔离部署与验证 Sand AI MAGI-2 正式版的第三方 INT4 ConvRot 量化，使用 ComfyUI 准备文生视频、首帧图生视频及单图参考视频实验，复核权重、输出与采样耗时。适合个人非商业研究，不适用于 MAGI-2 Preview 或云 API。
---

# MAGI-2 单卡实验室

先弄清用户要查兼容性、下载、出样，还是只生成工作流。按实际授权执行。读 [安装与排错](references/setup.md) 和 [测试记录方法](references/testing.md)。所有相对路径以本技能目录为准。用户已有工作区约束优先，正式制片必须走其规定的控制器。

## 首次使用

用 `python -B -X utf8 scripts/firstlook.py --dir "<实际规划好的本地权重目录>"` 读取显存、内存和三种模式需要补齐的空间。此命令不联网、不下载、不启动推理。对已具备运行环境的用户，可先通过 [水带绕杯示例](examples/water-3090-drag.json) 核对界面和节点。如需改变提示词、种子或比例，使用 scene.py 另存新目录。

## 准入与部署

1. 核对 [原项目](https://github.com/SandAI-org/MAGI-2)、[模型许可](https://github.com/SandAI-org/MAGI-2/blob/main/LICENSE)、[第三方节点](https://github.com/mesmerlord/ComfyUI-MAGI2Wrapper/tree/d175746d8b1dec6df2771ec699d4556c76f9d61e)。正式版开放权重，商业使用须另获书面授权。禁止把它写成无限制商用。只提供脚本、参数和来源，不内置任何权重、授权凭证、真人照片或第三方代码。
2. 用用户实际 Python 执行 `python scripts/probe.py`。确认显卡型号、可用显存、可用主存、CUDA、SSD 剩余空间及其他任务。只读检查不启动模型。用户只问“能跑吗”时，在此给出适配判断和缺项。预留系统、下载和运行空间，不能擅自清盘、抢占显卡或更改常用环境。
3. 在独立的 ComfyUI 目录和 Python 环境装节点，记录提交号。用 `python scripts/weights.py plan --dir "<模型目录>" --mode r2v` 检查缺口。模型目录就是 ComfyUI/models/magi2。文生选 t2v，固定首帧选 i2v，一张参考图但起始画面可变选 r2v。只下实际需要的组件。
4. 下载后执行 `python scripts/weights.py check --dir "<模型目录>" --mode r2v --deep`，按所选模式替换。遇到中断先校验原有文件。保护正常权重、未完整下载和其他项目用户数据。不要把失败改写成没发布，也不要自动改用官方 BF16。
5. 配置回环端口，用 `python scripts/probe.py --comfy "<ComfyUI目录>" --port <本地端口> --mode r2v` 核对节点、队列与路径。检查共享显卡上其他服务。优先在空闲时做一次小样，记录原始输出，确认无异常后再扩展。显存占满时辨认活跃任务和缓存，勿终止别的会话。

## 准备与验证

- 使用 `scripts/scene.py` 在全新测试子目录生成工作流。只离线编图。用已确认的本地 ComfyUI 打开 drag-into-comfy.json。文件 graph.json 是同一配置的 API 版，避免混用。正式项目若控制器不支持，明确说明并保留工作流，不绕开检查。
- 在 Windows 3090 上用 --streaming 配合安装说明中的独立服务启动选项。起步用 848×480、16 步、12.5 fps、请求 5 秒、一个固定种子。图像必须有授权，参考模式用 ref_1 指代图中主体。严谨对照用同一输入模式、同一参考文件、相同动作和时长。保留两边原始提示词和实际分辨率。不同模型用相同数字种子仍会得到不同噪声。
- 请求只发一次。若断开，先核对原队列、历史、输出和错误日志。出现内存不足、长时间无进度、非有限值或回片无音轨时按说明排查，不盲目重试。
- 用 `python scripts/probe.py --clip "<输出.mp4>"` 复核双轨、时长和完整解码。文件可解码不代表动作或声音同步正确。提供原片、关键时点、参数和实测耗时，标注 AI 生成。没有完整 MP4 时仅报告实际验证到的阶段。不得擅自上传、投稿或对外开放接口。

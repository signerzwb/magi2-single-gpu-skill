# 在一张 RTX 3090 上试 MAGI-2

用一条 5 秒的水带绕杯实验，看看 24 GB 显存跑接近 245 GB 的主模型要等多久。神都猫 AI 研究所整理的第三方复现 Skill，供个人非商业学习。没有内置权重、推理服务或启动时自动运行的脚本。

**本机回片**

|题目|MAGI-2 耗时|H3 存档耗时|
|---|---:|---:|
|水带绕杯|95 分 03 秒|1 分 57 秒|

MAGI-2 采用 INT4 ConvRot、848×480、12.5 fps、16 步，H3 为 Singularity V3 裁剪 INT8、960×544、24 fps、8 步。每个动作各一次。仅比较整条工作流的时间，画质和最低显存要单独判断。[完整记录和限制](magi2-single-gpu/references/results.md)

### 第一次使用

1. [下载 ZIP](https://github.com/signerzwb/magi2-single-gpu-skill/archive/refs/heads/main.zip)，解压后打开[先读我](先读我_使用说明.md)。
2. 把整个 [magi2-single-gpu](magi2-single-gpu/SKILL.md) 文件夹交给本机智能体，也可将它放入自己的 Codex 技能目录。
3. 先给它这句话。

> 请按 magi2-single-gpu/SKILL.md 做一次只读检查。列出我的显卡、内存、硬盘和任务占用，算出只跑文字出片缺多少空间。先不要下载、装包或生成。

4. 确认个人非商业用途后，再按[独立环境与安装指南](magi2-single-gpu/references/setup.md)操作。只跑文本约 262.63 GB，全部参考图组件合计约 267.61 GB，运行环境与系统余量另计。
5. 已安装所需节点和权重时，将 [water-3090-drag.json](magi2-single-gpu/examples/water-3090-drag.json) 拖入 ComfyUI。检查分块 512、每批 16 个专家、额外缓存为零。确保独立服务队列空闲，只提交一次。可用 [observe.py](magi2-single-gpu/scripts/observe.py) 记录时间与资源。
6. [五组可修改的提示词和对照方法](magi2-single-gpu/references/testing.md)可用于后续测试。仅在自己的电脑上使用本人有权处理的素材。

### 项目来源与授权

- [Sand AI 正式版推理代码](https://github.com/SandAI-org/MAGI-2) 和 [官方权重](https://huggingface.co/sand-ai/MAGI-2)
- [mesmertech 第三方 INT4](https://huggingface.co/mesmertech/MAGI-2-INT4-ConvRot) 和 [mesmerlord 的 ComfyUI 节点](https://github.com/mesmerlord/ComfyUI-MAGI2Wrapper)
- [H3 对照模型](https://huggingface.co/DataifyResearch/Minimax-h3_Singularity_V3)
- [MAGI 社区许可全文](https://github.com/SandAI-org/MAGI-2/blob/main/LICENSE)

本仓库仅含独立编写的说明、检查脚本、提示词和工作流配置。没有再分发模型或节点。本项目与上游团队没有隶属关系。MAGI-2 开放权重，商业使用须另获书面授权。不得因程序能在本机运行就推定具备商用权。组件权利分别归原作者，下载前请核对各自条款。

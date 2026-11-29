# AI 高模减面 / 四边面重拓扑对比实验 (`clay-retopo-compare`)

本目录使用 [optimize_ai_glb.py](../../backends/blender-bpy/pipeline/optimize_ai_glb.py) 将外部 998,594 面 / 38.8 MB 的 AI 高模转换为两套游戏可用低模（目标 ~12,000 面，自动对齐 20 根规范人形骨骼与动画），并输出并排视觉对比图：

- `decimated-rigged.glb`：保留原始 UV 与贴图降采样（1024px）的 Collapse 减面版
- `quad-remeshed-rigged.glb`：体素闭合 + QuadriFlow 四边面重拓扑 + Cycles 1024px 烘焙（Color / Roughness / Normal）版
- `clay-retopo-base.blend`：清理高模后的轻量化四边面母版 `.blend` 文件（可直接用于方案 B 手动精修或分离衣发）
- `comparison-sheet.png`：原模 vs Collapse 减面 vs QuadriFlow+烘焙 四视角并排对比图

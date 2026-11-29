---
name: character-pipeline
description: 多风格端到端角色制作一体化流程：自动评估输入图完备度，按需生成目标风格多视图设定，随后调用 character-modeler 完成 blender-bpy 或体素建模、验收与离线游乐场交付。
---

# 多风格端到端角色管线 (`character-pipeline`)

本技能将设定图准备（`character-sheet`）与 3D 建模交付（`character-modeler`）串联为统一管线，同时支持 `clay-chibi`（`blender-bpy`）、`voxel-chibi`（`three-procedural`）及后续扩展风格。

## 流程编排

1. **确定 `styleId` 与交付模式**：
   - 在开工时锁定单一 `styleId` 与交付模式（`快速预览` / `静态成品` / `轻量动态成品` / `精修动态成品`）。
   - 快速预览模式优先复用当前参考图直接建模，不强制重跑出图。
2. **输入评估与按需出图**：
   - 检查输入是否已满足 `styles/<styleId>/style.json` 的 `turnaroundViews` 要求。
   - 若仅有单张立绘、草图或文字描述且处于正式流程，执行 `skills/character-sheet/SKILL.md` 生成目标风格的多视图设定与 `design-handoff.json`；若用户需要将出图步骤交给外部生图工具执行，直接提供 [styles/clay-chibi/rules/sheet-generation.md](../../styles/clay-chibi/rules/sheet-generation.md) 中的中/英文自包含八视图提示词与 `style-master.jpg` 母版参考建议。
   - **已有合规多视图直接跳过生图**：若用户已具备目标风格的多视图（含外部出图返回的 `clay-chibi` 8 视图、一致的 6 视图或四视图+斜视组合），跳过生图阶段并直接进入下一步建模。
3. **独立道具过滤与风格化建模**：
   - 转入 `skills/character-modeler/SKILL.md`，再次复核 `scopeReview` 道具过滤。
   - 当 `styleId === "clay-chibi"` 时，优先基于共用素体母版 [base-master.blend](../../styles/clay-chibi/assets/base-master.blend) 换装造发（自动继承干净手部/下肢权重、6 表情形态键，以及游乐场 C1 走跑 IK、防穿模挥手、跳跃与键盘自主控制），依据 `style.json` 完成脚本构建、多视角渲染自检、GLB 契约验收及离线单文件 HTML / 游乐场交付。
4. **清晰分离交付物**：
   - 设定图仅用于参考交接，不得用设定图代替真实 GLB 渲染图验收；迭代稿标注真实验证状态。

## 常用触发与回流模板

- **原画端到端一键制作**：附原画后声明风格 `clay-chibi`、角色 ID/名称与交付模式（推荐 `轻量动态成品`），按“先出 8 视图 → 基于 `base-master.blend` 穿衣绑骨 → 离线游乐场”执行。
- **分两步确认**：先要求“仅按 `clay-chibi` 出 8 视图设定与拆解”，确认背面与配色后再基于 `base-master.blend` 建模。
- **外部生图后回流**：附外部生成的 `clay-chibi` 多视图并声明“已准备好 `clay-chibi` 多视图，跳过生图直接基于 `base-master.blend` 建模并输出游乐场”。

## 许可与署名

通用指令采用 [Apache-2.0](LICENSE)，详见 [LICENSING.md](LICENSING.md)、[NOTICE](NOTICE) 与 [CREDITS.md](CREDITS.md)。

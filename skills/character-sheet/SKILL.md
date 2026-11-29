---
name: character-sheet
description: 多风格角色设定图生成技能：先锁定 styleId（如 clay-chibi 八视图软陶设定图，或 voxel-chibi 四视图设定图），只读取对应风格包的母版与出图规范，交付设定图与统一 design-handoff.json。
---

# 多风格角色设定图 (`character-sheet`)

本技能将角色原画或文字设定转化为**对应目标风格的标准多视图设定图**，并输出符合 `core/schema/design-handoff.schema.json` 的交接文件，不直接执行 3D 建模。

## 执行步骤

1. **锁定 `styleId` 并加载单风格母版**：
   - 读取 `styles/<styleId>/style.json` 获取 `turnaroundViews`（`clay-chibi` 为 8 视图，`voxel-chibi` 为 4 视图）与 `masterImage`。
   - 若 `styleId === "voxel-chibi"`，可沿用 [chibi-character-sheet](../chibi-character-sheet/SKILL.md) 的灵梦四视图标准流程。
   - 若 `styleId === "clay-chibi"`，查看 `styles/clay-chibi/assets/style-master.jpg` 并**只读取** `styles/clay-chibi/rules/sheet-generation.md`。
2. **提取结构锚点与道具过滤**：
   - 提取 5–8 个核心身份特征、主配色十六进制值、服装分层与背面/底面推定。
   - 默认双手空置，排除手持武器、工具和环境物件；记录 `keptProps`、`excludedProps` 与 `explicitlyRequestedProps`。
3. **两阶段出图与视觉验收**：
   - Stage 1：将原画翻译为对应风格的 Q 版立体概念（确保头身比、材质质感与姿势符合风格包约定）。
   - Stage 2：以风格母版对齐正交 + 立体多视图布局（如 `clay-chibi` 的 4×2 八视图暖米灰棚拍网格），生成后必须查看真实图片核对跨视角一致性。
4. **交付交接清单**：
   - 展示最终设定图并标注 `acceptanceStatus`（`ready` / `needs_revision`），有文件读写能力时在角色 `design/` 目录输出 `design-handoff.json`。

## 外部生图模型协同（无法读取本仓库时）

若用户需要把设定图生成交给外部绘图模型（GPT Image、Gemini、Midjourney、Flux、即梦、豆包等）完成，可直接提供或引用对应风格包的**自包含出图提示词**：

- **`clay-chibi`**：完整中/英文 4×2 八视图提示词模板与比例要求见 [styles/clay-chibi/rules/sheet-generation.md](../../styles/clay-chibi/rules/sheet-generation.md)；支持多图参考时建议同时传入用户原画与风格母版 [style-master.jpg](../../styles/clay-chibi/assets/style-master.jpg)。
- **降级接收原则**：若外部模型仅稳定产出正/背/左/右+双 3/4（前 6 格）或拆分为四视图与斜视图两张提交，且身份/配色一致，可直接用于下游建模交接，不强制重新抽卡。

## 许可与署名

通用指令采用 [Apache-2.0](LICENSE)，详见 [LICENSING.md](LICENSING.md)、[NOTICE](NOTICE) 与 [CREDITS.md](CREDITS.md)。

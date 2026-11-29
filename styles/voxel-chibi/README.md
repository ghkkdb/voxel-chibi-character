# Voxel Chibi Style Pack (`voxel-chibi`)

本风格包作为兼容适配器，将原仓库的体素 Q 版规则、银灰基准素体与纯 Node.js/Three.js 程序化建模管线接入多风格架构：

- **建模后端**：`three-procedural`（`skills/voxel-chibi-character/scripts/scaffold.mjs`）
- **渲染配置**：`voxel-flat`（单一顶点色材质、无图像贴图、平面体素着色）
- **表情驱动**：`overlay`（`expressions.mjs` 八表情与自然眨眼）
- **保留的既有规范与资产**：
  - 核心入口：[skills/voxel-chibi-character/SKILL.md](../../skills/voxel-chibi-character/SKILL.md)
  - 基准素体：[silver-wolf-refined-dynamics](../../skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/)
  - 可运行示例：`examples/moss-courier`、`examples/rose-coat`、`examples/blue-ribbon`

多风格统一入口 `skills/character-modeler` 在锁定 `styleId=voxel-chibi` 时，仅加载该目录及对应体素规则，不与其他风格规则混用。

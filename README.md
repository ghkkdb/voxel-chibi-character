# Multi-Style Chibi Character Framework (`blender-bpy` + `voxel-chibi`)

一套给 AI 编码助手使用的多风格 3D 角色技能包框架：支持**可插拔风格包（`styles/`）**与**多建模后端（主力 `blender-bpy` 4.2 LTS 无头管线 + 兼容体素 `three-procedural` 管线）**，统一输出符合规范骨骼契约的 GLB 模型、多驱动表情、二次动态、多视角渲染验收图与可双击离线打开的 Three.js 游乐场。

## 多风格架构概览

| 层级 | 目录 | 职责 |
| --- | --- | --- |
| **通用核心契约与运行时** | [core/](core/) | 骨骼契约、材质渲染配置、Schema v2、三态表情驱动（Morph Target / UV Atlas / Overlay）、通用 GLB 预览器与纯 Node GLB 契约验收器 |
| **主力建模后端（新增）** | [backends/blender-bpy/](backends/blender-bpy/) | Blender 4.2 LTS+ 无头脚本引擎：参数化素体、雕塑发束、服装与配饰套件、自动绑骨/动画烘焙、8 视图与局部特写棚拍 |
| **风格隔离包** | [styles/clay-chibi/](styles/clay-chibi/) · [styles/voxel-chibi/](styles/voxel-chibi/) | 每个风格独立维护参考母版、比例基线、预算与造型红线，按 `styleId` 严格隔离加载 |
| **多风格 AI 技能入口** | [character-sheet](skills/character-sheet/SKILL.md) · [character-modeler](skills/character-modeler/SKILL.md) · [character-pipeline](skills/character-pipeline/SKILL.md) | 分别负责风格化多视图出图、建模与验收、端到端一体化串联 |
| **体素兼容入口（保留）** | [voxel-chibi-character](skills/voxel-chibi-character/SKILL.md) · [chibi-character-sheet](skills/chibi-character-sheet/SKILL.md) · [character-sheet-to-voxel](skills/character-sheet-to-voxel/SKILL.md) | 完整保留原有体素工作流、银灰母版与 3 个可运行示例 |

- **新增首批非体素风格 `clay-chibi`（暖陶 Q 版）**：[暖陶工坊少年示例](examples/clay-artisan/README.md) · [Blender 4.2 LTS 安装与实测指南](docs/blender-setup.md) · [`clay-chibi` 8 视图与外部出图提示词规范](styles/clay-chibi/rules/sheet-generation.md)
- **统一命令行**：
  - 检查 Blender 环境：`npm run check:blender`
  - 初始化新角色工程：`node scripts/scaffold-character.mjs <目录> <slug> <名称> 4192 --style clay-chibi`（体素风传 `--style voxel-chibi`）
  - 运行全部离线自检：`npm run test:all`

## 可运行示例

| 角色 | 风格 / 后端 | 文件与使用说明 | 重新构建 |
| --- | --- | --- | --- |
| 极简黏土小人 | `clay-chibi` / `blender-bpy` | 基于 `base-master.blend` 母版的日常换装与游乐场示例：[源码](examples/clay-minimal/source/build_model.py) · [可操控游乐场](examples/clay-minimal/output/clay-minimal-playground.html) | `npm run build:clay-minimal`（需 Blender 4.2 LTS+） |
| 暖陶工坊少年 | `clay-chibi` / `blender-bpy` | [配置、源码与构建指南](examples/clay-artisan/README.md) | `npm run build:clay-artisan`（需 Blender 4.2 LTS+） |
| 苔汐 · Moss | `voxel-chibi` / `three-procedural` | [模型与离线预览](examples/moss-courier/README.md) | `npm run build:moss` |
| 粉绒外套 | `voxel-chibi` / `three-procedural` | [模型、三视图与离线预览](examples/rose-coat/README.md) | `npm run build:rose` |
| 浅蓝花结 | `voxel-chibi` / `three-procedural` | [模型、三视图与离线预览](examples/blue-ribbon/README.md) | `npm run build:blue-ribbon` |

示例包含静态 GLB、骨骼 GLB 和可离线打开的专用预览。共用预设包含站立看菜单、坐下、坐下看菜单和双人餐桌边看菜单。正式脚手架加 `--menu-actions` 可为新角色接入这套动作及预览道具。[动作复用说明](skills/voxel-chibi-character/references/menu-actions.md)

## 兼容体素技能入口

| 你想做的事 | 用哪个技能 | 产出 |
| --- | --- | --- |
| 角色原图 → Q 版四视图设定 | [chibi-character-sheet](skills/chibi-character-sheet/SKILL.md) | 四视图参考图与设计交接 |
| 参考图 → 体素模型 | [voxel-chibi-character](skills/voxel-chibi-character/SKILL.md) | 静态或带骨骼动画的 GLB、三视图、预览页 |
| 本地一步到位 | [character-sheet-to-voxel](skills/character-sheet-to-voxel/SKILL.md) | 以上两步串联 |

快速开始：在 [Releases](https://github.com/Douglath/voxel-chibi-character/releases) 下载所需 ZIP，解压后把顶层技能目录复制到 skills 目录，然后对助手说“用 voxel-chibi-character，快速预览模式，根据这张参考图建模”。建模需要 Node.js，打包离线 HTML 需要 Python；Three.js 0.180.0 已随包附带。这是一套由助手执行的规则、母版和脚手架，不是自动识图建模服务；每个新角色都要按参考调整造型、绑定并验收。详细安装、模式和限制见下文。

## 当前版本

以当前银灰狼耳少女为唯一基准的第二版体素角色 skill。保留调用名称 `voxel-chibi-character`，同时包含独立出图 `chibi-character-sheet` 与本地一体化 `character-sheet-to-voxel` 入口。

## 已确认的模型与规则

本版收录用户确认的 v5：服装内部的克制色块、头顶与四周连续接色、可读的宽发束，以及以原虹膜色为中间、上略暗下微亮的眼睛层次。基础母版已经包含这些效果；具体色号与选面规则属于银灰范例，新角色按参考调整。

通用配件支持薄片、矩形开孔框、路径扁带、方截面绳和开口壳体。身份牌、带尾、扣具、拉片、挂包及设备按承载面、挂点、路径和运动方式组合。读取 [图片到模型入口](skills/character-sheet-to-voxel/SKILL.md) 或 [建模入口](skills/voxel-chibi-character/SKILL.md)，按需加载 [配件规则与输入格式](skills/voxel-chibi-character/references/accessories.md)。新建独立工程，在 `character-spec.json.accessories` 填写规格；默认不强加整套装备。

可复用的 [组合样件定义](skills/voxel-chibi-character/assets/accessory-examples/technical-kit.mjs) 展示短带胸卡、双端斜跨带与带尾、长拉片、腿带挂包及独立腕部设备。[确认版 GLB](skills/voxel-chibi-character/assets/accessory-examples/technical-kit-rigged.glb) 与 [重新生成对比](approved-version-verification.json) 保证范例可重建。这些构件仍需按新角色适配，不是自动识图或完整服装碰撞系统。维护母版、脚手架或配件实现时，按变更运行以下检查；普通角色制作无需执行。检查会新建可编辑工程并输出 [配件验证报告](accessory-verification.json)：

```powershell
node --test skills/voxel-chibi-character/assets/accessory-kit/test-accessory-kit.mjs
node scripts/verify-accessories.mjs
node scripts/verify-examples.mjs
```

生成工程路径见配件报告。在工程运行 `node character/server.mjs` 后可查看；端口占用时先换端口，已有 localhost 页面不代表刚生成的工程。测试工程复用本仓库的 Three.js 依赖。基础 GLB 动画与运行时配件弹簧分开交付。

## 已认可的表情模板

默认复用 [v5 八表情与自然眨眼](skills/voxel-chibi-character/references/expressions.md)。新角色保持眼型、像素排列、眼线与高光，仅改 palette.iris 自动生成上暗 / 原色 / 下微亮色阶。Normal 的眨眼采用上眼皮下降、遮住高光、平直一像素粗闭合线，避免笑眼。腮红、眼泪、汗滴、怒气、饥饿闪光和口水独立开关；右上符号已放大并描边。

统一脚手架和离线 HTML 均包含生产代码与控件。GLB 基础资产保持不变，表情/眨眼依赖 expressions.mjs 运行时。原身体、头发、服装与附加动态保留；开销另计。

## 独立出图与建模包

本地与网页端使用同源规则，网页端分开提供两个自包含 ZIP：

1. [生成参考图：chibi-character-sheet.zip](dist/chibi-character-sheet.zip) — 角色原图 → 概念翻译与母版换装 → 最终四视图和完整/简版设计交接。到出图交付为止，不启动建模。
2. [生成像素模型：voxel-chibi-character.zip](dist/voxel-chibi-character.zip) — 根据参考制作模型；快速预览交静态 GLB 和三视图，正式流程按所选范围完成绑定、动态与成品交付。正式流程仅收到原画时先提示使用出图包；快速预览或用户明确直接建模时可按现图继续。

将两个 ZIP 分别保存或上传至 Google Drive。使用时解包所选 ZIP，先读取其中 SKILL.md，再按任务加载 references 和实际 assets/scripts。建模时提供上一步的最终图片及交接资料。无需同时安装另一个包；环境仍需具备相应图像工具或 Node.js/Python 执行能力，云盘存储本身不提供这些能力。

建模入口独立执行道具过滤：默认不生成手持物、武器、工具和独立场景物件，也不将其改挂到身上。保留合理的穿戴饰件；用户明确要求的道具记录例外。scopeReview 记录保留、排除与明确请求项，实际 GLB 和预览再次验收，不依赖出图兜底。

本地一体化流程仍可使用 [character-sheet-to-voxel](skills/character-sheet-to-voxel/SKILL.md)，不放入这两个单阶段 ZIP。[跨环境说明](skills/voxel-chibi-character/references/portable-use.md) · [统一脚手架](skills/voxel-chibi-character/scripts/scaffold.mjs) · [离线 HTML 打包](skills/voxel-chibi-character/scripts/build_html.py)。

运行 `python scripts/package-skill.py` 生成六个独立发布包及 dist/checksums.json、dist/SHA256SUMS；也可传单个技能名选择打包。ZIP 内每个文件均与同名 skill 源文件一致，不另维护网页版规则或模型。旧网页插件仍已退役，历史可从 Git 提交 0ba7424 恢复。

## 迭代与检查

可直接写“模式：快速预览 / 静态成品 / 轻量动态成品 / 精修动态成品”，也可用自然语言说明目的。它们映射到现有 delivery.mode 与 dynamics.mode，名称、路由和停止条件统一维护在 [建模入口](skills/voxel-chibi-character/SKILL.md#选择交付模式)；一体化入口沿用同一规则。未指定且无上下文时默认轻量动态成品。

需要快速看造型时可说：“用快速预览模式，根据现有参考修改肩部，先给正面、侧面和斜视，不做动态和完整穿插检查。”本轮只交实际静态模型与三视图，标明功能未验收；已有参考/模型直接复用。新建工程用 `scaffold.mjs <new-project> <id> <角色名称> <端口> --preview`，静态构建后打开 `/character/index.html`。转成品时继续同一工程并补齐功能和验收，详见 [快速预览范围](skills/voxel-chibi-character/references/validation.md#快速预览范围)。

按 [渐进检查](skills/voxel-chibi-character/references/validation.md) 执行：造型迭代只看改动与基本运行，外形稳定后检查相关功能，交付前集中验收最终 GLB 和实际预览。验收后小修只重测受影响项；未改依赖可复用注明版本与范围的专项证据。测试成功简短汇总，失败才展开日志，不逐轮重读全文、全截图或重写完整报告。

建模入口只保留流程与默认范围，专题维护构造技术；动态模式与完整精修统一位于建模 skill，两个网页包各自可用。无文件/哈希能力的出图环境允许简版交接，不编造路径或校验值。默认道具过滤与最终实际产物验收仍独立执行。

## 已归档的本地方舟辅助流程

原仓面向特定《明日方舟》本地资料库与特定网页工作流的 `ak-model-upload`、`ak-model-download`、`ak-model-batch-import` 三个技能已从活跃 `skills/` 与发布包中剥离并归档至 [archive/ak-workflows/](archive/ak-workflows/README.md)，通用多风格架构与体素流程均不依赖它们。

维护者可运行 `python -X utf8 scripts/package-skill.py character-modeler` 只重建一个包，或不传名称构建当前六份活跃技能包（`character-modeler`、`character-sheet`、`character-pipeline`、`voxel-chibi-character`、`chibi-character-sheet`、`character-sheet-to-voxel`）。打包排除缓存、本地设置和 node_modules，固定 ZIP 时间戳，逐文件回读对比来源；Windows 可用 `Get-FileHash <zip> -Algorithm SHA256` 与 `dist/SHA256SUMS` 对照。包内 bundled Three.js 是正式依赖，保留许可证。

## 四肢规则与已知边界

建模包包含 [直方肢体转换](skills/voxel-chibi-character/references/modeling.md#静态肢体与手部)、[手部四图标尺](skills/voxel-chibi-character/references/hand-thresholds.md) 和静态风格/配件可见验收。蓬袖、整体 A pose 和动画弯肘保留；不推广角色专属缩腿、无手指或全身方块化。

[历史问题与能力边界演示](docs/skill-limitations/README.md) 提供可复制的 Markdown 和原始截图，来源快照日期为 2026-09-27。文档及独立行为审查不等于新模型效果验证；本轮没有重新生成或修订任何角色模型。

## 快速入口

- **开始使用**：[Skill 入口](skills/voxel-chibi-character/SKILL.md) · [图片到模型](skills/character-sheet-to-voxel/SKILL.md) · [完整精修动态](skills/voxel-chibi-character/references/refined-dynamics.md)
- **造型与配件**：[造型与绑定](skills/voxel-chibi-character/references/modeling.md) · [头发与配色](skills/voxel-chibi-character/references/hair.md) · [耳朵、尾巴与飘带](skills/voxel-chibi-character/references/ears-tails-straps.md)
- **动态与验收**：[动态强度与成本](skills/voxel-chibi-character/references/dynamics.md) · [掉落测试](skills/voxel-chibi-character/references/drop-testing.md) · [验证与交付](skills/voxel-chibi-character/references/validation.md) · [多模型试验室](skills/voxel-chibi-character/references/model-lab.md)
- **基准模型**：[源码与完整资源](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/) · [骨骼 GLB](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/silver-wolf-rigged.glb) · [静态 GLB](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/silver-wolf.glb) · [正面](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/rig-front.png) · [侧面](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/rig-side.png) · [背面](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/rig-back.png) · [斜视](skills/voxel-chibi-character/assets/silver-wolf-refined-dynamics/rig-three.png)
- **工程工具**：[角色脚手架](skills/voxel-chibi-character/scripts/scaffold.mjs) · [多模型脚手架](skills/voxel-chibi-character/scripts/scaffold-lab.mjs) · [回归检查脚本](scripts/verify-examples.mjs) · [验证报告](verification.json)

基础母版：3186 三角面、6800 顶点、43 骨骼、38 网格；完整配件范例：4026 三角面、8480 顶点、46 骨骼、55 网格。两者均为一个顶点色材质、无图像贴图。头发和服装重着色没有新增拓扑，虹膜色界较旧母版增加 4 三角面、8 顶点；这些是当前范例统计，不能代替其他角色的实测。

安装：将 skills 下所需目录复制到本地 Codex skills 目录；三个入口分别用于出图、建模与一体化流程。使用原调用名称。Node.js 与 Three.js 0.180.0；仅维护母版/脚手架时在仓库根运行相关回归。脚手架复制可编辑母版，必须按新参考改造型、附件、绑定与测试，并非自动识图建模服务。

GLB含基础动画，弹簧和重力依赖运行时代码。完整网格自碰撞、自动LOD、多角色性能、其他引擎物理迁移尚未验证。不附用户原始插画，不额外授予角色IP权利。

## 许可与署名

本项目有权许可的通用代码、技能指令和软件文档采用标准 [Apache-2.0](LICENSE)，允许商业使用；作者与维护者为 [@Douglath](https://space.bilibili.com/15438401)。[许可范围](LICENSING.md) 明确排除角色设计、官方素材、衍生模型/图片/截图及嵌入的角色造型数据；它们的权利归相应权利人，本项目及相关衍生内容为非官方作品。Three.js 保留 [MIT 及原通知](THIRD_PARTY_NOTICES.md)。本次未给模型新增 CC 或非商业许可。

再分发复制的软件时保留 LICENSE、适用 NOTICE 与其他声明，并注明修改。独立生成结果可自愿署名“使用技能：技能名与版本，来源 @Douglath（<https://space.bilibili.com/15438401>）”。中英模板与两类义务的区别见 [CREDITS.md](CREDITS.md)。每个独立 ZIP 均带完整许可、通知和范围说明；许可选择不改变仓库现有可见性。

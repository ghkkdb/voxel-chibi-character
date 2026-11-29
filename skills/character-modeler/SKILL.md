---
name: character-modeler
description: 多风格 Q 版/风格化 3D 角色统一建模入口：先锁定 styleId（如 clay-chibi 或 voxel-chibi），按后端路由到 blender-bpy 或 three-procedural，完成脚本化建模、自动绑骨、动画、表情、多视角特写渲染、GLB 契约验收及离线 HTML/游乐场打包。
---

# 多风格 3D 角色统一建模入口

本技能是多风格角色框架的主建模编排器，通过标准契约（`core/contracts/skeleton-contract.json`、`core/schema/character-spec.v2.schema.json`）统一协调多种风格包与建模后端。

## 第一原则：先锁风格，严格隔离规则

开工前**必须先锁定唯一 `styleId`**（未指定时根据参考图或用户意图选择，例如软陶盲盒质感选 `clay-chibi`，像素方块风选 `voxel-chibi`），然后严格执行**单风格隔离读取**：

1. 读取 `styles/<styleId>/style.json` 获取 `backend`、`renderProfile`、`expressionDriver` 与预算上限。
2. **只读取** `styles/<styleId>/rules/` 下的规则和 `styles/<styleId>/assets/` 下的基线资产。
3. **禁止跨风格串味**：不得将 `voxel-chibi` 的“无嘴脸部、水平 T-pose、方直臂”带入 `clay-chibi`，也不得将 `clay-chibi` 的曲面/微笑嘴规矩带入 `voxel-chibi`。

若 `backend === "three-procedural"`（如 `voxel-chibi`），直接按 `styles/<styleId>/style.json` 指向的兼容入口 [voxel-chibi-character](../voxel-chibi-character/SKILL.md) 执行。

## 交付模式路由

支持四档交付模式（与 `voxel-chibi-character` 一致）：

| 模式 | `delivery.mode` | `dynamics.mode` | 完成条件 |
| --- | --- | --- | --- |
| **快速预览** | `preview` | `static` | 产出静态 GLB 与多视角渲染图供评审，不做绑骨和动态 |
| **静态成品** | `final` | `static` | 完成全部几何与材质验收、静态 GLB 契约通过 |
| **轻量动态成品（默认）** | `final` | `lightweight` | 完成标准骨骼、基础动画、表情与选中二次动态链，通过 GLB 验收与离线打包 |
| **精修动态成品** | `final` | `refined` | 补充多处垂坠件动态参数校调与全特写核对后交付 |

## `blender-bpy` 后端执行流程（`clay-chibi` 等主力风格）

1. **检查 Blender 环境**：
   - 运行 `python -X utf8 backends/blender-bpy/runner.py --check`。未安装时按 `docs/blender-setup.md` 提示用户安装 **Blender 4.2 LTS**（脚本与静态检查可先落盘，不得伪造未运行的 GLB）。
2. **脚手架初始化**（新建角色时；延续角色则读取已有 `character-spec.json` 的 `revisionState`）：
   ```powershell
   node scripts/scaffold-character.mjs <new-project> <slug> <角色名称> 4192 --style <styleId>
   ```
   快速预览加 `--preview`；需要坐姿与看菜单交互动画加 `--menu-actions`。
3. **清洁迭代模型源码 (`source/build_model.py`)**：
   - 优先组合 `backends/blender-bpy/kits/`（`base_humanoid`、`hair_kit`、`garment_kit`、`accessory_kit`、`material_kit`），保持每次运行从空场景干净重建。
   - **`clay-chibi` 头发与肩带规范**：主发冠与马尾须使用 `hair_kit.build_sculpted_hair_dome` + `hair_kit.build_sculpted_ponytail` + `material_kit.create_clay_hair_material`（仅辅以 `add_sculpted_hair_strand` 制作鬓发/碎发），禁止整顶 `VOXEL REMESH` 熔融或粗管硬拼；肩带/细背带须使用 `shell_garment_kit.add_body_conforming_ribbon(..., exclude_z_above=0.600*H)` 并在 `GARMENT_ALLOWED_BONES` 中隔离 `head` 权重，防止后背穿模。
   - **默认独立道具过滤**：除非用户明确要求，不制作手持武器/工具/独立场景道具，并在 `character-spec.json` 的 `scopeReview` 记录保留与排除项。
4. **无头构建与快速多视角+特写渲染**：
   ```powershell
   python -X utf8 backends/blender-bpy/runner.py --project <project> --mode <preview|rigged> --render-views
   ```
   必看真实渲染输出 `output/renders/turnaround-8view.png` 与 `output/renders/closeups-sheet.png`，按 `styles/<styleId>/rules/visual-self-check.md` 逐项挑刺并局部修订。
5. **通用 GLB 契约验收**：
   ```powershell
   node core/validation/validate-glb-contract.mjs <project>/output/<slug>-rigged.glb --style <styleId> --spec <project>/character-spec.json --mode rigged
   ```
6. **离线 HTML 与游乐场交付**：
   ```powershell
   python -X utf8 scripts/build_html.py --project <project> --output <project>/output/<slug>.html --title "<角色名称>"
   python -X utf8 scripts/build_playground.py --spec <project>/character-spec.json --output <project>/output/<slug>-playground.html --title "<角色名称>"
   ```

## 许可与署名

通用代码与技能文档采用 [Apache-2.0](LICENSE)，角色造型与参考图权利归相应权利人，详见 [LICENSING.md](LICENSING.md)、[NOTICE](NOTICE) 与 [CREDITS.md](CREDITS.md)。

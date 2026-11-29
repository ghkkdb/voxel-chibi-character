# Blender 环境安装与端到端实测指南（`blender-bpy` 后端）

## 1. 推荐版本选择：**Blender 4.2 LTS**

本项目 `backends/blender-bpy/` 后端以 **Blender 4.2 LTS** 作为标准基准版本，并在 `pipeline/compat.py` 中对 **4.2 – 4.5+** 做了自动兼容（包含 `BLENDER_EEVEE_NEXT` / `BLENDER_EEVEE` 引擎自动探测、Principled BSDF 4.x 端口别名映射、glTF 2.0 导出参数按 RNA 属性动态过滤）。

选择 **Blender 4.2 LTS** 的原因：
1. **长期支持（LTS）稳定性**：官方长期维护分支，Python API（内置 Python 3.11）与 glTF 2.0 I/O 插件稳定可靠，适合自动化流水线与长期复现。
2. **EEVEE Next 高速棚拍渲染**：相比旧版 3.x 拥有更准确的柔和阴影与 AgX 色彩管理，16 samples 下可在数秒内出完 8 视图与局部特写。
3. **无冲突兼容**：`backends/blender-bpy/` 全部纯 Python 逻辑与系统 Python 3.13 解耦，Blender 仅以 `--background --factory-startup` 方式运行，不影响本机现有 Python 环境。

## 2. Windows 安装步骤

1. 访问官方 LTS 下载页安装 **Blender 4.2 LTS**（Windows `.msi` 安装包或 `.zip` 免安装版均可）：
   - 默认推荐安装目录：`C:\Program Files\Blender Foundation\Blender 4.2\blender.exe`
   - 若使用免安装压缩包解压到其他目录（如 `D:\Tools\Blender 4.2`），建议设置环境变量 `BLENDER_BIN`：
     ```powershell
     [Environment]::SetEnvironmentVariable("BLENDER_BIN", "D:\Tools\Blender 4.2\blender.exe", "User")
     ```
2. 重开终端并在仓库根目录运行环境检查：
   ```powershell
   npm run check:blender
   ```
   若输出 `"found": true` 且 `"supported": true`，即表示 `blender-bpy` 后端就绪。

## 3. 安装后的端到端实测步骤（Phase 5 验证）

安装完 Blender 4.2 LTS 后，依次运行以下命令完成首个 `clay-chibi` 风格示范角色 `examples/clay-artisan` 的真实构建、契约验收与离线交付：

```powershell
# 1. 无头构建静态 + 骨骼 GLB（含 Morph Targets 表情）并渲染 8 视图与 5 张局部特写
npm run build:clay-artisan

# 2. 查看自动生成的视觉验收拼图
# - examples/clay-artisan/output/renders/turnaround-8view.png
# - examples/clay-artisan/output/renders/closeups-sheet.png

# 3. 执行通用 GLB 契约验收（核验面数预算、脚底贴地、20+ 核心骨骼、权重误差 < 1e-4、动态链骨骼存在性）
node core/validation/validate-glb-contract.mjs examples/clay-artisan/output/clay-artisan-rigged.glb --style clay-chibi --spec examples/clay-artisan/character-spec.json --mode rigged

# 4. 打包为可双击离线打开的单文件 HTML 与离线游乐场
python -X utf8 scripts/build_html.py --project examples/clay-artisan --output examples/clay-artisan/output/clay-artisan.html --title "暖陶工坊少年"
python -X utf8 scripts/build_playground.py --spec examples/clay-artisan/character-spec.json --output examples/clay-artisan/output/clay-artisan-playground.html --title "暖陶工坊少年"
```

## 4. 新建自定义风格角色脚手架

```powershell
node scripts/scaffold-character.mjs ./my-clay-hero my-clay-hero "黏土新角色" 4260 --style clay-chibi
cd my-clay-hero
npm run render
npm run validate
npm run pack
npm start
```

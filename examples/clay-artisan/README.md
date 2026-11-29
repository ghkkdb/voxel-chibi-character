# 暖陶工坊少年 (`clay-artisan`)

基于 `clay-chibi` 风格包与 `blender-bpy` 主力后端的首个非体素示范角色，参考 `styles/clay-chibi/assets/style-master.jpg` 的 2.55 头身比、A-pose 圆润 5 指手型、暖调哑光粘土材质、雕塑感发束、卷边袖衬衫、前口袋围裙+后腰蝴蝶结与厚底工装靴设计构建。

## 构建与验收命令（需安装 Blender 4.2 LTS+）

```powershell
# 1. 检查 Blender 环境
python -X utf8 backends/blender-bpy/runner.py --check

# 2. 无头构建 GLB（静态 + 骨骼 + Shape Keys 表情）并渲染八视图与五张局部特写
python -X utf8 backends/blender-bpy/runner.py --project examples/clay-artisan --mode rigged --render-views

# 3. 运行通用 GLB 契约验收
node core/validation/validate-glb-contract.mjs examples/clay-artisan/output/clay-artisan-rigged.glb --style clay-chibi --spec examples/clay-artisan/character-spec.json --mode rigged

# 4. 打包为双击即开的离线单文件 HTML 与离线游乐场
python -X utf8 scripts/build_html.py --project examples/clay-artisan --output examples/clay-artisan/output/clay-artisan.html --title "暖陶工坊少年"
python -X utf8 scripts/build_playground.py --spec examples/clay-artisan/character-spec.json --glb examples/clay-artisan/output/clay-artisan-rigged.glb --output examples/clay-artisan/output/clay-artisan-playground.html --title "暖陶工坊少年"
```

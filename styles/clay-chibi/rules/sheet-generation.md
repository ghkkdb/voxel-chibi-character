# `clay-chibi` 八视图设定图生成与验收规范

当输入仅为角色原画（无标准参考视图）且用户选择 `clay-chibi` 风格时，按本规范生成 4×2 网格八视图设定图。

## 1. 版式与 8 视图规范（与 `style-master.jpg` 对齐）

推荐画幅比例 `4:3`（或 `16:9`），严格按 **4 列 × 2 行**排列，画面内不画分割线、边框、文字标签或水印：

- **第一行（正交四面，身高完全一致、水平齐平）**：
  1. 正视图（Front）
  2. 背视图（Back，完整展示后脑勺发块、后背衣领与腰部/下摆结构）
  3. 右侧面（Right Profile，面朝右侧）
  4. 左侧面（Left Profile，面朝左侧）
- **第二行（立体斜视与顶底视角）**：
  5. 右前四分之三斜视（Front-Right 3/4）
  6. 左前四分之三斜视（Front-Left 3/4）
  7. 正俯视图（Top，看清头顶发旋、刘海厚度与肩部轮廓）
  8. 正仰视图（Bottom，看清鞋底轮廓/纹路与下摆闭合）
- **比例、绑定姿势与材质**：
  - `2.3–2.5` 头身圆润盲盒 Q 版比例；全部站立视角保持对称自然的 `38°–45°` A-pose（双臂斜下展开不贴身），双手空置且每只手清晰可见 5 根圆润分开的短指（掌心内偏下、拇指朝前）；禁止手持武器、工具或环境道具（默认空手）。
  - 软陶人偶简约五官（深棕椭圆豆豆眼、短弯眉、小圆鼻、椭圆腮红、简短微笑嘴）；哑光软陶质感（无塑料高光与金属反光）；圆润厚实发束团块与饱满圆角包边衣缘。
  - 统一暖米灰无接缝摄影棚背景（约 `#f2ebe1`），柔和三点棚拍漫射光，仅保留脚底轻微接触阴影。

## 2. 外部生图模型独立完整提示词（跨平台自包含模板）

当需要交由无法直接读取本仓库的外部生图模型（如 GPT Image、Gemini、Midjourney、Flux、即梦、豆包等）生成 `clay-chibi` 八视图时：

- **双图参考（最稳）**：若工具支持上传两张图，请同时上传 **图 1：角色原画**（提供身份、发型、穿搭与配色）+ **图 2：[style-master.jpg](../assets/style-master.jpg)**（锁定 4×2 排版与哑光软陶质感）。
- **单图/无风格图参考**：直接连同原画粘贴下方完整提示词即可。

### 中文完整提示词（可直接复制）

```text
请将参考图中的角色严格转译为【温润哑光软陶盲盒 Q 版 3D 角色（Warm Matte Clay Chibi）】风格，生成一张 4 列 × 2 行的标准八视图角色设定图（用于 3D 建模参考）。

【1. 画面版式与 8 个视角（严格按 4×2 网格排列，不要画分割线、文字标签或水印）】
- 第一行（四个正交视图，身高完全一致、水平齐平）：
  1. 左一：正视图（Front），正面直立
  2. 左二：背视图（Back），完整展示后脑勺发块、后背衣领、腰部/下摆结构
  3. 左三：右侧正视图（Right Profile，面朝右侧）
  4. 左四：左侧正视图（Left Profile，面朝左侧）
- 第二行（两个立体斜视 + 顶视图 + 仰视图）：
  5. 左一：右前 3/4 立体斜视图（身体微向右前方）
  6. 左二：左前 3/4 立体斜视图（身体微向左前方）
  7. 左三：正俯视图（Top View，垂直向下，看清头顶发旋、刘海厚度与肩部轮廓）
  8. 左四：正仰视图（Bottom View，垂直向上，看清鞋底轮廓/纹路与下摆闭合结构）

【2. 身材比例与标准绑定姿势（非常重要）】
- Q 版 2.3~2.5 头身圆润盲盒玩具比例：圆润大头、饱满脸颊、软糯小圆耳、短粗稳定的双腿、圆头厚底鞋，双脚微微分开平踩地面。
- 所有站立视角严格保持对称自然的 38°~45° A-pose：双臂自然向斜下方展开，远离身体两侧不贴身；双手完全空置，每只手清晰可见 5 根圆润分开的小短指，掌心自然朝向身体内侧微偏下，大拇指朝前。
- 禁止叉腰、举手、翘脚或动态走跑姿势；不要手持任何武器、工具、魔法阵或背景道具。

【3. 五官、材质与服装造型风格】
- 脸部风格：治愈系软陶人偶脸——深棕色小椭圆豆豆眼（不要复杂二次元高光虹膜）、简洁短弯眉、小小圆润立体鼻头、柔和椭圆腮红、简短上扬微笑嘴。
- 材质质感：手工捏塑哑光软陶 / 高级潮玩盲盒质感，表面温润细腻偏哑光（高粗糙度，无塑料油光、无金属反光、无写实布料噪点）；头发为圆润厚实的雕塑感发束团块（不要细碎毛发丝）；衣服边缘、领口、袖口、裤脚呈饱满微厚的圆角包边，结构分层清晰。
- 颜色与特征：严格保留原画角色的核心身份特征、发型轮廓与主配色方案，在全部 8 个视角中保持发型团块数量、服装层次、配饰位置与颜色 100% 一致。

【4. 灯光与背景】
- 统一纯净的暖米灰色无缝摄影棚背景（约 #f2ebe1），柔和三点棚拍漫射光，仅在脚底保留极轻微的柔和接触阴影，无地面网格、无杂物、无边框、无任何文字标注。
```

### 英文完整提示词（适用于 Flux / Midjourney / GPT / Gemini）

```text
Turn the character in the reference image into a 3D warm matte polymer clay chibi designer toy (blind-box vinyl figure style), rendered as a clean 4-column by 2-row 8-view orthographic character turnaround sheet for 3D modeling reference.

Layout & 8 Exact Views (4x2 grid, NO grid lines, NO borders, NO text labels, NO watermarks):
- Top row (4 orthographic views, identical height and horizontal alignment):
  1. Front orthographic view
  2. Back orthographic view (clearly showing rear hair clumps, collar, waist, and garment back)
  3. Right side profile orthographic view (facing right)
  4. Left side profile orthographic view (facing left)
- Bottom row (2 three-quarter views + top + bottom):
  5. Front-right 3/4 view
  6. Front-left 3/4 view
  7. Straight top-down orthographic view (showing hair crown, bangs thickness, shoulders)
  8. Straight bottom-up orthographic view (showing flat chunky shoe soles and closed garment hem)

Proportions & Rig-Ready Pose (strict):
- Cute plump 2.3 to 2.5 heads-tall chibi proportions: big round head, soft chubby cheeks, rounded ears, sturdy short legs, slightly separated feet with flat soles.
- Symmetrical natural 38 to 45-degree A-pose across all standing views: arms angled gently downward and outward clear of the torso; empty hands with 5 distinct plump rounded clay fingers, palms facing inward-downward, thumbs forward.
- Neutral standing posture only. Remove all handheld weapons, tools, floating effects, and background props.

Face, Material & Sculpt Style:
- Warm minimalist clay doll face: small dark brown oval bean eyes (no detailed anime irises), short curved eyebrows, tiny rounded nose bump, soft oval peach blush, small gentle smile.
- Smooth matte polymer clay / designer vinyl toy material (soft satin-matte finish, no glossy plastic shine, no metallic reflections, no photorealistic fabric grain). Thick rounded sculpted hair clumps instead of thin hair strands; clean thick beveled clothing hems, collars, and rolled cuffs.
- Preserve the reference character's exact identity, outfit layers, and color palette with 100% consistency across all 8 views.

Lighting & Backdrop:
- Seamless warm cream-beige studio background (#f2ebe1), soft diffused three-point studio lighting, subtle contact shadows beneath the feet only. Clean studio product render, 4:3 landscape aspect ratio.
```

## 3. 外部出图降级接收与回流建模说明

- **俯/仰视图降级接收**：部分外部生图模型在单张 8 格内较难同时保证第 7 格（Top）与第 8 格（Bottom）不崩坏；只要**前 6 个视角（正、背、左、右 + 两个 3/4）清晰且一致**，或外部工具拆出为「正背左右四视图 + 立体斜视图」两张发回，均可直接作为合格设定进入 `blender-bpy` 建模，无需强迫反复抽卡。
- **跳过生图、直接回流建模的触发词示例**：外部生图完成后，可将设定图（连同原画）发回给建模助手：
  > 已准备好 `clay-chibi` 8 视图，直接跳过生图，基于当前 `styles/clay-chibi/assets/base-master.blend` 按图建模，做成 `轻量动态成品` 并打包可键盘控制的离线游乐场。

## 4. 交接验收门禁

- 各视角间角色身份、发型团块数量、围裙/衣领/鞋袜配色完全一致。
- 如实输出 `design-handoff.json`（对齐 `core/schema/design-handoff.schema.json`），明确记录 `keptProps`、`excludedProps` 与背面推定项。

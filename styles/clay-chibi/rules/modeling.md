# `clay-chibi` 造型与材质红线

本风格包严格对齐 `styles/clay-chibi/assets/style-master.jpg` 与 `clay-chibi-baseline.json`（由 `blender-bpy` 后端构建）：

## 1. 比例与姿态
- **雕塑素体母版（Option B）**：优先加载 `styles/clay-chibi/assets/base-master.blend`（一体无接缝 Voxel Remesh + Smooth + Decimate `Base_Body`、`~5,800` 三角面、规范 20 骨 `ARMATURE_AUTO` 绑定 `Character_Rig`，外加独立绑定至 `head` 且含 6 个 Shape Keys 的 `Face_Features`）。若未指定 `baseMaster` 则退回 `build_base_humanoid` 参数化胶囊生成。
- **总高与头身比**：默认高度 `H = 1.1344`（脚底精准贴地 `Z = 0`，Blender 空间 `+Z` 朝上、`-Y` 朝前），头身比约 `2.55`（头部与厚发占比约整体 `39%`）。
- **自然 A-pose**：双臂自然下垂约 `42°`（母版实测 `aPoseDeg = 42.0`、`shoulderRatio = 0.525`、`shoulderXRatio = 0.095`；两脚间距约 `0.144*H` 对称落在 `±0.072*H`）。
- **耳朵与手部规范**：耳朵为贴合侧脸的竖向椭圆粘土耳；手部采用圆润饱满的 5 指扇形分离手（拇指朝前微张 + 4 根清晰分开的圆短指 + 饱满手掌，禁止方块手或连指手套）。

## 2. 脸部与表情规范（区别于体素风）
- **允许并推荐柔和微笑嘴部**：本风格**不执行**体素风的“无嘴脸部”禁令。标准五官为：立体豆豆眼（无锐利眼线或大面积高光贴片）、连续弧线曲线管眉毛、圆润鼻豆（融入头模）、椭圆粉橙腮红与**连续渐变曲线管微笑弧线**（禁止离散球串）。
- **表情驱动**：优先在 `Face_Features` 上通过 Blender Shape Keys 导出 `blink`、`closed`、`happy`、`angry`、`sad`、`surprised`（对应运行时 `morph-target-driver.mjs`）。

## 3. 拓扑、服装套壳与面数预算
- **无接缝素体 + NURBS 服装/发型**：衣物肩带（`Apron_Strap_L/R`）与发束使用平滑 5 点以上 3D NURBS 曲线转网格；上衣/围裙/袖子/裤子等可变性织物通过 Blender `DATA_TRANSFER`（`POLYINTERP_NEAREST`）从 `Base_Body` 传递权重并限定 4 骨骼影响；靴子、口袋、蝴蝶结、头发按刚体或次级骨骼渐进权重绑定。
- 成品三角面目标区间：`6,000 – 18,000`（硬上限 `25,000`），GLB 体积 `< 8 MB`，材质数量 `<= 14`。

## 4. 材质与光照约定
- 全角色采用温润哑光软陶 / 潮玩涂装感 PBR：`Roughness` 严格约束在 `0.70 – 0.88`，`Metallic = 0.0`，微弱 `Subsurface = 0.02 – 0.05`，`Specular ≈ 0.22 – 0.28`，避免油亮塑料或金属反光。

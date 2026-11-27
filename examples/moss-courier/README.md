# 苔汐 · Moss

苔汐是海雾观测站的信使。深青短发、琥珀虹膜、双口袋黄色雨衣和两条长短不一的海绿色围巾来自[原创四视图](design/reference.png)。原画用内置 ImageGen 生成，[生成提示词](design/prompt.txt)随项目保存。

| 文件 | 用途 |
| --- | --- |
| [离线游乐场](output/moss-courier.html) | 双击打开，进入苔汐的单人测试页 |
| [专用动态预览](output/moss-courier-dynamics.html) | 看菜单、坐下、起身、坐下看菜单和餐桌边看菜单 |
| [骨骼 GLB](output/moss-courier-rigged.glb) | 26 根骨骼，内置 `Idle`、`Rig_Test`、`Read_Menu`、`Sit_Down`、`Sit_Read_Menu` 和 `Dine_Read_Menu` |
| [静态 GLB](output/moss-courier.glb) | 同一角色的静态网格 |
| [菜单 GLB](output/moss-menu.glb) · [木凳 GLB](output/moss-stool.glb) | 专用预览所用的静态道具，支持单独实例化 |
| [大号菜单 GLB](output/moss-dining-menu.glb) · [餐桌 GLB](output/moss-dining-table.glb) | 面对面双人餐桌和宽约 1.13 个模型单位的双页菜单 |
| [角色规格](character-spec.json) | 参考图校验值、设计取舍、围巾路径、挂点、权重与弹簧参数 |

实际 GLB 截图：[正面](output/moss-front.png) · [侧面](output/moss-side.png) · [背面](output/moss-back.png) · [斜视](output/moss-three.png)。

模型有 1,718 个三角面、3,732 个顶点，采用顶点着色。网页运行时提供八种表情、自动眨眼、原地跑动演示，以及两个发梢和四个围巾关节的附加动态。GLB 携带骨骼和六段动画；表情、跑动演示和限幅弹簧由网页运行时代码驱动。

在专用预览点「看菜单」，角色会举起菜单、低头扫视，再回到待机。点「坐下」会落座并保持坐姿。点「坐下看菜单」，角色会先落座再读菜单，结束后仍然坐着。已经坐下时点这个按钮会直接开始阅读。点「起身」会从坐姿回到站姿。动作和道具来自[可复用的菜单动作模块](../../skills/voxel-chibi-character/references/menu-actions.md)。

点「餐桌边看菜单」播放 `Dine_Read_Menu`。角色在面对面双人桌的一侧落座，对面留出第二把凳子。阅读时前倾、收肘，双手托住折页菜单下缘，读完保留坐姿。[餐桌预设截图](output/moss-dining-reading.png)

在 Godot 中可以分别导入角色、菜单、木凳和餐桌。双人桌宽 2.72、深 1.72，桌面高约 1.19 个模型单位，两把凳子各占桌子一侧。木凳原点位于地面中心，凳面高约 0.559；菜单原点位于折页中心，便于放到手部挂点。菜单跟随和按动作显示由目标场景控制。

[看菜单截图](output/moss-reading-menu.png) · [坐下截图](output/moss-sitting.png) · [坐下侧视](output/moss-sitting-side.png) · [坐下看菜单截图](output/moss-seated-reading.png)

## 重新构建

在仓库根目录执行，需 Node.js 和 Python 3.9 或以上。构建从仓库随附的脚手架与 Three.js 依赖开始，应用本目录的角色源码，验证实际 GLB 的表情、眨眼和附加动态，再打包到 `output/`。

```powershell
npm run build:moss
```

在 [model.mjs](source/model.mjs) 修改体素结构和配色，在 [rig-export.mjs](source/rig-export.mjs) 调整蒙皮权重和内置动画，在 [character-spec.json](character-spec.json) 调整围巾路径和弹簧。两份 HTML 可单独打开，所需模型和 Three.js 模块都嵌在页面中。

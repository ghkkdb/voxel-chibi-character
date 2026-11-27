# 粉绒外套 · 照片参考角色

根据用户提供的单张正面照片制作。保留中分深色发、肩前落发、粉色长外套、双片花边领、珍珠色纽扣、浅色贴袋和胸前挂件。照片中的背面与挂件结构不可见，模型采用低扎发、同色背片和简化的玫瑰金色小吊饰作为设计推定。原照用于本地造型参考，模型材质使用顶点颜色。

| 文件 | 用途 |
| --- | --- |
| [静态 GLB](output/rose-coat.glb) | 同一几何的静态版本，保留建模绑定姿势 |
| [正面](output/rose-front.png) · [侧面](output/rose-side.png) · [背面](output/rose-back.png) | 从静态 GLB 实际渲染的三视图 |
| [骨骼 GLB](output/rose-coat-rigged.glb) | 六段烘焙动画与蒙皮 |
| [专用动态预览](output/rose-coat-dynamics.html) · [离线游乐场](output/rose-coat.html) | 双击打开，专用页提供全部动作按钮、附加动态和餐桌道具 |
| [角色规格](character-spec.json) | 参考图校验值、结构推定、配件和动态设定 |

骨骼 GLB 内置 `Idle`、`Rig_Test`、`Read_Menu`、`Sit_Down`、`Sit_Read_Menu` 和 `Dine_Read_Menu`。长外套和贴袋按角色调整权重，肩前落发和胸前挂件各有一个附加动态关节。

专用预览另外提供起身、转头、原地跑动、跳下与掉落演示、八种表情和自动眨眼。起身为倒放下坐、附加动态为限幅弹簧。跨引擎可单独使用 [菜单](output/moss-menu.glb)、[木凳](output/moss-stool.glb)、[大号折页菜单](output/moss-dining-menu.glb)和[面对面餐桌](output/moss-dining-table.glb)。

餐桌版的双人桌宽 2.72、深 1.72，桌面高约 1.19 个模型单位。阅读时双手从桌沿上方伸入，再落到桌面；双页菜单约宽 1.13、高 0.66。[餐桌预览截图](output/rose-dining.png) · [手部侧视](output/rose-dining-side.png)

## 重建

在仓库根目录运行，需 Node.js 和 Python 3.9 或以上。构建复用苔汐的动作控制、预览和道具，替换照片角色的模型和绑定，再运行表情、骨骼动作和附加动态检查。

```powershell
npm run build:rose
```

只导出静态几何时运行 `npm run build:rose -- --static`。角色外形在 [model.mjs](source/model.mjs)，蒙皮适配在 [rig-export.mjs](source/rig-export.mjs)。

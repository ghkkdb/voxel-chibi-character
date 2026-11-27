# 浅蓝花结

以用户提供的单张照片为参考。造型保留黑色低侧马尾、浅色大蝴蝶结、蕾丝领边、细肩带和蓝绿碎花。原图可辨识的是吊带衣轮廓。领口旁的小蓝色吊坠按请求补入，背面、下腿和浅色平底鞋按可见部分推定。照片只用于造型参考。

| 文件 | 用途 |
| --- | --- |
| [静态 GLB](output/blue-ribbon.glb) | 体素几何和绑定姿势 |
| [正面](output/blue-front.png) · [侧面](output/blue-side.png) · [背面](output/blue-back.png) | 从静态 GLB 实际渲染 |
| [骨骼 GLB](output/blue-ribbon-rigged.glb) | 22 根骨骼、六段预设动画 |
| [专用动态预览](output/blue-ribbon-dynamics.html) · [离线游乐场](output/blue-ribbon.html) | 离线打开。专用页包含全部预设控制及对应道具 |
| [角色规格](character-spec.json) | 原图校验值、造型推定和动态配置 |

沿用苔汐的 `Idle`、`Rig_Test`、`Read_Menu`、`Sit_Down`、`Sit_Read_Menu` 和 `Dine_Read_Menu`。专用页还提供起身、转头、原地跑动、跳下与掉落演示、八种表情和自动眨眼。侧马尾与吊坠使用限幅弹簧。大菜单、餐桌和凳子由专用预览摆放，也可把对应的独立道具 GLB 导入目标引擎。

[动态站姿](output/blue-dynamic.png) · [餐桌阅读](output/blue-dining.png) · [餐桌侧视](output/blue-dining-side.png)

## 重新构建

在仓库根目录运行 `npm run build:blue-ribbon`。仅导出静态版时运行 `npm run build:blue-ribbon -- --static`。角色外形在 [model.mjs](source/model.mjs)，蒙皮规则在 [rig-export.mjs](source/rig-export.mjs)。

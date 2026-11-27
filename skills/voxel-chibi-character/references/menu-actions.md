# 复用菜单动作

用于用户明确提出需要看菜单、坐下、坐着看菜单或在餐桌边看菜单的正式动态角色。

```powershell
node <skill目录>/scripts/scaffold.mjs <新目录> <角色-id> <显示名称> 4192 --menu-actions
```

按常规流程定制几何并运行 `npm run build`。通过 `npm start` 打开 `/character/rig.html`；正式交付运行 `build_html.py`，专用离线 `*-dynamics.html` 会保留四个按钮及菜单、木凳和餐桌。GLB 内置 `Read_Menu`、`Sit_Down`、`Sit_Read_Menu`、`Dine_Read_Menu`，道具由专用预览创建。可以在其他引擎播放相同的 GLB 片段并提供自己的道具。

已有工程继续沿用当前源码。把 [动作模块](../assets/menu-actions/)复制到工程，在骨骼导出阶段用 `menuActionTracks(hipY - kneeY)` 取得四组 `[name, tracks, duration]`，由 `createClipWriter(add, boneNode)` 接入 glTF 导出。专用预览可用 `attachMenuPreview` 接入道具、单次播放、保持坐姿与反向起身。`menu-scaffold.mjs` 是随包母版的接入示例。

这些动作基于 +Y 向上、+Z 朝前的骨架，采用水平 T-pose 腕臂、直立腿和母版的骨骼名称。改动绑定姿态、手臂长度、腿长或骨骼名后，按实物核对两手与菜单、坐姿与座面、脚掌与地面。脚本用髋到膝距离计算下坐轨迹，预览按膝高适配凳面和桌面。餐桌预设采用宽约 1.13 模型单位的折页菜单和面对面双人桌；改造型后再检查大号菜单与桌面的间隙。实测在既有姿态下检查连续性，避免直接沿用其他结构的结果。

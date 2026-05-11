# 3DGS 飞行路径可视化系统

基于 Vite、React、Three.js 和 `@mkkellogg/gaussian-splats-3d` 的 3D Gaussian Splatting 场景浏览与飞行路径编辑工具。

## 功能

- 加载本地 `.ply` / `.splat` 模型文件
- 加载内置演示场景
- 使用鼠标环绕观察，使用键盘移动相机
- 记录、删除、跳转飞行关键帧
- 基于 Catmull-Rom 曲线播放平滑飞行动画
- 调整动画时长、播放速度、移动速度和旋转灵敏度

## 快捷键

- `Space`：播放 / 暂停
- `K`：添加当前视角为关键帧
- `R`：回到路径起点
- `Esc`：停止并复位
- `W/A/S/D`：水平移动
- `ArrowUp` / `ArrowDown`：垂直升降

## 本地运行

```bash
npm install
npm run dev
```

默认开发服务地址为 `http://localhost:3000`。

## 构建检查

```bash
npm run lint
npm run build
```

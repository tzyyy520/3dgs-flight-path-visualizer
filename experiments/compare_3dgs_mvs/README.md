# 3DGS vs COLMAP/MVS 对比实验

本目录用于补充毕业论文中的对比实验。实验目标是比较同一组无人机图像数据下，3D Gaussian Splatting 与传统 COLMAP/MVS 三维重建在新视角合成质量和飞行路径可视化性能上的差异。

## 1. 实验对象

- 方法 A：3DGS 模型，使用 AutoDL 中已经训练完成的 3D Gaussian Splatting 输出。
- 方法 B：COLMAP/MVS 基线，使用同一组原始无人机图像生成稠密点云或 mesh。

推荐论文表述：

> 为验证 3DGS 在无人机飞行视角可视化任务中的适用性，本文选取传统 COLMAP/MVS 重建流程作为对比方法。两种方法使用相同的无人机图像数据和相机位姿信息，从图像质量、渲染效率和主观可视化效果三个方面进行分析。

## 2. 数据划分

如果 AutoDL 输出中已有 `test`、`renders`、`gt` 或 `metrics.json`，优先使用已有测试集。

如果没有测试集，执行：

```bash
python split_dataset.py --images /path/to/images --output /path/to/experiment_split --interval 8 --copy
```

生成结果：

- `train/`：训练/重建图像
- `test/`：测试视角图像
- `split_manifest.csv`：图像划分清单

论文中写法：

> 在数据划分上，本文按照固定间隔抽取测试视角，每 8 张图像选取 1 张作为测试集，其余图像作为训练集，以保证测试视角覆盖原始飞行路径中的不同位置。

## 3. 3DGS 评估

在 3DGS 项目中对测试视角进行渲染，得到：

- `renders/`：3DGS 渲染结果
- `gt/`：测试集真实图像

然后计算指标：

```bash
python compute_image_metrics.py --pred /path/to/renders --gt /path/to/gt --out results/3dgs_metrics.csv
```

指标说明：

- PSNR：越高越好，反映像素级重建误差。
- SSIM：越高越好，反映结构相似性。
- LPIPS：越低越好，反映感知差异；脚本检测到 `lpips` 和 `torch` 后会自动计算，否则留空。

## 4. COLMAP/MVS 基线

建议在 AutoDL 中使用 COLMAP 命令行流程：

```bash
mkdir -p colmap_mvs/database colmap_mvs/sparse colmap_mvs/dense

colmap feature_extractor \
  --database_path colmap_mvs/database/database.db \
  --image_path /path/to/images

colmap exhaustive_matcher \
  --database_path colmap_mvs/database/database.db

colmap mapper \
  --database_path colmap_mvs/database/database.db \
  --image_path /path/to/images \
  --output_path colmap_mvs/sparse

colmap image_undistorter \
  --image_path /path/to/images \
  --input_path colmap_mvs/sparse/0 \
  --output_path colmap_mvs/dense \
  --output_type COLMAP

colmap patch_match_stereo \
  --workspace_path colmap_mvs/dense \
  --workspace_format COLMAP \
  --PatchMatchStereo.geom_consistency true

colmap stereo_fusion \
  --workspace_path colmap_mvs/dense \
  --workspace_format COLMAP \
  --input_type geometric \
  --output_path colmap_mvs/dense/fused.ply

colmap poisson_mesher \
  --input_path colmap_mvs/dense/fused.ply \
  --output_path colmap_mvs/dense/meshed-poisson.ply
```

如果 mesh 质量不理想，可以只使用 `fused.ply` 作为 MVS 点云结果，在论文中说明“传统 MVS 基线以稠密点云形式展示”。

## 5. 可视化性能记录

在 Web 可视化系统中打开 3DGS 模型和 MVS 模型，分别记录：

- 首次加载时间，单位 s
- 平均 FPS
- 模型文件大小，单位 MB
- 主观观察：纹理连续性、飞行路径流畅性、遮挡/破洞/噪声情况

可在浏览器控制台粘贴 `browser_fps_probe.js` 中的代码，运行 10 秒后自动输出平均 FPS。

## 6. 结果汇总

复制 `results_template.csv` 为 `results.csv`，填入实验结果后执行：

```bash
python summarize_results.py --input results.csv --out paper_table.md
```

生成的 `paper_table.md` 可以直接放入论文初稿中。

## 7. 论文结论建议

建议结论不要写成“3DGS 全面优于 MVS”，而写成：

> 实验结果表明，3DGS 在无人机新视角合成任务中能够获得更连续的纹理表达和更高的交互渲染效率，适合用于飞行路径可视化系统。相比之下，COLMAP/MVS 能够提供较直观的几何结构结果，但在复杂建筑边缘、弱纹理区域和连续飞行浏览中容易出现孔洞、噪声或纹理不连续现象。因此，3DGS 更适合作为本文系统的核心场景表达与渲染方法。

# Hello FavorCut — 3 分钟零依赖双画幅示例

无需任何付费 API、云端 GPU 或私人素材，**2 条命令**即可在本地完整跑通 FavorCut 核心工作流，并同时渲染出 **16:9 横屏（1920×1080）** 与 **9:16 竖屏（1080×1920 · 抖音/TikTok/Shorts L 型安全区）** 两条示例成片。

## 运行方式

在仓库根目录执行（需已安装 Node.js 22+、Python 3.11+ 与 `ffmpeg`）：

```bash
# 1. 安装示例的 Remotion 依赖（首次运行）
cd examples/hello-favorcut && npm install && cd ../..

# 2. 自动生成演示音轨、时间轴、16:9 + 9:16 成片并运行质检
python3 examples/hello-favorcut/scripts/run_demo.py
```

运行完成后可在 `examples/hello-favorcut/out/` 查看：
- `hello_16x9_1080p.mp4`（横屏成片）与 `hello_16x9_1080p.qa.png`（安全区质检拼图）
- `hello_9x16_1080p.mp4`（竖屏成片）与 `hello_9x16_1080p.qa.png`（含抖音 L 型安全区红框拼图）

## 自定义尝试

- 打开 `script.json` 修改文案，重新运行 `run_demo.py` 即可看到字幕与画面同步更新；
- 传入 `--show-safe-guide` 可直接在 9:16 画面中叠加可视化抖音 L 型安全区辅助线；
- 如需基于自己的真实口播录音新建完整剧集，请使用 `python3 scripts/ep.py init <目录>`。

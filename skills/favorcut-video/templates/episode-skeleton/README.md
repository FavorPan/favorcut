# FavorCut 整期工程骨架（16:9 横屏 & 9:16 竖屏）

这套骨架用于快速搭建一期完整的 Remotion 动态视频工程，支持 **16:9 横屏（1920×1080 / 4K60）** 与 **9:16 竖屏（1080×1920，内置抖音/TikTok/Shorts L 型安全区）**。详细编排规范见 [整期编排](../../references/episode-assembly.md)。

> 想 3 分钟先跑通一个最小可运行双画幅示例，可直接查看仓库根目录的 `examples/hello-favorcut/` 或运行 `python3 scripts/ep.py init`。

## 目录结构

| 文件 / 目录 | 作用 |
|---|---|
| `episode.example.json` | 本期配置文件示例：SRT、口播音频、分段（首末字幕序号）、可选过渡插片/封底与成片路径。复制为工程根目录的 `episode.json` 后按本期修改 |
| `tools/build_timing.py` | 按 SRT 切段，生成 `src/timing.json`（全片唯一时间源）；仓库根目录也提供通用词级对齐脚本 `scripts/build_timing.py` |
| `src/lib/shell.tsx` | 段外壳：自动挂载双画幅 `Stage`、口播切片与字幕；场景只需专注画面与音效，时间使用 `cue(id, n)` / `cueI(id, srt序号)` |
| `src/lib/SmileySubtitle.tsx` | 得意黑字幕基元（`FavorCutSmileySans`）；若需 16:9 画中画自动避让或 9:16 抖音 L 型安全区字幕，推荐使用 `templates/component-kit/src/kit/AdaptiveSubtitle.tsx` |
| `src/index.tsx` | Composition 注册入口：每段一个 Composition，外加整片 `<EP>-FULL` |
| `src/components/handoff.ts` | 段间交接共享几何常量：上一段末态 = 下一段首态 |
| `render/plan.py` | 分块渲染计划：每块 ≤420 帧，`heavySegments` 权重 ≥1.5 的重段 ≤180 帧 |
| `render/local.sh` | 本机逐块渲染脚本（整片或只补返修块，自动独占 `TMPDIR` 并在退出时清理缓存） |
| `render/final.py` | 拼画面（统一时间基 `1/90000`）→ 渲音效轨（`REUSE_SFX=1` 可复用）→ 拼口播轨 → 混音压峰 → 封装 → 可选加 BGM → 核对帧数和时长 |
| `render/loudness.py` | 成片响度检查工具（默认只读测 LUFS / 真峰值，需补增益时手动传 `--fix`） |
| `render/bgm-plan.json` | BGM 计划：过渡段静音让位、循环选段配置 |
| `tools/stills.mjs` | 一次打包按 `段:秒,秒` 导出关键帧并在 `finally` 中清理临时 bundle |
| `tools/push_keyframes.py` | 将关键帧与分镜说明推送到本地审看前端（`templates/review-app`） |
| `tools/push_videos.py` | 将成片按段切出 720p 推送至审看前端“逐段视频”页 |

底层视觉与动效基元统一从 `templates/component-kit/src/kit/` 复制（含 `theme.ts`、`ui.tsx`、`AdaptiveSubtitle.tsx`、`PipVideoLayer.tsx`、`layouts.tsx`）；字体直接复用仓库 `library/fonts/`。

## 推荐制作顺序

1. 复制 `episode.example.json` 为 `episode.json`（或用 `python3 scripts/ep.py init` 初始化）。
2. 生成时间轴：用 `python3 scripts/build_timing.py`（支持 `faster-whisper` 词级对齐与静音回退）或 `python3 tools/build_timing.py` 生成 `src/timing.json`。
3. 编写本期简报（`templates/episode-assembly-brief.md`）并按段在 `src/scenes/Sxx.tsx` 实现场景（优先从 `library/catalog.json` 检索复用或基于 `kit/layouts.tsx` 双画幅母版定制）。
4. 导出关键帧或 1080p 预览自检，确认无碰撞与卡点漂移。
5. 正式渲染：常规 1080p 可直接 `python3 scripts/ep.py render`，4K60 重片可用 `render/plan.py` + `render/local.sh` + `render/final.py` 分块合成。
6. 运行 `python3 scripts/qa_episode.py <成片.mp4>` 自动核对分辨率、首帧、安全区碰撞拼图与音轨响度。

## 常见工程避坑

- **临时打包缓存防撑满磁盘**：直接调用 Remotion `bundle()` 时必须在 `finally` 中删除 `serveUrl`；命令行渲染时给进程分配独占 `TMPDIR` 并在退出时清理（`stills.mjs`、`local.sh`、`final.py` 与 `scripts/ep.py` 均已内置处理）。
- **分块拼接防“画面定住”**：不同来源 MP4 时间基不一致会导致 `concat -c copy` 后画面异常压缩，`final.py` 会自动重封装统一为 `1/90000` 并复核帧数与总时长。
- **混音防爆音**：口播与动效 SFX 分轨渲染后再 `amix` + `alimiter` 限幅，避免直接叠加削波。
- **素材软链问题**：`public/` 下若引用跨盘软链，打包时请用 `cp -L` 实化，避免无头浏览器读取失败。
- **固定插片与封底均可选**：`episode.json` 中的 `insert` 和 `outro` 仅为可选扩展位；不需要时直接省略对应字段即可。

## 可选共享件（`src/components/episode-kit/`）

目录内的 `ep.tsx`、`ckit.tsx`、`g4.tsx` 是示例性的高密度复合展示件（黑胶囊、聚焦窗、代码卡、章节标题与结论胶囊等），实际使用时直接按本期题材替换文件顶部的数据常量，或仅保留需要的文件即可。通用双画幅布局推荐优先使用 `templates/component-kit/src/kit/layouts.tsx`。

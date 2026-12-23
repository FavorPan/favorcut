<div align="center">

<img src="docs/assets/banner-zh.jpg" alt="FavorCut — AI Agent 驱动的动态视频工作流" width="100%" />

# FavorCut

### 用 AI Agent，把口播稿变成高质感横屏 / 竖屏动态视频。

黑白实体界面 · 经典科技蓝 (`#2563EB` / `#60A5FA`) · 16:9 横屏 & 9:16 竖屏双画幅 · 101 个精选 Remotion 组件 · 本地免费 ASR

[在线组件库](https://favorcut.favorhub.top) · [画面预览](#画面预览) · [快速开始](#快速开始) · [Agent Skill 使用](#使用-agent-skill) · [横竖屏规范](#双画幅与抖音安全区规范) · [English](README.en.md)

</div>

**FavorCut** 是一套面向创作者与开发者的开源 AI 视频制作工作流：把口播稿、录音和素材交给任意编程 Agent（Claude Code / Codex / Cursor / Antigravity），自动完成语音转字幕、口误粗剪、组件选型、关键帧确认与 Remotion 动画渲染输出。

## 画面预览

内置 **101 个** 黑白实体界面 + 经典科技蓝 Remotion 动态组件，以下为 9 个典型组件画面预览（前往 **[在线组件库](https://favorcut.favorhub.top)** 或启动本地视觉库可浏览全部动效与源码）：

<table>
  <tr>
    <td align="center" width="33%">
      <img src="library/previews/component_curated-v2-103-01-v2.jpg" alt="103-01-v2 资料卡散开与中央聚焦" width="100%" />
      <br />
      <sub><b>103-01-v2</b> · 资料卡散开与中央聚焦</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/103-03-v2.jpg" alt="103-03-v2 深色窗口业务框架补入" width="100%" />
      <br />
      <sub><b>103-03-v2</b> · 深色窗口业务框架补入</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-r006-v2.jpg" alt="L81-R006-v2 多模态输入汇聚" width="100%" />
      <br />
      <sub><b>L81-R006-v2</b> · 多模态输入汇聚</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="docs/assets/previews/x015-v2.jpg" alt="X015-v2 三列产品特性卡片" width="100%" />
      <br />
      <sub><b>X015-v2</b> · 三列产品特性卡片</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_curated-v2-n044-v2.jpg" alt="N044-v2 浮起式 AI 对话输入框" width="100%" />
      <br />
      <sub><b>N044-v2</b> · 浮起式 AI 对话输入框</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-t08.jpg" alt="L81-T08 移动端多屏错峰展开" width="100%" />
      <br />
      <sub><b>L81-T08</b> · 移动端多屏错峰展开</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="docs/assets/previews/l81-c005.jpg" alt="L81-C005 树状分类分支展开" width="100%" />
      <br />
      <sub><b>L81-C005</b> · 树状分类分支展开</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_library-new10-x023.jpg" alt="X023 倾斜景深目录滚动" width="100%" />
      <br />
      <sub><b>X023</b> · 倾斜景深目录滚动</sub>
    </td>
    <td align="center" width="33%">
      <img src="library/previews/component_news-keyword-match-cut.jpg" alt="NMC01 新闻关键词快闪匹配" width="100%" />
      <br />
      <sub><b>NMC01</b> · 新闻关键词快闪匹配</sub>
    </td>
  </tr>
</table>

## 核心特性

- **黑白 + 经典科技蓝设计系统**：纯白画布 `#FFFFFF`、实体黑面 `#19191C`、深色 Mac 窗 `#212123`，搭配浅底主蓝 `#2563EB` 与深底亮蓝 `#60A5FA`，支持一行配置自定义你的品牌色与角标。
- **原生双画幅（16:9 横屏 + 9:16 竖屏）**：
  - `16:9 (1920×1080 / 4K)`：适合 B 站、YouTube 深度讲解与录屏演示。
  - `9:16 (1080×1920)`：内置实测 **抖音 / TikTok / Shorts L 型安全区**（顶部 `230px` 导航栏避让、右下 `y: 840~1460` 互动列 `170px` 避让、底部 `460px` 文案/BGM 避让）与连续数字人画中画布局。
- **101 个本地精选 Remotion 组件库**：零会员墙、零外部账号依赖，全部本地源码可检可改，内置蓝白重渲预览。
- **开箱即用的本地 ASR & 音频粗剪**：内置基于 `faster-whisper` 的词级字幕脚本 (`scripts/asr_transcribe.py`) 与交互式审片台 (`skills/audio-subtitle-roughcut`)。
- **在线组件展示站**：直接访问 [favorcut.favorhub.top](https://favorcut.favorhub.top)，也支持本地运行 `apps/library` 浏览全部动效与源码。

## 快速开始

准备 Python 3.11+、Node.js 22+、npm、Git 与 `ffmpeg`：

```bash
git clone https://github.com/FavorPan/favorcut.git
cd favorcut

# 1. 构建并启动本地组件视觉库
cd apps/library
npm ci
npm run build
cd ../..
python3 scripts/library_server.py
```

浏览器打开 [http://127.0.0.1:3061/design/](http://127.0.0.1:3061/design/) 浏览全部组件与源码。

### 3 分钟跑通首个双画幅示例（零账号 / 零 GPU）

```bash
cd examples/hello-favorcut && npm install && cd ../..
python3 examples/hello-favorcut/scripts/run_demo.py
```

一条命令即可在 `examples/hello-favorcut/out/` 生成 **16:9 横屏 + 9:16 竖屏** 两条示例成片与安全区质检拼图（详见 [`examples/hello-favorcut/README.md`](examples/hello-favorcut/README.md)）。

### 通用本地剧集 CLI（母带 / 对齐 / 渲染 / 质检）

```bash
python3 scripts/ep.py init my-episode --aspect 16:9
python3 scripts/master_voiceover.py my-episode/audio/raw my-episode/audio/mastered
python3 scripts/build_timing.py --script my-episode/script.json --audio-dir my-episode/audio/mastered --out my-episode/remotion/src/timing.json
python3 scripts/qa_episode.py my-episode/out/final.mp4
```

### 本地语音转词级字幕（可选）

```bash
python3 scripts/asr_transcribe.py path/to/voice.wav --model small --language zh
```

### 按内容检索组件

```bash
python3 scripts/catalog.py --use explain --query "三个要点列表" --limit 5
python3 scripts/catalog.py --query "两个工具价格对比" --limit 5
python3 scripts/catalog.py --id SP024 --full
```

## 使用 Agent Skill

在仓库目录打开 **Claude Code / Codex / Cursor / Antigravity**，直接发送：

> 请读取 `skills/favorcut-video/SKILL.md`。这是我的口播稿、录音和素材，请帮我做一条 16:9（或 9:16 抖音竖屏）视频：先按每段内容从组件库选型并说明理由，我确认方向后生成关键帧，再渲染成片。

- 主视频制作 Skill：[`skills/favorcut-video/SKILL.md`](skills/favorcut-video/SKILL.md)
- 音频与字幕粗剪 Skill：[`skills/audio-subtitle-roughcut/SKILL.md`](skills/audio-subtitle-roughcut/SKILL.md)
- 多 Agent 入口规范：[`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md)

## 双画幅与抖音安全区规范

`skills/favorcut-video/templates/component-kit/src/kit/theme.ts` 内置统一常量 `VERTICAL_SAFE_ZONE`（`1080×1920`）：

| 区域 | 尺寸 / 范围 | 避让说明 |
| :--- | :--- | :--- |
| 顶部禁区 | `y: 0 ~ 230px` | 手机状态栏 + 顶部导航（关注/推荐/商城/搜索） |
| 左侧留边 | `x: 0 ~ 60px` | 曲面屏防裁切安全边距 |
| 右侧上半区 | `y: 230 ~ 840px`（仅留 `60px`） | 无遮挡，适合放数字人圆框画中画或角标 |
| 右侧下半区 | `y: 840 ~ 1460px`（避让 `170px`） | 头像、点赞、评论、收藏、转发互动列 |
| 底部禁区 | `y: 1460 ~ 1920px`（高 `460px`） | 作者名、文案、话题、BGM 与底部导航栏（挂锚点/购物袋建议 `560px`） |

## 致谢与许可

- 项目代码、Skill 与文档采用 [MIT License](LICENSE)；内置字体与第三方依赖继续遵循各自原许可条款（详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）。

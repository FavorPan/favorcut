---
name: favorcut-video
description: "FavorCut 视频制作主入口。用于将口播稿、录音、字幕和录屏/图片素材转化为高质感 Remotion 动态视频（支持 16:9 横屏与 9:16 竖屏安全区）；涵盖组件检索选型、逐段图文建议、真实关键帧审看、整期编排、动态自检与渲染交付。"
metadata:
  display_name: FavorCut Video
---

# FavorCut Video

本仓库以 `library/catalog.json` 为本地组件事实源，所有组件源码均已清洗为 **黑白实体 + 经典科技蓝 (`#2563EB` / `#60A5FA`)** 主题，支持 **16:9 横屏** 与 **9:16 竖屏** 双画幅。

## 核心工作原则

1. **先选型再写代码**：每段需要画面的口播先写 `componentPlan.query`（描述画面里看得见的对象与动作），运行 `scene.py --manifest <path> --scene-id <id> --candidates-only` 或 `scripts/catalog.py --query "..."` 查看前 3 个最接近的候选预览与源码；能直接复用（`reference`）或拆解二创（`adapted`）的优先复用。
2. **默认允许场景级定制（`adapted`）**：可拆开已入库组件，取其动作、对象关系或几何结构，按本期口播改时序、删自带开场收尾、组合多组件动作；底层统一复用 `templates/component-kit/src/kit`（`theme.ts` + `ui.tsx`）的字体、色彩、阴影、缓动曲线与音效，不手写近似值。
3. **允许找不到合适组件时新建组件（`original`），但禁止偷懒退化为纯大字 PPT**：检索并排除最接近的库候选后，确认现有组件无法准确表达本段视觉变化时，AI 可直接走 `original` 新建参数化（props 驱动）组件，**无需逐镜预先审批**；但必须满足质量护栏：
   - 在 manifest 写明 `referenceDisposition`（缺口理由、`anchors`、`styleContract`、`newElements`、`risks`、`reviewRequired: true`），不得挂无关 `referenceChoices`；
   - 统一基于 `templates/component-kit/src/kit` 实现，先写清一句“观众要看懂的视觉变化（谁 → 变成什么）”；
   - 先标为 `episode-original` 用于当期，**等用户看过关键帧或成片确认满意后**，再通过 `component_kit.py intake` 沉淀入库到 `library/catalog.json` 供后续复用（流程见 [references/new-component-workflow.md](references/new-component-workflow.md)）。
4. **门禁验收**：交付建议与关键帧前运行 `library_gate.py`，渲染分段后运行 `motion_audit.py` 检查慢推、定格与接缝。

## 协作顺序

**口播稿/录音 →（可选）音频粗剪与 ASR 字幕 → 逐段选型建议 → 真实内容关键帧 → 确认与微调 → 整期渲染与自检 → 成片交付。**

- 用户明确要求“直接出片”时，按最短路径执行：选型 → 拷 `templates/episode-skeleton` → 场景定制 → 1080p 预览自检 → 正式导出。
- 音频与字幕处理入口：[`skills/audio-subtitle-roughcut/SKILL.md`](../audio-subtitle-roughcut/SKILL.md)；本地词级转写：`python3 scripts/asr_transcribe.py <audio>`。

## 双画幅支持（16:9 横屏 + 9:16 竖屏）

- **16:9 横屏**：逻辑舞台 `1920×1080`（`Frame` 自动等比缩放至 1080p / 4K60）。
- **9:16 竖屏**：逻辑舞台 `1080×1920`，必须遵循 `theme.ts` 中的 `VERTICAL_SAFE_ZONE`（抖音/TikTok/Shorts L 型安全区）：
  - 顶部 `0~230px` 避让状态栏与导航栏；
  - 左侧 `0~60px` 留边；
  - 右侧上半区 `y: 230~840px` 仅需 `60px` 边距（适合数字人圆框画中画或品牌角标）；
  - 右侧下半区 `y: 840~1460px` 避让 `170px` 互动按钮列；
  - 底部 `1460~1920px`（高 `460px`）避让作者名、文案、BGM 与底部导航栏（带挂链/购物袋时预留 `560px`）。
- 品牌角标在 `Frame` 中默认开启并显示 FavorCut 矢量角标（`brand={true}`），用户可按需传 `brand={false}` 隐藏或传 `brandSrc` 替换为自定义 Logo。

## 按内容快速检索组件

```bash
python3 scripts/catalog.py --query "关键词 一句话" --limit 5
python3 scripts/catalog.py --query "要点 列表" --limit 5
python3 scripts/catalog.py --query "对比 区别" --limit 5
python3 scripts/catalog.py --use recording-focus --limit 5
python3 scripts/catalog.py --use data --limit 5
python3 scripts/catalog.py --use handoff --limit 5
```

## 参考文档索引

- 完整视觉与动效数值规范：[DESIGN.md](DESIGN.md)
- 新建组件与确认后入库流程：[references/new-component-workflow.md](references/new-component-workflow.md)
- 整期编排与动态自检：[references/episode-assembly.md](references/episode-assembly.md)
- 整期工程骨架：[templates/episode-skeleton/README.md](templates/episode-skeleton/README.md)
- 组件库门禁与阶段检查：[references/library-delivery-gate.md](references/library-delivery-gate.md) / [references/production-gates.md](references/production-gates.md)
- 音效与 BGM 混音：[references/sound-effects.md](references/sound-effects.md) / [references/background-music.md](references/background-music.md)

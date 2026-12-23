import React, {
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Code, Heading, Segmented } from "./UI.jsx";
import "./layout-page.css";

const SHORT_SUBTITLE = "先把内容讲清楚，再进入下一句。";
const LONG_SUBTITLE =
  "同一句话变长后，字幕黑框会随真实文字换行，正文与画中画会自动避让当前占用区。";

const ASPECTS = [
  ["16:9", "16:9 横屏 (1920×1080)"],
  ["9:16", "9:16 竖屏 (1080×1920 · L 型安全区)"],
];

const MODES = [
  ["body", "正文排布"],
  ["compare", "两项对比"],
  ["cards", "密集卡片"],
  ["media", "全屏媒体"],
];

// 优先选用无自带角标的全画幅铺满素材，避免与顶层 FavorCut 品牌角标重叠
const MEDIA_REFERENCES = [
  "component:news-keyword-match-cut",
  "clip:ep99-selected-s05",
];

const BAKED_BRAND_MEDIA_IDS = new Set(["clip:ep99-selected-s05"]);

// 与 skills/favorcut-video/templates/component-kit/src/kit/theme.ts 严格保持同一事实源
const V_SAFE = {
  width: 1080,
  height: 1920,
  top: 230,
  left: 60,
  rightUpper: 60,
  rightLower: 170,
  rightSplitY: 840,
  bottom: 460,
  bottomAnchor: 560,
};

// 16:9 与 9:16 统一使用 196×196 圆形画中画尺寸
const PIP_SIZE = 196;

const LANDSCAPE_SPECS = [
  ["逻辑舞台", "1920 × 1080（4K 等比 ×2）", "B 站 / YouTube 深度讲解与录屏演示主力画幅"],
  ["品牌角标（默认显示）", "260 × 64 @ 右上 (1600, 36)", "默认展示 FavorCut 切割播放徽标 + 字标，支持传 brand={false} 关闭或替换自定义 Logo"],
  ["主内容安全区", "x: 84 ~ 1836px · y: 112 ~ 924px", "避开顶部角标与底栏字幕；开启右下圆框画中画时右边界收至 x ≤ 1628px"],
  ["右下圆框画中画 (PiP)", "196 × 196 圆框 @ (1664, 824)", "与竖屏画中画保持完全一致的 196×196 正圆尺度，距右边与底边均为 60px"],
  ["自适应字幕", "底距 32px · 全宽居中 / 避让左移", "无小窗时左右留 140px 居中；开启右下圆框时平滑避让至 right: 292px"],
];

const VERTICAL_SPECS = [
  ["顶部禁区", "y: 0 ~ 230px (12.0%)", "避开手机状态栏 + 平台顶部导航（关注 / 推荐 / 商城 / 搜索）"],
  ["左侧留边", "x: 0 ~ 60px (5.6%)", "防止曲面屏边缘裁切与贴边压迫感"],
  ["品牌角标（默认显示）", "220 × 54 @ 左上安全区 (60, 250)", "紧贴顶部 230px 禁区下方左侧，与右侧 196×196 圆框画中画形成对称平衡"],
  ["右侧上半安全区", "y: 230 ~ 840px · 仅留 60px", "无平台遮挡，放置与横屏同尺寸的 196×196 圆框画中画 (x: 824, y: 250)"],
  ["右侧下半互动列", "y: 840 ~ 1460px · 避让 170px", "严格避开头像、点赞、评论、收藏、转发互动按钮列（x ≤ 910px）"],
  ["底部禁区", "y: 1460 ~ 1920px (高 460px)", "避开作者名、文案、话题、BGM 与底栏；挂锚点/购物袋时抬高至 560px"],
  ["竖屏安全字幕", "left 60px · right 178px · bottom 484px", "始终位于底部禁区上方（挂锚点时升至 584px），绝不压互动列"],
];

const LAYOUT_GUIDELINES = [
  ["横竖统一 196×196 圆框 PiP", "16:9 放在右下角 (1664, 824)，9:16 放在右上 L 型安全区 (824, 250)，同尺度圆形视觉更轻盈、更省主画面空间。"],
  ["默认 FavorCut 品牌角标", "Frame 默认启用 FavorCut 矢量角标（浅底黑+主蓝、深底白+亮蓝），可通过 brand={false} 隐藏或传入自定义图片替换。"],
  ["16:9 画中画联动避让", "右下圆框开启时，主视觉矩阵右界收至 x ≤ 1628px，字幕自动避让至 right: 292px，与圆框保持 36px 呼吸间距。"],
  ["9:16 L 型而非矩形框", "上半区右侧仅需留 60px，下半区右侧才需避让 170px 互动列，把黄金右上区留给画中画圆框。"],
  ["挂链 / 购物袋预留", "抖音/视频号挂载商品锚点或合集条时，底部遮挡会额外抬高 100px，需启用 560px 底部安全区。"],
  ["自动化安全区质检", "渲染后运行 python3 scripts/qa_episode.py <成片.mp4> --pip，自动输出叠加安全区红框的 6 帧拼图。"],
];

const CODE_SNIPPET_16_9 = `import { Frame } from './kit/ui';
import { AdaptiveSubtitle } from './kit/AdaptiveSubtitle';
import { PipVideoLayer, smoothFullAmount } from './kit/PipVideoLayer';
import { ThreePointsDeck } from './kit/layouts';

// 16:9 横屏 (1920×1080)：默认显示右上 FavorCut 角标，右下 196×196 圆框 PiP 联动避让 (x <= 1628)
<Frame brand={true}>
  <ThreePointsDeck safeOpts={{ landscapePip: true }} heading="核心要点" points={points} />
  <PipVideoLayer clips={clips} pipShape="circle" fullAmount={smoothFullAmount(sec, [[0, 6]])} />
  <AdaptiveSubtitle cues={timing.subtitles} pipAmount={1} />
</Frame>`;

const CODE_SNIPPET_9_16 = `import { VERTICAL_SAFE_ZONE } from './kit/theme';
import { Frame } from './kit/ui';
import { AdaptiveSubtitle } from './kit/AdaptiveSubtitle';
import { PipVideoLayer } from './kit/PipVideoLayer';
import { ThreePointsDeck } from './kit/layouts';

// 9:16 竖屏 (1080×1920 · 抖音/TikTok/Shorts L 型安全区)
// 左上安全区默认显示 FavorCut 角标，右上安全区放 196×196 同尺寸圆框 PiP
<Frame brand={true} showSafeGuide={false}>
  <ThreePointsDeck safeOpts={{ verticalPip: true, anchorBar: false }} heading="核心要点" points={points} />
  <PipVideoLayer clips={clips} pipShape="circle" />
  <AdaptiveSubtitle cues={timing.subtitles} anchorBar={false} />
</Frame>`;

/** FavorCut 官方矢量品牌角标：标志性斜切播放键徽标 + FavorCut 双色字标 */
export function FavorCutBrandBadge({ dark = false, onMedia = false, className = "" }) {
  const gradId = useId();
  const iconStart = dark ? "#60A5FA" : "#2563EB";
  const iconEnd = dark ? "#3B82F6" : "#1D4ED8";
  const playFill = dark ? "#141418" : "#FFFFFF";
  const favorFill = dark || onMedia ? "#FFFFFF" : "#19191C";
  const cutFill = dark || onMedia ? "#60A5FA" : "#2563EB";

  return (
    <div
      className={
        "fc-brand-badge " +
        (onMedia ? "is-on-media " : "") +
        (dark ? "is-dark " : "") +
        className
      }
      aria-label="FavorCut 品牌角标"
    >
      <svg
        viewBox="0 0 264 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="FavorCut"
      >
        <defs>
          <linearGradient id={gradId} x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={iconStart} />
            <stop offset="100%" stopColor={iconEnd} />
          </linearGradient>
        </defs>
        {/* 圆角方底 */}
        <rect x="2" y="2" width="60" height="60" rx="15" fill={`url(#${gradId})`} />
        {/* 标志性斜切播放键三块几何体（呼应 favicon） */}
        <path
          d="M21 17.5C21 15.6 23.1 14.4 24.7 15.4L40.4 24.7L21 41.2V17.5Z"
          fill={playFill}
        />
        <path
          d="M44.2 27.1L50.8 31.1C52.3 32 52.3 34.2 50.8 35.1L42.8 39.9L36.7 33.8L44.2 27.1Z"
          fill={playFill}
        />
        <path
          d="M22.8 45.3L33.5 36.2L39.4 42.1L24.8 50.7C23.1 51.7 21 50.5 21 48.5V47.1C21 46.4 21.7 45.8 22.8 45.3Z"
          fill={playFill}
        />
        {/* FavorCut 双色字标 */}
        <text
          x="74"
          y="44.5"
          fontFamily="'FavorCut Sans', 'PingFang SC', -apple-system, BlinkMacSystemFont, sans-serif"
          fontSize="37"
          fontWeight="800"
          letterSpacing="-1.2"
        >
          <tspan fill={favorFill}>Favor</tspan>
          <tspan fill={cutFill}>Cut</tspan>
        </text>
      </svg>
    </div>
  );
}

function SampleContent({ mode, vertical }) {
  if (mode === "compare") {
    return (
      <div className={"layout-lab-comparison " + (vertical ? "is-vertical" : "")}>
        <article className="layout-lab-block layout-lab-block-dark">
          <h2>只看结果</h2>
          <p>
            知道发生了什么
            {!vertical && <br />}
            {vertical ? "，" : ""}却不知道为什么
          </p>
          <strong className="layout-lab-outcome">一个结论</strong>
        </article>
        <article className="layout-lab-block">
          <h2>看见过程</h2>
          <p>
            对象怎样变化
            {!vertical && <br />}
            {vertical ? "，" : ""}结果就怎样成立
          </p>
          <strong className="layout-lab-outcome">
            理解<span>关系</span>
          </strong>
        </article>
      </div>
    );
  }
  if (mode === "cards") {
    const items = vertical
      ? [
          ["01 · 建立对象", "先认出画面在讲什么"],
          ["02 · 发生变化", "用连续动作演出重点"],
          ["03 · 稳定阅读", "严守 L 型安全区零遮挡"],
        ]
      : [
          ["建立对象", "先认出在讲什么"],
          ["发生变化", "演出真正的变化"],
          ["重点聚焦", "让当前重点清楚"],
          ["稳定阅读", "给足读完的时间"],
          ["承接上句", "保留必要上下文"],
          ["接入下句", "把重点自然交接"],
        ];
    return (
      <div className={"layout-lab-card-grid " + (vertical ? "is-vertical" : "")}>
        {items.map(([title, desc], index) => (
          <article
            key={title}
            className={
              "layout-lab-block " + (index === 1 ? "layout-lab-block-dark" : "")
            }
          >
            <strong>{title}</strong>
            <p>{desc}</p>
          </article>
        ))}
      </div>
    );
  }
  return (
    <div className={"layout-lab-reading " + (vertical ? "is-vertical" : "")}>
      <article className="layout-lab-block layout-lab-block-dark layout-lab-main-thought">
        <h2>
          先理解<span>内容</span>
          <br />
          再决定画面
        </h2>
        <p>对象、关系、变化，都来自这一句话</p>
      </article>
      <div className="layout-lab-support">
        <article className="layout-lab-block">
          <h3>把对象放到足够大</h3>
        </article>
        <article className="layout-lab-block">
          <h3>让观众看清楚变化</h3>
        </article>
      </div>
    </div>
  );
}

function DouyinPlatformOverlay({ anchorBar }) {
  const bottomPct =
    ((anchorBar ? V_SAFE.bottomAnchor : V_SAFE.bottom) / V_SAFE.height) * 100;
  return (
    <div className="layout-platform-ui" aria-hidden="true">
      <div className="platform-top">
        <div className="platform-status">
          <span>9:41</span>
          <span>5G 100%</span>
        </div>
        <div className="platform-tabs">
          <span>商城</span>
          <span>关注</span>
          <strong className="active">推荐</strong>
          <span className="platform-search">搜索</span>
        </div>
      </div>

      <div
        className="platform-right-actions"
        style={{
          top: `${(V_SAFE.rightSplitY / V_SAFE.height) * 100 + 1.2}%`,
          bottom: `${bottomPct + 1.2}%`,
        }}
      >
        <div className="platform-avatar">
          <span>FC</span>
          <i>+</i>
        </div>
        <div className="platform-action">
          <span className="platform-dot">♥</span>
          <small>1.2w</small>
        </div>
        <div className="platform-action">
          <span className="platform-dot">💬</span>
          <small>386</small>
        </div>
        <div className="platform-action">
          <span className="platform-dot">★</span>
          <small>2914</small>
        </div>
        <div className="platform-action">
          <span className="platform-dot">↗</span>
          <small>842</small>
        </div>
      </div>

      <div className="platform-bottom" style={{ height: `${bottomPct}%` }}>
        {anchorBar && (
          <div className="platform-anchor-pill">
            <span>合集 / 商品锚点 · 额外占用 100px</span>
          </div>
        )}
        <div className="platform-meta">
          <strong>@FavorCut</strong>
          <p>用 AI Agent 把口播稿做成横竖双版动效视频 #FavorCut #Remotion</p>
          <small>♪ FavorCut 原创科技氛围 BGM - 正在播放</small>
        </div>
        <div className="platform-nav">
          <span className="active">首页</span>
          <span>朋友</span>
          <span className="platform-plus">+</span>
          <span>消息</span>
          <span>我</span>
        </div>
      </div>
    </div>
  );
}

function useSubtitleBounds(stageRef, subtitleRef, shown, text, depsKey) {
  const [bounds, setBounds] = useState(null);
  useLayoutEffect(() => {
    let active = true;
    const measure = () => {
      if (!active) return;
      const stage = stageRef.current?.getBoundingClientRect();
      const box =
        shown && text.trim()
          ? subtitleRef.current?.getBoundingClientRect()
          : null;
      if (!stage || !box || !stage.width || !stage.height) {
        setBounds(null);
        return;
      }
      const next = {
        x: ((box.left - stage.left) / stage.width) * 100,
        y: ((box.top - stage.top) / stage.height) * 100,
        width: (box.width / stage.width) * 100,
        height: (box.height / stage.height) * 100,
      };
      setBounds((prev) =>
        prev &&
        ["x", "y", "width", "height"].every(
          (k) => Math.abs(next[k] - prev[k]) < 0.05,
        )
          ? prev
          : next,
      );
    };
    const observer = new ResizeObserver(measure);
    const stageEl = stageRef.current;
    const subEl = subtitleRef.current;
    const subWrap = subEl?.parentElement;
    if (stageEl) observer.observe(stageEl);
    if (subEl) observer.observe(subEl);
    subWrap?.addEventListener("transitionend", measure);
    document.fonts?.ready.then(measure);
    measure();
    const raf = requestAnimationFrame(measure);
    const timer = setTimeout(measure, 360);
    return () => {
      active = false;
      observer.disconnect();
      subWrap?.removeEventListener("transitionend", measure);
      cancelAnimationFrame(raf);
      clearTimeout(timer);
    };
  }, [stageRef, subtitleRef, shown, text, depsKey]);
  return bounds;
}

export function LayoutPage({ data, children }) {
  const instance = useId();
  const [aspect, setAspect] = useState("9:16");
  const [mode, setMode] = useState("body");
  const [tone, setTone] = useState("light");
  const [subtitleOn, setSubtitleOn] = useState(true);
  const [guides, setGuides] = useState(true);
  const [pipOn, setPipOn] = useState(true);
  const [brandOn, setBrandOn] = useState(true);
  const [anchorBar, setAnchorBar] = useState(false);
  const [platformUI, setPlatformUI] = useState(true);
  const [subtitleText, setSubtitleText] = useState(SHORT_SUBTITLE);
  const [playing, setPlaying] = useState(false);

  const stageRef = useRef(null);
  const subtitleRef = useRef(null);
  const videoRef = useRef(null);
  const requestedMedia = useRef(null);

  const isVertical = aspect === "9:16";
  const vBottomPx = anchorBar ? V_SAFE.bottomAnchor : V_SAFE.bottom;

  const depsKey = `${aspect}|${pipOn}|${anchorBar}|${mode}|${brandOn}`;
  const subtitleBounds = useSubtitleBounds(
    stageRef,
    subtitleRef,
    subtitleOn,
    subtitleText,
    depsKey,
  );

  // 16:9 几何比例（与 9:16 同尺寸的 196×196 右下圆框 PiP，距右边/底边 60px）
  const landscapeTopPct = ((brandOn ? 116 : 88) / 1080) * 100;
  const landscapeBottomPct = subtitleBounds
    ? Math.max(14.5, 100 - subtitleBounds.y + 2)
    : 6.5;
  const landscapeRightPct = pipOn ? (292 / 1920) * 100 : (84 / 1920) * 100;

  // 9:16 几何比例（严格对齐 VERTICAL_SAFE_ZONE）
  const vTopPct = (V_SAFE.top / V_SAFE.height) * 100;
  const vLeftPct = (V_SAFE.left / V_SAFE.width) * 100;
  const vRightUpperPct = (V_SAFE.rightUpper / V_SAFE.width) * 100;
  const vRightLowerPct = (V_SAFE.rightLower / V_SAFE.width) * 100;
  const vSplitYPct = (V_SAFE.rightSplitY / V_SAFE.height) * 100;
  const vBottomPct = (vBottomPx / V_SAFE.height) * 100;
  const vBodyTopPct = ((V_SAFE.top + (pipOn ? 236 : brandOn ? 92 : 36)) / V_SAFE.height) * 100;
  const vBodyBottomPct = ((vBottomPx + (subtitleOn ? 148 : 28)) / V_SAFE.height) * 100;
  const vSubBottomPct = ((vBottomPx + 24) / V_SAFE.height) * 100;

  const mediaItem = useMemo(() => {
    const available =
      data?.items?.filter(
        (item) =>
          !item.hiddenReason &&
          item.reviewStatus !== "remove" &&
          item.previews?.some((preview) => preview.available),
      ) || [];
    return MEDIA_REFERENCES.map((id) =>
      available.find((item) => item.id === id),
    ).find(Boolean);
  }, [data]);
  const media = mediaItem?.previews?.find((preview) => preview.available);
  const mediaIdentity = `${mediaItem?.id || ""}|${media?.videoUrl || ""}|${mediaItem?.reviewStatus || ""}`;

  useEffect(() => {
    const closeOther = (event) => {
      if (event.detail !== instance) {
        videoRef.current?.pause();
        setPlaying(false);
      }
    };
    window.addEventListener("fc-case-open", closeOther);
    return () => window.removeEventListener("fc-case-open", closeOther);
  }, [instance]);

  useEffect(() => {
    videoRef.current?.pause();
    setPlaying(false);
  }, [mediaIdentity, aspect]);

  useEffect(() => {
    if (mode !== "media") {
      setPlaying(false);
      return;
    }
    const video = videoRef.current;
    if (!video) return;
    if (requestedMedia.current !== mediaIdentity) {
      video.pause();
      setPlaying(false);
      return;
    }
    if (playing) video.play().catch(() => setPlaying(false));
    else video.pause();
  }, [mode, playing, mediaIdentity]);

  const togglePlayback = () => {
    if (playing) {
      videoRef.current?.pause();
      setPlaying(false);
      return;
    }
    requestedMedia.current = mediaIdentity;
    window.dispatchEvent(new CustomEvent("fc-case-open", { detail: instance }));
    setPlaying(true);
  };

  const subtitleLabel = subtitleBounds
    ? `实测字幕占用：${Math.round(subtitleBounds.width)}% 宽 × ${Math.round(subtitleBounds.height)}% 高`
    : "当前字幕已关闭";

  const specs = isVertical ? VERTICAL_SPECS : LANDSCAPE_SPECS;

  return (
    <div className="layout-lab">
      <Heading page="layout" />

      <div className="layout-lab-toolbar">
        <Segmented
          label="画幅比例"
          value={aspect}
          onChange={setAspect}
          items={ASPECTS}
        />
        <Segmented
          label="布局示例"
          value={mode}
          onChange={setMode}
          items={MODES}
        />
      </div>

      <section
        className={
          "layout-lab-workbench " + (isVertical ? "is-vertical-bench" : "")
        }
        aria-label="16:9 与 9:16 安全区交互演示"
      >
        <div className="layout-lab-stage-shell">
          <div
            className={
              "layout-lab-stage " +
              (isVertical ? "is-vertical " : "is-landscape ") +
              (tone === "dark" ? "is-dark " : "") +
              (mode === "media" ? "is-media" : "")
            }
            ref={stageRef}
            data-layout-stage
            style={
              isVertical
                ? {
                    "--body-top": `${vBodyTopPct}%`,
                    "--body-right": `${vRightLowerPct + 0.9}%`,
                    "--body-bottom": `${vBodyBottomPct}%`,
                    "--body-left": `${vLeftPct}%`,
                  }
                : {
                    "--body-top": `${landscapeTopPct}%`,
                    "--body-right": `${landscapeRightPct}%`,
                    "--body-bottom": `${landscapeBottomPct}%`,
                    "--body-left": `${(84 / 1920) * 100}%`,
                  }
            }
          >
            {mode === "media" ? (
              media ? (
                <video
                  className="layout-lab-media"
                  ref={videoRef}
                  src={media.videoUrl}
                  poster={media.posterUrl || undefined}
                  muted
                  playsInline
                  preload="metadata"
                  aria-label="铺满画布的真实视觉库素材"
                  onLoadedMetadata={(event) => {
                    event.currentTarget.currentTime = media.start || 0;
                  }}
                  onTimeUpdate={(event) => {
                    if (media.end && event.currentTarget.currentTime >= media.end)
                      event.currentTarget.currentTime = media.start || 0;
                  }}
                  onEnded={() => setPlaying(false)}
                />
              ) : (
                <div className="layout-lab-media-empty">
                  <strong>媒体可铺满 100% 画布</strong>
                  <p>连接视觉库后可在此播放真实预览片段</p>
                </div>
              )
            ) : (
              <div
                className={"layout-lab-composition is-" + mode}
                data-layout-body
              >
                <SampleContent mode={mode} vertical={isVertical} />
              </div>
            )}

            {/* 统一 196×196 圆形画中画层（横屏右下 / 竖屏右上安全区） */}
            {pipOn && (
              <div
                className={
                  "layout-lab-pip is-circle " +
                  (isVertical ? "is-vertical-pip" : "is-landscape-pip")
                }
                aria-label="画中画圆框安全位示意"
              >
                <span className="pip-dot" />
                <strong>PiP 圆框</strong>
                <small>{`${PIP_SIZE}×${PIP_SIZE}`}</small>
              </div>
            )}

            {/* 默认显示的 FavorCut 矢量品牌角标（若当前 16:9 演示视频自带烧录角标则避免重复叠放） */}
            {brandOn &&
              !(
                mode === "media" &&
                !isVertical &&
                media &&
                BAKED_BRAND_MEDIA_IDS.has(mediaItem?.id)
              ) && (
                <FavorCutBrandBadge
                  dark={tone === "dark"}
                  onMedia={mode === "media"}
                  className={isVertical ? "is-vertical-pos" : "is-landscape-pos"}
                />
              )}

            {/* 自适应字幕层 */}
            {subtitleOn && subtitleText.trim() && (
              <div
                className={
                  "layout-lab-subtitle " +
                  (isVertical
                    ? "is-vertical"
                    : pipOn
                      ? "is-landscape-avoid"
                      : "is-landscape-center")
                }
                style={
                  isVertical
                    ? {
                        left: `${vLeftPct}%`,
                        right: `${vRightLowerPct + 0.74}%`,
                        bottom: `${vSubBottomPct}%`,
                      }
                    : undefined
                }
              >
                <span
                  ref={subtitleRef}
                  data-subtitle-box
                  className={guides ? "has-subtitle-guide" : ""}
                >
                  {subtitleText}
                </span>
              </div>
            )}

            {/* 9:16 拟真抖音/TikTok UI 叠加层 */}
            {isVertical && platformUI && (
              <DouyinPlatformOverlay anchorBar={anchorBar} />
            )}

            {/* 安全区与禁区像素标注层 */}
            {guides && (
              <div className="layout-lab-guides" aria-hidden="true">
                <div className="layout-lab-body-guide">
                  <span className="guide-tag guide-tag-blue">
                    {isVertical
                      ? "安全内容区"
                      : pipOn
                        ? "安全内容区 (x ≤ 1628)"
                        : "安全内容区 (1752 × 808)"}
                  </span>
                </div>

                {isVertical ? (
                  <>
                    <div
                      className="safe-zone-forbidden safe-zone-top"
                      style={{ height: `${vTopPct}%` }}
                    >
                      <span>顶部禁区 230px</span>
                    </div>
                    <div
                      className="safe-zone-forbidden safe-zone-left"
                      style={{
                        top: `${vTopPct}%`,
                        bottom: `${vBottomPct}%`,
                        width: `${vLeftPct}%`,
                      }}
                    >
                      <span>60</span>
                    </div>
                    <div
                      className="safe-zone-upper-right"
                      style={{
                        top: `${vTopPct}%`,
                        height: `${vSplitYPct - vTopPct}%`,
                        width: `${vRightUpperPct}%`,
                      }}
                    />
                    <div
                      className="safe-zone-forbidden safe-zone-right-lower"
                      style={{
                        top: `${vSplitYPct}%`,
                        bottom: `${vBottomPct}%`,
                        width: `${vRightLowerPct}%`,
                      }}
                    >
                      <span>170px</span>
                    </div>
                    <div
                      className="safe-zone-forbidden safe-zone-bottom"
                      style={{ height: `${vBottomPct}%` }}
                    >
                      <span>
                        底部禁区 {vBottomPx}px
                        {anchorBar ? "（含锚点/购物袋）" : "（文案/BGM/底栏）"}
                      </span>
                    </div>
                    {brandOn && (
                      <div className="layout-lab-occupied layout-lab-brand-guide is-vertical-brand-guide" />
                    )}
                  </>
                ) : (
                  <>
                    {brandOn && (
                      <div className="layout-lab-occupied layout-lab-brand-guide is-landscape-brand-guide" />
                    )}
                    {pipOn && (
                      <div className="safe-zone-forbidden safe-zone-landscape-pip">
                        <span>PiP 圆框 196×196</span>
                      </div>
                    )}
                  </>
                )}
              </div>
            )}
          </div>

          <div className="layout-lab-caption" aria-live="polite">
            <strong>
              {isVertical
                ? `9:16 竖屏 L 型安全区（底部避让 ${vBottomPx}px，右下互动列避让 170px）`
                : pipOn
                  ? "16:9 横屏 + 右下 196×196 圆框画中画：主内容止于 x ≤ 1628，字幕自动避让"
                  : "16:9 全宽横屏：内容舒展排布，字幕居中"}
            </strong>
            <span>
              {mode === "media" && mediaItem
                ? `真实素材：${mediaItem.label} · ${mediaItem.title}`
                : subtitleLabel}
            </span>
          </div>
        </div>

        {/* 右侧 / 下方控制与参数面板 */}
        <aside className="layout-lab-panel" aria-label="安全区控制面板">
          <div className="layout-panel-card">
            <h2>实时开关</h2>
            <div className="layout-panel-tone">
              <Segmented
                label="画布底色"
                value={tone}
                onChange={setTone}
                items={[
                  ["light", "浅底 #FFFFFF"],
                  ["dark", "深底 #19191C"],
                ]}
              />
            </div>

            <div className="layout-panel-toggles">
              <label>
                <input
                  type="checkbox"
                  checked={guides}
                  onChange={(e) => setGuides(e.target.checked)}
                />
                显示安全区红/蓝标注线
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={pipOn}
                  onChange={(e) => setPipOn(e.target.checked)}
                />
                {isVertical
                  ? "开启右上圆框画中画 (196×196)"
                  : "开启右下圆框画中画 (196×196 · 同竖屏尺寸)"}
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={brandOn}
                  onChange={(e) => setBrandOn(e.target.checked)}
                />
                显示 FavorCut 品牌角标（默认开启）
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={subtitleOn}
                  onChange={(e) => setSubtitleOn(e.target.checked)}
                />
                显示自适应避让字幕
              </label>
              {isVertical && (
                <>
                  <label>
                    <input
                      type="checkbox"
                      checked={platformUI}
                      onChange={(e) => setPlatformUI(e.target.checked)}
                    />
                    叠加抖音 / TikTok 拟真遮罩
                  </label>
                  <label className="layout-toggle-accent">
                    <input
                      type="checkbox"
                      checked={anchorBar}
                      onChange={(e) => setAnchorBar(e.target.checked)}
                    />
                    挂载锚点 / 购物袋（底部禁区 460 → 560px）
                  </label>
                </>
              )}
            </div>

            {mode === "media" && media && (
              <button className="layout-lab-play" onClick={togglePlayback}>
                {playing ? "暂停真实素材预览" : "播放真实素材预览"}
              </button>
            )}
          </div>

          <div className="layout-panel-card">
            <label className="layout-subtitle-label" htmlFor="layout-subtitle-text">
              <strong>测试字幕长度避让</strong>
              <span>观察黑框换行与正文安全间距变化</span>
            </label>
            <textarea
              id="layout-subtitle-text"
              aria-label="布局示例字幕"
              value={subtitleText}
              maxLength={90}
              rows={2}
              onChange={(event) => setSubtitleText(event.target.value)}
            />
            <div className="layout-lab-subtitle-actions">
              <div>
                <button onClick={() => setSubtitleText(SHORT_SUBTITLE)}>
                  短句
                </button>
                <button onClick={() => setSubtitleText(LONG_SUBTITLE)}>
                  长句
                </button>
              </div>
              <output aria-label="实际字幕占用">{subtitleLabel}</output>
            </div>
          </div>

          <div className="layout-panel-card layout-legend-card">
            <h2>图例说明</h2>
            <div className="layout-legend-items">
              <div>
                <span className="legend-dot legend-forbidden" />
                <span>红色区域：平台遮挡 / 画中画圆框避让区</span>
              </div>
              <div>
                <span className="legend-dot legend-safe" />
                <span>蓝色虚线：主视觉与文字安全排布区</span>
              </div>
              <div>
                <span className="legend-dot legend-sub" />
                <span>蓝色实线：FavorCut 角标与当前字幕真实占用</span>
              </div>
            </div>
          </div>
        </aside>
      </section>

      {/* 精确坐标参数表 */}
      <section className="layout-spec-section" aria-label="安全区像素坐标规范">
        <div className="layout-spec-head">
          <h2>
            {isVertical
              ? "9:16 竖屏 L 型安全区精确坐标（1080×1920）"
              : "16:9 横屏安全区精确坐标（1920×1080）"}
          </h2>
          <span>
            代码事实源：<code>skills/favorcut-video/templates/component-kit/src/kit/theme.ts</code>
          </span>
        </div>
        <div className="layout-spec-table-wrap">
          <table className="layout-spec-table">
            <thead>
              <tr>
                <th>区域</th>
                <th>尺寸 / 坐标范围</th>
                <th>避让与排布说明</th>
              </tr>
            </thead>
            <tbody>
              {specs.map(([zone, coords, desc]) => (
                <tr key={zone}>
                  <td><strong>{zone}</strong></td>
                  <td><code>{coords}</code></td>
                  <td>{desc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 可直接复制的 Remotion 代码示例 */}
      <section className="layout-code-section" aria-label="Remotion 调用代码">
        <h2>在 Remotion 中直接复用</h2>
        <Code value={isVertical ? CODE_SNIPPET_9_16 : CODE_SNIPPET_16_9} />
      </section>

      {/* 核心排布原则（保留完整规范内容） */}
      <section className="layout-principles-section" aria-label="布局与安全区核心规范">
        <h2>布局与安全区检查准则</h2>
        <dl className="guideline-rows">
          {LAYOUT_GUIDELINES.map(([title, body]) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{body}</dd>
            </div>
          ))}
        </dl>
      </section>

      {children}
    </div>
  );
}

export default LayoutPage;

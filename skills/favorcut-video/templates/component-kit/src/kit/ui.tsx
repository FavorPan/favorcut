// FavorCut 共享表面与基元：黑白实体 + 经典科技蓝 (#2563EB / #60A5FA)，兼容 16:9 横屏与 9:16 竖屏
import React, { CSSProperties, useLayoutEffect } from 'react';
import {
  AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, cancelRender, continueRender,
  delayRender, staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';
import { S, VERTICAL_SAFE_ZONE, mix } from './theme';

export const useT = () => useCurrentFrame() / useVideoConfig().fps;

let fontsReady: Promise<void> | undefined;
const FACES: [string, number, string[]][] = [
  [S.body, 500, ['fonts/MiSans-Medium.otf']],
  [S.body, 600, ['fonts/MiSans-Semibold.otf']],
  [S.body, 900, ['fonts/MiSans-Heavy.otf']],
  [S.display, 400, ['fonts/RuiZi.ttf']],
  [S.mono, 600, ['fonts/SourceCodePro-Semibold.ttf', 'fonts/SourceCodePro-Semibold.otf']],
  [S.kai, 400, ['fonts/LXGWWenKai-Regular.ttf']],
];
export function Fonts() {
  useLayoutEffect(() => {
    const handle = delayRender('FavorCut local font files');
    fontsReady ??= Promise.all(FACES.map(async ([family, weight, paths]) => {
      let lastErr: unknown;
      for (const path of paths) {
        try {
          const face = new FontFace(family, `url(${staticFile(path)})`, { weight: String(weight) });
          await face.load();
          (document.fonts as unknown as { add: (f: FontFace) => void }).add(face);
          return;
        } catch (err) {
          lastErr = err;
        }
      }
      throw lastErr;
    })).then(() => undefined);
    fontsReady.then(() => continueRender(handle)).catch((e) => cancelRender(e));
  }, []);
  return null;
}

// 默认 FavorCut 品牌角标：标志性斜切播放键徽标 + 双色字标（16:9 右上角，9:16 顶部安全区左侧）；传 src 时可替换为自定义 PNG
export function Brand({ dark = false, vertical = false, src }: { dark?: boolean; vertical?: boolean; src?: string }) {
  const gradId = React.useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const pos: CSSProperties = vertical
    ? { left: VERTICAL_SAFE_ZONE.left, top: VERTICAL_SAFE_ZONE.top + 20, width: 220, height: 54 }
    : { right: 60, top: 36, width: 260, height: 64 };

  if (src) {
    return (
      <Img
        src={staticFile(src)}
        style={{ position: 'absolute', ...pos, objectFit: 'contain', zIndex: 900 }}
      />
    );
  }

  const iconStart = dark ? S.accentDark : S.accent;
  const iconEnd = dark ? '#3B82F6' : '#1D4ED8';
  const playFill = dark ? '#141418' : '#FFFFFF';
  const favorFill = dark ? '#FFFFFF' : S.ink;
  const cutFill = dark ? S.accentDark : S.accent;

  return (
    <div style={{ position: 'absolute', ...pos, zIndex: 900, pointerEvents: 'none' }}>
      <svg width="100%" height="100%" viewBox="0 0 264 64" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id={`fc-g-${gradId}`} x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor={iconStart} />
            <stop offset="100%" stopColor={iconEnd} />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="60" height="60" rx="15" fill={`url(#fc-g-${gradId})`} />
        <path d="M21 17.5C21 15.6 23.1 14.4 24.7 15.4L40.4 24.7L21 41.2V17.5Z" fill={playFill} />
        <path d="M44.2 27.1L50.8 31.1C52.3 32 52.3 34.2 50.8 35.1L42.8 39.9L36.7 33.8L44.2 27.1Z" fill={playFill} />
        <path d="M22.8 45.3L33.5 36.2L39.4 42.1L24.8 50.7C23.1 51.7 21 50.5 21 48.5V47.1C21 46.4 21.7 45.8 22.8 45.3Z" fill={playFill} />
        <text x="74" y="44.5" fontFamily={S.body} fontSize="37" fontWeight="900" letterSpacing="-1.2">
          <tspan fill={favorFill}>Favor</tspan>
          <tspan fill={cutFill}>Cut</tspan>
        </text>
      </svg>
    </div>
  );
}

// 开发调试用 9:16 抖音 L 型安全区辅助线
export function VerticalSafeGuide() {
  const z = VERTICAL_SAFE_ZONE;
  return <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none', zIndex: 950 }}>
    <div style={{ position: 'absolute', top: 0, left: 0, right: 0, height: z.top, borderBottom: '2px dashed #ef4444', background: 'rgba(239,68,68,0.08)' }} />
    <div style={{ position: 'absolute', top: z.rightSplitY, right: 0, width: z.rightLower, bottom: z.bottom, borderLeft: '2px dashed #ef4444', borderTop: '2px dashed #ef4444', background: 'rgba(239,68,68,0.08)' }} />
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: z.bottom, borderTop: '2px dashed #ef4444', background: 'rgba(239,68,68,0.08)' }} />
  </div>;
}

// 兼容 16:9 (1920×1080) 与 9:16 (1080×1920) 的逻辑舞台；brand 默认 true（显示 FavorCut 角标，传 brand={false} 可隐藏）
export function Frame({ children, brand = true, brandSrc, dark = false, background, showSafeGuide = false }: {
  children: React.ReactNode; brand?: boolean; brandSrc?: string; dark?: boolean; background?: string; showSafeGuide?: boolean;
}) {
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const stageW = isVertical ? 1080 : 1920;
  const stageH = isVertical ? 1920 : 1080;
  return <AbsoluteFill style={{
    background: background ?? (dark ? S.dark : '#fff'), overflow: 'hidden', fontFamily: S.body,
    fontWeight: 500, fontSynthesis: 'none', color: dark ? '#fff' : S.ink,
  }}>
    <Fonts />
    <div style={{ position: 'absolute', width: stageW, height: stageH, transform: `scale(${width / stageW})`, transformOrigin: '0 0', overflow: 'hidden' }}>
      {children}
      {brand && <Brand dark={dark} vertical={isVertical} src={brandSrc} />}
      {isVertical && showSafeGuide && <VerticalSafeGuide />}
    </div>
  </AbsoluteFill>;
}

export type Box = { x: number; y: number; w: number; h: number };
export const abs = ({ x, y, w, h }: Box): CSSProperties => ({ position: 'absolute', left: x, top: y, width: w, height: h });
export const between = (a: Box, b: Box, t: number): Box => ({ x: mix(a.x, b.x, t), y: mix(a.y, b.y, t), w: mix(a.w, b.w, t), h: mix(a.h, b.h, t) });
export const center: CSSProperties = { display: 'flex', alignItems: 'center', justifyContent: 'center' };

export function Surface({ box, dark = false, radius = S.radius, shadow = S.shadow, style, children }: {
  box: Box; dark?: boolean; radius?: number; shadow?: string; style?: CSSProperties; children?: React.ReactNode;
}) {
  return <div style={{
    ...abs(box), background: dark ? S.dark : '#fff', color: dark ? '#fff' : S.ink, border: 'none',
    borderRadius: radius, boxShadow: shadow, overflow: 'hidden', ...style,
  }}>{children}</div>;
}

export function Pill({ box, dark = true, shadow = S.capsuleShadow, style, children }: {
  box: Box; dark?: boolean; shadow?: string; style?: CSSProperties; children?: React.ReactNode;
}) {
  return <Surface box={box} dark={dark} radius={Math.min(box.w, box.h) / 2} shadow={shadow} style={{ ...center, ...style }}>{children}</Surface>;
}

// 深色 Mac 窗口（体 #212123，栏 #161618，三点 #2563EB/#aaa/#eee）
export function MacWindow({ box, light = false, bar = 90, radius = 36, shadow, style, children, title }: {
  box: Box; light?: boolean; bar?: number; radius?: number; shadow?: string; style?: CSSProperties; children?: React.ReactNode; title?: string;
}) {
  const dot = Math.round(bar * 0.267);
  return <div style={{
    ...abs(box), borderRadius: radius, overflow: 'hidden', background: light ? '#fff' : S.windowBody,
    boxShadow: shadow ?? (light ? S.shadow : S.windowShadow), ...style,
  }}>
    <div style={{ height: bar, background: light ? '#f4f4f6' : S.windowBar, display: 'flex', alignItems: 'center', gap: dot, paddingLeft: bar * 0.63, position: 'relative' }}>
      {[S.accent, '#aaa', light ? '#ddd' : '#eee'].map((c) => <span key={c} style={{ width: dot, height: dot, borderRadius: dot, background: c }} />)}
      {title && <div style={{ position: 'absolute', left: 0, right: 0, textAlign: 'center', fontSize: bar * 0.36, color: light ? S.muted : '#8d8d93', fontWeight: 500 }}>{title}</div>}
    </div>
    <div style={{ position: 'absolute', left: 0, top: bar, right: 0, bottom: 0 }}>{children}</div>
  </div>;
}

export function Media({ src, box, radius = S.radius, fit = 'cover', start = 0, style, objectPosition }: {
  src: string; box: Box; radius?: number; fit?: 'cover' | 'contain'; start?: number; style?: CSSProperties; objectPosition?: string;
}) {
  const { fps } = useVideoConfig();
  const image = /\.(png|jpe?g|webp)$/i.test(src);
  const inner: CSSProperties = { width: '100%', height: '100%', objectFit: fit, objectPosition, display: 'block' };
  return <div style={{ ...abs(box), borderRadius: radius, overflow: 'hidden', ...style }}>
    {image ? <Img src={staticFile(src)} style={inner} /> : <OffthreadVideo muted src={staticFile(src)} startFrom={Math.round(start * fps)} style={inner} />}
  </div>;
}

export function Cursor({ x, y, scale = 1, press = 0, style }: { x: number; y: number; scale?: number; press?: number; style?: CSSProperties }) {
  return <svg width={65 * scale} height={80 * scale} viewBox="0 0 52 64" style={{
    position: 'absolute', left: x, top: y, filter: 'drop-shadow(0 4px 5px #0003)', transform: `scale(${1 - 0.12 * press})`, transformOrigin: '10% 5%', zIndex: 800, ...style,
  }}>
    <path d="M5 3 L5 50 L17 38 L27 60 L37 55 L27 34 L44 34 Z" fill="#171719" stroke="#fff" strokeWidth="3" strokeLinejoin="round" />
  </svg>;
}

// 点击反馈：蓝色扩散环（深/浅底按承载面取色）
export function ClickRing({ x, y, t, at, dark = false }: { x: number; y: number; t: number; at: number; dark?: boolean }) {
  const v = Math.max(0, Math.min(1, (t - at) / 0.45));
  if (v <= 0 || v >= 1) return null;
  const r = 18 + 52 * v;
  return <div style={{
    position: 'absolute', left: x - r, top: y - r, width: r * 2, height: r * 2, borderRadius: r,
    border: `${6 * (1 - v) + 1}px solid ${dark ? S.accentDark : S.accent}`, opacity: 1 - v, zIndex: 790,
  }} />;
}

const SFX_SWAP: Record<string, string> = { gather: 'woosh', scroll: 'whoosh-short', ding: 'pop', notify: 'pop' };
export function Sfx({ name: asked, at, volume = 0.5, duration = 60, keep = false }: { name: string; at: number; volume?: number; duration?: number; keep?: boolean }) {
  const { fps } = useVideoConfig();
  const name = keep ? asked : SFX_SWAP[asked] ?? asked;
  return <Sequence from={Math.round(at * fps)} durationInFrames={Math.max(1, Math.round(duration * fps / 60))} layout="none">
    <Audio src={staticFile(`sfx/${name}.wav`)} volume={volume} />
  </Sequence>;
}

export const textBase = (size: number, weight = 900, family: string = S.body): CSSProperties => ({
  fontFamily: family, fontWeight: weight, fontSize: size, lineHeight: 1.16, fontSynthesis: 'none', whiteSpace: 'nowrap',
});

export type Enter = 'cut' | 'fade' | 'rise' | 'grow';
export type Exit = 'none' | 'recede' | 'fade' | 'cut' | 'slide-left' | 'slide-up';
export type HandoffProps = { enter?: Enter; exit?: Exit; exitAt?: number };

export function Handoff({ enter = 'cut', exit = 'none', enterAt = 0, enterDur = 0.45, exitAt, exitDur = 0.5, children }: {
  enter?: Enter; exit?: Exit; enterAt?: number; enterDur?: number; exitAt?: number; exitDur?: number; children: React.ReactNode;
}) {
  const t = useT();
  const { durationInFrames, fps, width, height } = useVideoConfig();
  const isVertical = height > width;
  const at = exitAt ?? durationInFrames / fps - exitDur;
  const v = enter === 'cut' ? 1 : Math.max(0, Math.min(1, (t - enterAt) / enterDur));
  const e = 1 - Math.pow(1 - v, 3);
  const x = exit === 'none' ? 0 : exit === 'cut' ? (t >= at ? 1 : 0) : Math.max(0, Math.min(1, (t - at) / exitDur));
  const xs = x * x * (3 - 2 * x);
  let opacity = enter === 'cut' ? 1 : e;
  let transform = '';
  let filter = '';
  if (enter === 'rise') transform += `translateY(${(1 - e) * 40}px) `;
  if (enter === 'grow') transform += `scale(${mix(0.94, 1, e)}) `;
  if (exit === 'recede') { transform += `scale(${mix(1, 0.92, xs)}) `; filter = `blur(${xs * 14}px)`; opacity *= 1 - xs; }
  if (exit === 'fade' || exit === 'cut') opacity *= 1 - xs;
  if (exit === 'slide-left') transform += `translateX(${-xs * (isVertical ? 800 : 1100)}px) `;
  if (exit === 'slide-up') transform += `translateY(${-xs * (isVertical ? 1000 : 700)}px) `;
  if (exit === 'slide-left' || exit === 'slide-up') opacity *= 1 - xs * 0.9;
  const origin = isVertical ? '540px 960px' : '960px 540px';
  return <div style={{ position: 'absolute', inset: 0, opacity, transform: transform || undefined, filter: filter || undefined, transformOrigin: origin }}>{children}</div>;
}

export type SpotRect = { x: number; y: number; w: number; h: number };
export function Spotlight({ rects, amount, dim = 0.6, pad = 10, radius = 14, feather = 8, id }: {
  rects: SpotRect[]; amount: number; dim?: number; pad?: number; radius?: number; feather?: number; id?: string;
}) {
  const uid = React.useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const mid = id ?? `spot-${uid}`;
  if (amount <= 0.001 || rects.length === 0) return null;
  const big = 100000;
  return <svg width={1} height={1} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', pointerEvents: 'none' }}>
    <defs>
      <filter id={`${mid}-f`} x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation={feather} /></filter>
      <mask id={`${mid}-m`} maskUnits="userSpaceOnUse" x={-big} y={-big} width={big * 2} height={big * 2}>
        <rect x={-big} y={-big} width={big * 2} height={big * 2} fill="white" />
        <g filter={`url(#${mid}-f)`}>
          {rects.map((r, i) => <rect key={i} x={r.x - pad} y={r.y - pad} width={r.w + pad * 2} height={r.h + pad * 2} rx={radius} fill="black" />)}
        </g>
      </mask>
    </defs>
    <rect x={-big} y={-big} width={big * 2} height={big * 2} fill="#000" opacity={dim * Math.min(1, amount)} mask={`url(#${mid}-m)`} />
  </svg>;
}

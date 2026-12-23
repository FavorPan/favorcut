// FavorCut 首批双画幅高频响应母版原语（16:9 横屏 1920×1080 ↔ 9:16 竖屏 1080×1920 L 型安全区）
import React from 'react';
import { useVideoConfig } from 'remotion';
import { S, VERTICAL_SAFE_ZONE, accentOn, inkOn, mix, settle, typed } from './theme';
import { type Box, MacWindow, Surface, abs, useT } from './ui';

export type SafeBoxOptions = {
  /** 16:9 是否避让右下角画中画 */
  landscapePip?: boolean;
  /** 9:16 是否避让顶部右侧画中画 */
  verticalPip?: boolean;
  /** 9:16 是否挂载商品锚点/购物袋（底部安全区 560px） */
  anchorBar?: boolean;
  /** 是否预留底部字幕空间（默认 true） */
  subtitleReserve?: boolean;
  /** 是否预留顶部默认 FavorCut 品牌角标空间（默认 true） */
  brandReserve?: boolean;
};

/** 计算当前画幅下的绝对安全主内容区 Box */
export function safeContentBox(isVertical: boolean, opts: SafeBoxOptions = {}): Box {
  const {
    landscapePip = false,
    verticalPip = false,
    anchorBar = false,
    subtitleReserve = true,
    brandReserve = true,
  } = opts;
  if (isVertical) {
    const top = VERTICAL_SAFE_ZONE.top + (verticalPip ? 236 : brandReserve ? 96 : 36);
    const left = VERTICAL_SAFE_ZONE.left;
    const right = VERTICAL_SAFE_ZONE.rightLower + 10;
    const bottom = (anchorBar ? 560 : VERTICAL_SAFE_ZONE.bottom) + (subtitleReserve ? 148 : 28);
    return {
      x: left,
      y: top,
      w: VERTICAL_SAFE_ZONE.width - left - right,
      h: VERTICAL_SAFE_ZONE.height - top - bottom,
    };
  }
  const left = 84;
  const top = brandReserve ? 116 : 88;
  const right = landscapePip ? 292 : 84;
  const bottom = subtitleReserve ? 156 : 72;
  return {
    x: left,
    y: top,
    w: 1920 - left - right,
    h: 1080 - top - bottom,
  };
}

/** 1. StageSplit：16:9 左右分栏 ↔ 9:16 上下安全区堆叠 */
export const StageSplit: React.FC<{
  primary: React.ReactNode;
  secondary: React.ReactNode;
  ratio?: number;
  gap?: number;
  safeOpts?: SafeBoxOptions;
}> = ({ primary, secondary, ratio = 1.15, gap, safeOpts }) => {
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const box = safeContentBox(isVertical, safeOpts);
  const g = gap ?? (isVertical ? 28 : 36);

  return (
    <div
      style={{
        ...abs(box),
        display: 'grid',
        gridTemplateColumns: isVertical ? '1fr' : `${ratio}fr 1fr`,
        gridTemplateRows: isVertical ? `${ratio}fr 1fr` : '1fr',
        gap: g,
      }}
    >
      <div style={{ position: 'relative', minWidth: 0, minHeight: 0 }}>{primary}</div>
      <div style={{ position: 'relative', minWidth: 0, minHeight: 0 }}>{secondary}</div>
    </div>
  );
};

/** 2. HeroTitleCard：双画幅开场/章节主视觉卡片 */
export const HeroTitleCard: React.FC<{
  eyebrow?: string;
  headline: string;
  accentWord?: string;
  subline?: string;
  dark?: boolean;
  delay?: number;
  safeOpts?: SafeBoxOptions;
}> = ({ eyebrow, headline, accentWord, subline, dark = false, delay = 0, safeOpts }) => {
  const t = useT();
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const box = safeContentBox(isVertical, safeOpts);

  const e0 = settle(t, delay, 0.55);
  const e1 = settle(t, delay + 0.14, 0.6);
  const e2 = settle(t, delay + 0.28, 0.55);

  const parts = accentWord && headline.includes(accentWord) ? headline.split(accentWord) : null;
  const accent = accentOn(dark);

  return (
    <div
      style={{
        ...abs(box),
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: isVertical ? 'flex-start' : 'center',
        textAlign: isVertical ? 'left' : 'center',
        gap: isVertical ? 26 : 30,
      }}
    >
      {eyebrow && (
        <div
          style={{
            opacity: e0,
            transform: `translateY(${(1 - e0) * 18}px)`,
            padding: isVertical ? '10px 22px' : '12px 28px',
            borderRadius: 999,
            background: dark ? '#ffffff' : S.dark,
            color: dark ? S.ink : '#ffffff',
            fontFamily: S.mono,
            fontSize: isVertical ? 24 : 26,
            fontWeight: 600,
            letterSpacing: '0.03em',
            boxShadow: S.shadow,
          }}
        >
          {eyebrow}
        </div>
      )}

      <div
        style={{
          opacity: e1,
          transform: `translateY(${(1 - e1) * 28}px)`,
          fontFamily: S.body,
          fontWeight: 900,
          fontSize: isVertical ? 72 : 92,
          lineHeight: 1.18,
          letterSpacing: '-0.02em',
          color: inkOn(dark),
          maxWidth: isVertical ? '100%' : 1480,
          whiteSpace: 'pre-wrap',
        }}
      >
        {parts ? (
          <>
            {parts[0]}
            <span style={{ color: accent }}>{accentWord}</span>
            {parts.slice(1).join(accentWord)}
          </>
        ) : (
          headline
        )}
      </div>

      {subline && (
        <div
          style={{
            opacity: e2,
            transform: `translateY(${(1 - e2) * 18}px)`,
            fontFamily: S.body,
            fontWeight: 500,
            fontSize: isVertical ? 34 : 38,
            lineHeight: 1.48,
            color: dark ? '#c4c4cc' : S.muted,
            maxWidth: isVertical ? '100%' : 1180,
          }}
        >
          {subline}
        </div>
      )}
    </div>
  );
};

export type DeckPoint = {
  tag: string;
  title: string;
  detail: string;
};

/** 3. ThreePointsDeck：16:9 三列要点卡 ↔ 9:16 三行安全区堆叠卡 */
export const ThreePointsDeck: React.FC<{
  heading?: string;
  points: readonly DeckPoint[];
  activeIndex?: number;
  delays?: readonly number[];
  safeOpts?: SafeBoxOptions;
}> = ({ heading, points, activeIndex = -1, delays, safeOpts }) => {
  const t = useT();
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const box = safeContentBox(isVertical, safeOpts);

  return (
    <div style={{ ...abs(box), display: 'flex', flexDirection: 'column', gap: isVertical ? 24 : 34 }}>
      {heading && (
        <div
          style={{
            fontFamily: S.body,
            fontWeight: 900,
            fontSize: isVertical ? 46 : 54,
            lineHeight: 1.2,
            color: S.ink,
          }}
        >
          {heading}
        </div>
      )}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: isVertical ? '1fr' : `repeat(${Math.max(1, points.length)}, minmax(0, 1fr))`,
          gridTemplateRows: isVertical ? `repeat(${Math.max(1, points.length)}, minmax(0, 1fr))` : '1fr',
          gap: isVertical ? 20 : 28,
        }}
      >
        {points.map((pt, i) => {
          const d = delays?.[i] ?? i * 0.22;
          const v = settle(t, d, 0.55);
          const highlighted = i === activeIndex;
          return (
            <div
              key={pt.title}
              style={{
                opacity: v,
                transform: `translateY(${(1 - v) * 28}px) scale(${highlighted ? 1.015 : 1})`,
                background: highlighted ? S.dark : '#ffffff',
                color: highlighted ? '#ffffff' : S.ink,
                borderRadius: S.radius,
                boxShadow: highlighted ? S.capsuleShadow : S.shadow,
                padding: isVertical ? '26px 28px' : '38px 34px',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                gap: 14,
              }}
            >
              <div
                style={{
                  fontFamily: S.mono,
                  fontWeight: 600,
                  fontSize: isVertical ? 22 : 24,
                  color: accentOn(highlighted),
                }}
              >
                {pt.tag}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ fontFamily: S.body, fontWeight: 900, fontSize: isVertical ? 36 : 42, lineHeight: 1.22 }}>
                  {pt.title}
                </div>
                <div
                  style={{
                    fontFamily: S.body,
                    fontWeight: 500,
                    fontSize: isVertical ? 26 : 28,
                    lineHeight: 1.48,
                    color: highlighted ? '#d4d4dc' : S.muted,
                  }}
                >
                  {pt.detail}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export type CompareSide = {
  label: string;
  title: string;
  bullets: readonly string[];
  verdict: string;
  dark?: boolean;
};

/** 4. CompareCards：16:9 左右对比 ↔ 9:16 上下对比 */
export const CompareCards: React.FC<{
  left: CompareSide;
  right: CompareSide;
  delay?: number;
  safeOpts?: SafeBoxOptions;
}> = ({ left, right, delay = 0, safeOpts }) => {
  const t = useT();
  const { width, height } = useVideoConfig();
  const isVertical = height > width;

  const renderCard = (side: CompareSide, idx: number) => {
    const v = settle(t, delay + idx * 0.2, 0.55);
    const isDark = Boolean(side.dark);
    return (
      <div
        style={{
          height: '100%',
          boxSizing: 'border-box',
          opacity: v,
          transform: `translateY(${(1 - v) * 26}px)`,
          background: isDark ? S.dark : '#ffffff',
          color: isDark ? '#ffffff' : S.ink,
          borderRadius: S.radius,
          boxShadow: isDark ? S.capsuleShadow : S.shadow,
          padding: isVertical ? '28px 30px' : '42px 44px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: 16,
        }}
      >
        <div>
          <div style={{ fontFamily: S.mono, fontWeight: 600, fontSize: isVertical ? 22 : 24, color: accentOn(isDark) }}>
            {side.label}
          </div>
          <div style={{ marginTop: 10, fontFamily: S.body, fontWeight: 900, fontSize: isVertical ? 40 : 48, lineHeight: 1.2 }}>
            {side.title}
          </div>
          <div style={{ marginTop: 18, display: 'flex', flexDirection: 'column', gap: 10 }}>
            {side.bullets.map((b) => (
              <div
                key={b}
                style={{
                  fontFamily: S.body,
                  fontWeight: 500,
                  fontSize: isVertical ? 26 : 30,
                  lineHeight: 1.45,
                  color: isDark ? '#d4d4dc' : S.muted,
                }}
              >
                · {b}
              </div>
            ))}
          </div>
        </div>
        <div
          style={{
            fontFamily: S.body,
            fontWeight: 900,
            fontSize: isVertical ? 30 : 34,
            color: accentOn(isDark),
          }}
        >
          {side.verdict}
        </div>
      </div>
    );
  };

  return <StageSplit primary={renderCard(left, 0)} secondary={renderCard(right, 1)} ratio={1} safeOpts={safeOpts} />;
};

/** 5. MetricCallout：大数字指标卡 + 辅助对照条 */
export const MetricCallout: React.FC<{
  label: string;
  value: string;
  unit?: string;
  caption: string;
  bars?: readonly { name: string; pct: number; highlight?: boolean }[];
  dark?: boolean;
  delay?: number;
  safeOpts?: SafeBoxOptions;
}> = ({ label, value, unit, caption, bars = [], dark = false, delay = 0, safeOpts }) => {
  const t = useT();
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const box = safeContentBox(isVertical, safeOpts);
  const v = settle(t, delay, 0.6);

  return (
    <Surface
      box={box}
      dark={dark}
      style={{
        padding: isVertical ? '38px 34px' : '54px 64px',
        boxSizing: 'border-box',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        opacity: v,
        transform: `translateY(${(1 - v) * 24}px)`,
      }}
    >
      <div>
        <div style={{ fontFamily: S.mono, fontWeight: 600, fontSize: isVertical ? 24 : 26, color: accentOn(dark) }}>
          {label}
        </div>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 14, marginTop: 12 }}>
          <span
            style={{
              fontFamily: S.body,
              fontWeight: 900,
              fontSize: isVertical ? 112 : 148,
              lineHeight: 1.02,
              color: accentOn(dark),
            }}
          >
            {value}
          </span>
          {unit && (
            <span style={{ fontFamily: S.body, fontWeight: 900, fontSize: isVertical ? 40 : 48, color: inkOn(dark) }}>
              {unit}
            </span>
          )}
        </div>
        <div
          style={{
            marginTop: 14,
            fontFamily: S.body,
            fontWeight: 500,
            fontSize: isVertical ? 30 : 34,
            lineHeight: 1.45,
            color: dark ? '#c4c4cc' : S.muted,
          }}
        >
          {caption}
        </div>
      </div>

      {bars.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: isVertical ? 16 : 20, marginTop: 24 }}>
          {bars.map((bar, idx) => {
            const pBar = settle(t, delay + 0.25 + idx * 0.14, 0.55);
            const pct = Math.max(4, Math.min(100, bar.pct)) * pBar;
            return (
              <div key={bar.name} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: isVertical ? 24 : 26, fontWeight: 600 }}>
                  <span>{bar.name}</span>
                  <span style={{ color: bar.highlight ? accentOn(dark) : S.muted }}>{Math.round(mix(0, bar.pct, pBar))}%</span>
                </div>
                <div style={{ height: isVertical ? 16 : 20, borderRadius: 999, background: dark ? '#2c2c30' : '#ececf0', overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${pct}%`,
                      height: '100%',
                      borderRadius: 999,
                      background: bar.highlight ? accentOn(dark) : dark ? '#71717a' : S.ink,
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Surface>
  );
};

/** 6. TerminalShowcase：深色 MacWindow 代码/命令行逐行打字演示 */
export const TerminalShowcase: React.FC<{
  title?: string;
  lines: readonly { text: string; accent?: boolean; start?: number; duration?: number }[];
  safeOpts?: SafeBoxOptions;
}> = ({ title = 'favorcut — zsh', lines, safeOpts }) => {
  const t = useT();
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const box = safeContentBox(isVertical, safeOpts);

  return (
    <MacWindow box={box} title={title} bar={isVertical ? 64 : 76} radius={isVertical ? 26 : 34}>
      <div
        style={{
          padding: isVertical ? '28px 26px' : '40px 46px',
          display: 'flex',
          flexDirection: 'column',
          gap: isVertical ? 18 : 22,
          fontFamily: S.mono,
          fontSize: isVertical ? 24 : 30,
          lineHeight: 1.5,
          color: '#f4f4f6',
        }}
      >
        {lines.map((line, i) => {
          const a = line.start ?? i * 0.55;
          const b = a + (line.duration ?? 0.65);
          const shown = t < a ? '' : typed(line.text, t, a, b);
          if (!shown) return null;
          return (
            <div key={i} style={{ color: line.accent ? S.accentDark : '#f4f4f6', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
              {shown}
            </div>
          );
        })}
      </div>
    </MacWindow>
  );
};

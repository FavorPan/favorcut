// FavorCut 自适应双画幅字幕：自动兼容 16:9 横屏（支持右下画中画避让）与 9:16 竖屏（抖音/TikTok/Shorts L 型安全区）
import React, { useLayoutEffect, useRef, useState } from 'react';
import { continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { S, VERTICAL_SAFE_ZONE, mix } from './theme';

export type SubtitleCue = {
  startSeconds: number;
  endSeconds: number;
  text: string;
};

const SMILEY_FAMILY = 'FavorCutSmileySans';
let smileyLoadPromise: Promise<boolean> | undefined;

function loadSmileyFont(fontFile: string): Promise<boolean> {
  if (smileyLoadPromise) return smileyLoadPromise;
  smileyLoadPromise = (async () => {
    try {
      const face = new FontFace(SMILEY_FAMILY, `url(${staticFile(fontFile)})`);
      await face.load();
      (document.fonts as FontFaceSet & { add: (font: FontFace) => void }).add(face);
      return true;
    } catch {
      return false;
    }
  })();
  return smileyLoadPromise;
}

export type AdaptiveSubtitleProps = {
  cues: SubtitleCue[];
  /** 16:9 模式下右侧画中画出现程度 (0 = 居中全宽，1 = 左移避让右侧小窗) */
  pipAmount?: number;
  /** 16:9 模式下右侧避让像素（默认 292，留足 196×196 右下圆框与 36px 安全间距） */
  pipAvoidRight?: number;
  /** 16:9 模式下距离底边像素（默认 32） */
  bottom?: number;
  /** 9:16 模式下是否挂载商品锚点/购物袋（底部安全区从 460px 抬升至 560px） */
  anchorBar?: boolean;
  /** 深色背景微调字幕底板透明度 */
  darkBg?: boolean;
  /** 优先使用得意黑字体（缺少字体文件时自动回退 MiSans） */
  useSmileyFont?: boolean;
  /** 得意黑字体在 public/ 中的路径 */
  smileyFontFile?: string;
  /** 显式传入全局时间（当挂载在子 Sequence 内时使用） */
  timeSeconds?: number;
};

export const AdaptiveSubtitle: React.FC<AdaptiveSubtitleProps> = ({
  cues,
  pipAmount = 0,
  pipAvoidRight = 292,
  bottom = 32,
  anchorBar = false,
  darkBg = false,
  useSmileyFont = true,
  smileyFontFile = 'fonts/SmileySans-Oblique.ttf',
  timeSeconds,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;
  const time = timeSeconds ?? frame / fps;
  const cue = cues.find(({ startSeconds, endSeconds }) => time >= startSeconds && time < endSeconds);

  const [smileyLoaded, setSmileyLoaded] = useState(false);
  const [fontSettled, setFontSettled] = useState(!useSmileyFont || isVertical);
  const handleRef = useRef<number | null>(null);

  useLayoutEffect(() => {
    if (!useSmileyFont || isVertical) {
      setFontSettled(true);
      return;
    }
    const handle = delayRender('Load FavorCut Smiley Sans subtitle font');
    handleRef.current = handle;
    let active = true;
    loadSmileyFont(smileyFontFile).then((ok) => {
      if (!active) return;
      setSmileyLoaded(ok);
      setFontSettled(true);
    });
    return () => {
      active = false;
      continueRender(handle);
    };
  }, [useSmileyFont, isVertical, smileyFontFile]);

  useLayoutEffect(() => {
    if (fontSettled && handleRef.current !== null) {
      continueRender(handleRef.current);
      handleRef.current = null;
    }
  }, [fontSettled]);

  if (!fontSettled || !cue?.text.trim()) return null;

  if (isVertical) {
    const safeBottom = (anchorBar ? 560 : VERTICAL_SAFE_ZONE.bottom) + 24;
    return (
      <div
        style={{
          position: 'absolute',
          left: VERTICAL_SAFE_ZONE.left,
          right: VERTICAL_SAFE_ZONE.rightLower + 8,
          bottom: safeBottom,
          display: 'flex',
          justifyContent: 'center',
          pointerEvents: 'none',
          zIndex: 1000,
        }}
      >
        <div
          style={{
            boxSizing: 'border-box',
            maxWidth: '100%',
            padding: '10px 22px',
            borderRadius: 16,
            background: darkBg ? 'rgba(10, 12, 18, 0.80)' : 'rgba(18, 20, 26, 0.90)',
            boxShadow: '0 8px 24px rgba(0, 0, 0, 0.26)',
            color: '#FFFFFF',
            fontFamily: S.body,
            fontWeight: 900,
            fontSize: 38,
            lineHeight: 1.26,
            textAlign: 'center',
            letterSpacing: '0.01em',
            textShadow: '0 2px 6px rgba(0, 0, 0, 0.55)',
            whiteSpace: 'pre-wrap',
            overflowWrap: 'anywhere',
          }}
        >
          {cue.text}
        </div>
      </div>
    );
  }

  const clampedPip = Math.max(0, Math.min(1, pipAmount));
  const leftPad = mix(140, 72, clampedPip);
  const rightPad = mix(140, pipAvoidRight, clampedPip);
  const fontSize = mix(42, 36, clampedPip);

  return (
    <div
      style={{
        position: 'absolute',
        left: leftPad,
        right: rightPad,
        bottom,
        display: 'flex',
        justifyContent: 'center',
        pointerEvents: 'none',
        zIndex: 1000,
      }}
    >
      <div
        style={{
          boxSizing: 'border-box',
          maxWidth: '100%',
          padding: '11px 28px',
          borderRadius: 16,
          background: darkBg ? 'rgba(12, 14, 20, 0.82)' : 'rgba(18, 18, 22, 0.90)',
          boxShadow: '0 8px 24px rgba(0, 0, 0, 0.28)',
          color: '#FFFFFF',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontFamily: smileyLoaded ? SMILEY_FAMILY : S.body,
          fontSize,
          lineHeight: 1.2,
          fontWeight: smileyLoaded ? 400 : 700,
          textAlign: 'center',
          whiteSpace: 'pre-wrap',
          overflowWrap: 'anywhere',
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};

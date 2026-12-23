// FavorCut 通用连续画中画视频层：兼容真人实拍口播视频与 AI 数字人 MP4，支持 16:9 / 9:16 全屏 ↔ 小窗平滑过渡
import React from 'react';
import { OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { S, VERTICAL_SAFE_ZONE, mix, q } from './theme';
import { type Box, abs, between, textBase } from './ui';

export type PipClip = {
  id: string;
  startSeconds: number;
  durationSeconds: number;
  videoSrc: string;
  startFromSeconds?: number;
};

export type TimeRange = readonly [startSeconds: number, endSeconds: number];

/** 16:9 默认右下圆框坐标（与 9:16 同尺寸 196×196 正圆，距右/底边 60px；主内容止于 x <= 1628） */
export const DEFAULT_LANDSCAPE_PIP_BOX: Box = { x: 1664, y: 824, w: 196, h: 196 };

/** 9:16 默认右上安全区圆框坐标（位于顶部 230px 禁区下方、右侧互动列 840px 上方） */
export const DEFAULT_VERTICAL_PIP_BOX: Box = {
  x: VERTICAL_SAFE_ZONE.width - VERTICAL_SAFE_ZONE.rightUpper - 196,
  y: VERTICAL_SAFE_ZONE.top + 20,
  w: 196,
  h: 196,
};

/** 根据一组全屏时间段 [start, end] 计算当前秒的平滑全屏权重 (0 = 小窗，1 = 全屏) */
export function smoothFullAmount(sec: number, fullRanges: readonly TimeRange[], fadeSec = 0.32): number {
  let amt = 0;
  for (const [start, end] of fullRanges) {
    const enter = start <= 0 ? 1 : q(sec, start - fadeSec * 0.5, start + fadeSec * 0.5);
    const leave = q(sec, end - fadeSec * 0.5, end + fadeSec * 0.5);
    amt = Math.max(amt, enter * (1 - leave));
  }
  return Math.max(0, Math.min(1, amt));
}

export type PipVideoLayerProps = {
  clips: readonly PipClip[];
  /** 全屏权重 (0 = 画中画小窗，1 = 铺满舞台)；可传 smoothFullAmount(...) 结果 */
  fullAmount?: number;
  /** 覆盖默认小窗位置与尺寸 */
  pipBox?: Box;
  /** 覆盖默认全屏区域 */
  fullBox?: Box;
  /** 小窗圆角风格：rounded (24px) 或 circle (全圆) */
  pipShape?: 'rounded' | 'circle';
  /** 当前背景是否为深色（自动切换边框高光） */
  darkSurface?: boolean;
  /** 可选小窗左上角极简状态标（如 "HOST" / "DEMO"）；默认不显示 */
  badge?: string;
  /** 是否静音视频轨道（默认 true，由独立口播音频轨统一驱动） */
  muted?: boolean;
  /** 图层层级，默认 400（高于常规场景，低于全屏 HUD 与字幕） */
  zIndex?: number;
};

export const PipVideoLayer: React.FC<PipVideoLayerProps> = ({
  clips,
  fullAmount = 0,
  pipBox,
  fullBox,
  pipShape,
  darkSurface = false,
  badge,
  muted = true,
  zIndex = 400,
}) => {
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;
  const stageW = isVertical ? 1080 : 1920;
  const stageH = isVertical ? 1920 : 1080;

  const targetFull: Box = fullBox ?? { x: 0, y: 0, w: stageW, h: stageH };
  const targetPip: Box = pipBox ?? (isVertical ? DEFAULT_VERTICAL_PIP_BOX : DEFAULT_LANDSCAPE_PIP_BOX);
  const shape = pipShape ?? 'circle';

  const amt = Math.max(0, Math.min(1, fullAmount));
  const box = between(targetPip, targetFull, amt);
  const pipRadius = shape === 'circle' ? Math.min(targetPip.w, targetPip.h) / 2 : 24;
  const radius = mix(pipRadius, 0, amt);
  const objPosY = mix(50, isVertical ? 42 : 36, amt);

  const shadow =
    amt > 0.98
      ? 'none'
      : darkSurface
        ? '0 20px 48px rgba(0, 0, 0, 0.48), 0 0 0 3px rgba(96, 165, 250, 0.55)'
        : '0 20px 48px rgba(0, 0, 0, 0.22), 0 0 0 4px #ffffff';

  return (
    <div
      style={{
        ...abs(box),
        borderRadius: radius,
        overflow: 'hidden',
        background: S.dark,
        boxShadow: shadow,
        zIndex,
        pointerEvents: 'none',
      }}
    >
      {clips.map((clip) => {
        const from = Math.round(clip.startSeconds * fps);
        const durationInFrames = Math.max(1, Math.round(clip.durationSeconds * fps));
        return (
          <Sequence key={clip.id} from={from} durationInFrames={durationInFrames} layout="none">
            <OffthreadVideo
              muted={muted}
              src={staticFile(clip.videoSrc)}
              startFrom={Math.round((clip.startFromSeconds ?? 0) * fps)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                objectPosition: `50% ${objPosY}%`,
                display: 'block',
              }}
            />
          </Sequence>
        );
      })}

      {badge && amt < 0.25 && shape !== 'circle' && (
        <div
          style={{
            position: 'absolute',
            left: 14,
            top: 14,
            padding: '5px 12px',
            borderRadius: 999,
            background: 'rgba(25, 25, 28, 0.76)',
            color: '#fff',
            opacity: 1 - amt * 4,
            display: 'flex',
            alignItems: 'center',
            gap: 7,
            ...textBase(15, 600, S.mono),
          }}
        >
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: 8,
              background: S.accentDark,
              display: 'inline-block',
            }}
          />
          {badge}
        </div>
      )}
    </div>
  );
};

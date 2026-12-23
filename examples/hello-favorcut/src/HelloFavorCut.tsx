import React from 'react';
import { Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { Frame } from '../../../skills/favorcut-video/templates/component-kit/src/kit/ui';
import { AdaptiveSubtitle } from '../../../skills/favorcut-video/templates/component-kit/src/kit/AdaptiveSubtitle';
import {
  HeroTitleCard,
  MetricCallout,
  ThreePointsDeck,
} from '../../../skills/favorcut-video/templates/component-kit/src/kit/layouts';
import timing from './timing.json';

export type HelloFavorCutProps = {
  showSafeGuide?: boolean;
};

const Scene01: React.FC = () => (
  <HeroTitleCard
    eyebrow="FAVORCUT · DUAL ASPECT"
    headline="一套脚本，横竖双出"
    accentWord="横竖双出"
    subline="黑白实体表面 + 经典科技蓝，原生兼容 16:9 与 9:16 双画幅安全区"
  />
);

const Scene02: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sec = frame / fps;
  const activeIndex = sec < 1.3 ? 0 : sec < 2.6 ? 1 : 2;

  return (
    <ThreePointsDeck
      heading="从脚本到成片，三步闭环"
      activeIndex={activeIndex}
      points={[
        {
          tag: '01 · TIMING',
          title: '词级时间轴对齐',
          detail: '本地 ASR 或静音切分自动输出 timing.json 与字幕',
        },
        {
          tag: '02 · LAYOUT',
          title: '安全区自适应',
          detail: '16:9 避让画中画，9:16 严守抖音 L 型安全区',
        },
        {
          tag: '03 · QA GATE',
          title: '自动质检交付',
          detail: '一键核对首帧、响度与安全区红框拼图',
        },
      ]}
    />
  );
};

const Scene03: React.FC = () => (
  <MetricCallout
    dark
    label="OPEN-SOURCE WORKFLOW"
    value="101+"
    unit="本地组件"
    caption="零付费墙、零私有绑定，支持真人实拍口播与任意音频轨道接入。"
    bars={[
      { name: '16:9 横屏 · B站 / YouTube', pct: 100, highlight: true },
      { name: '9:16 竖屏 · 抖音 / TikTok L型安全区', pct: 100, highlight: true },
      { name: '本地自动验收 · 首帧 + 响度 + 拼图', pct: 95 },
    ]}
  />
);

const SCENE_MAP: Record<string, React.FC> = {
  S01: Scene01,
  S02: Scene02,
  S03: Scene03,
};

export const HelloFavorCut: React.FC<HelloFavorCutProps> = ({ showSafeGuide = false }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const sec = frame / fps;
  const s03 = timing.scenes[2];
  const isDark = Boolean(s03 && sec >= s03.start);

  const rangeFor = (idx: number) => {
    const sc = timing.scenes[idx];
    const from = Math.round(sc.start * fps);
    const next = idx < timing.scenes.length - 1 ? Math.round(timing.scenes[idx + 1].start * fps) : timing.totalFrames;
    return { from, durationInFrames: Math.max(1, next - from) };
  };

  return (
    <Frame dark={isDark} showSafeGuide={showSafeGuide}>
      {timing.rawSegments.map((seg) => {
        if (!seg.audioFile) return null;
        const from = Math.round(seg.start * fps);
        const dur = Math.max(1, Math.ceil(seg.duration * fps) + 2);
        return (
          <Sequence key={`vo-${seg.id}`} from={from} durationInFrames={dur} layout="none">
            <Audio src={staticFile(seg.audioFile)} volume={0.85} />
          </Sequence>
        );
      })}

      {timing.scenes.map((sc, idx) => {
        const Comp = SCENE_MAP[sc.id];
        if (!Comp) return null;
        const { from, durationInFrames } = rangeFor(idx);
        return (
          <Sequence key={sc.id} from={from} durationInFrames={durationInFrames}>
            <Comp />
          </Sequence>
        );
      })}

      <AdaptiveSubtitle cues={timing.subtitles} darkBg={isDark} />
    </Frame>
  );
};

// FavorCut 整期骨架段外壳：兼容 16:9 横屏 (1920×1080) 与 9:16 竖屏 (1080×1920)
import React from 'react';
import { AbsoluteFill, Audio, Img, OffthreadVideo, getInputProps, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import timing from '../timing.json';
import { SmileySubtitle, type SubtitleCue } from './SmileySubtitle';

export const FPS = timing.fps;
export type Cue = { i: number; start: number; end: number; text: string };
export type PageT = { stableId: string; globalStartFrame: number; frames: number; cues: Cue[]; subs?: Cue[] };
export const PAGES = timing.pages as PageT[];
export const page = (id: string) => PAGES.find((p) => p.stableId === id)!;
export const segSec = (id: string) => page(id).frames / FPS;
export const cue = (id: string, n: number) => page(id).cues[n].start;
export const cueEnd = (id: string, n: number) => page(id).cues[n].end;
export const cueI = (id: string, srtIndex: number) => page(id).cues.find((c) => c.i === srtIndex)!.start;

const INSERT_SEC = (timing.audio.insertFrames || 0) / FPS;
const CUT = timing.audio.cutAtSeconds || Infinity;

/** 自适应逻辑舞台：横屏 1920×1080，竖屏 1080×1920 */
export function Stage({ children }: { children: React.ReactNode }) {
  const { width, height } = useVideoConfig();
  const isVertical = height > width;
  const stageW = isVertical ? 1080 : 1920;
  const stageH = isVertical ? 1920 : 1080;
  return <AbsoluteFill style={{ pointerEvents: 'none' }}>
    <div style={{ position: 'absolute', width: stageW, height: stageH, transform: `scale(${width / stageW})`, transformOrigin: '0 0' }}>
      {children}
    </div>
  </AbsoluteFill>;
}

function VoiceSlice({ id }: { id: string }) {
  const p = page(id);
  const { fps } = useVideoConfig();
  const gStart = p.globalStartFrame / FPS;
  const voiceStart = gStart < CUT ? gStart : gStart - INSERT_SEC;
  return <Audio src={staticFile(timing.audio.voice)} trimBefore={Math.round(voiceStart * fps)}
    trimAfter={Math.round(voiceStart * fps) + Math.round(p.frames * fps / FPS)} />;
}

function Subtitles({ id }: { id: string }) {
  const p = page(id);
  const t = useCurrentFrame() / useVideoConfig().fps;
  const cues: SubtitleCue[] = (p.subs ?? p.cues).map(
    (c) => ({ startSeconds: c.start, endSeconds: c.end, text: c.text }));
  return <Stage><SmileySubtitle cues={cues} timeSeconds={t} /></Stage>;
}

export function SceneShell({ id, children }: { id: string; children: React.ReactNode }) {
  return <AbsoluteFill style={{ background: '#fff' }}>
    {children}
    {id !== timing.audio.insertId && !(getInputProps() as { noVoice?: boolean }).noVoice && <VoiceSlice id={id} />}
    <Subtitles id={id} />
  </AbsoluteFill>;
}

/** 可选通用过渡插片（替代原硬编码插片） */
export function InsertClip({ videoSrc = 'insert/source.mp4', audioSrc = 'insert/source.wav', brand = false, dark = true }: {
  videoSrc?: string; audioSrc?: string; brand?: boolean; dark?: boolean;
}) {
  return <AbsoluteFill style={{ background: '#000' }}>
    <OffthreadVideo src={staticFile(videoSrc)} muted style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
    <Audio src={staticFile(audioSrc)} />
    {brand && <Stage>
      <Img src={staticFile(dark ? 'brand/dark.png' : 'brand/light.png')}
        style={{ position: 'absolute', left: dark ? 1554.5 : 1549.5, top: dark ? 41 : 36, width: dark ? 335 : 345.5, height: dark ? 75 : 85, objectFit: 'contain' }} />
    </Stage>}
  </AbsoluteFill>;
}

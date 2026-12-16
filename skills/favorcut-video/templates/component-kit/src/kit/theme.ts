// FavorCut 设计系统核心 Token 与动效曲线（黑白实体 + 经典科技蓝，兼容 16:9 横屏与 9:16 竖屏）
import { Easing, interpolate } from 'remotion';

export const S = {
  ink: '#19191c',          // 黑面 / 正文墨色
  dark: '#19191c',
  windowBody: '#212123',   // 深色 Mac 窗口体
  windowBar: '#161618',    // 深色 Mac 标题栏
  muted: '#6c6c72',
  faint: '#a3a3ab',
  accent: '#2563EB',       // 浅底主蓝（Classic Tech Blue，白底对比度 5.17:1）
  accentDark: '#60A5FA',   // 深底亮蓝（黑底对比度 7.52:1）
  radius: 24,
  shadow: '0 16px 25px 0 rgba(0,0,0,0.1333333333)',
  capsuleShadow: '30px 22px 25px #0005',
  windowShadow: '-25px 6px 35px #0003',
  textShadowDark: '8px 9px 5px #000',
  body: 'FavorCut Sans',
  display: 'FavorCut Display',
  mono: 'FavorCut Mono',
  kai: 'FavorCut Kai',
} as const;

// 9:16 竖屏（1080×1920）抖音/TikTok/Shorts L 型实测安全区常量
export const VERTICAL_SAFE_ZONE = {
  width: 1080,
  height: 1920,
  top: 230,          // 状态栏 + 顶部导航（关注/推荐/搜索）
  left: 60,          // 左侧曲面屏留边
  rightUpper: 60,    // 上半区 (y: 230~840) 仅需 60px，适合放数字人画中画
  rightLower: 170,   // 下半区 (y: 840~1460) 避开点赞/评论/收藏/转发列
  rightSplitY: 840,  // 右侧互动列起始 Y 坐标
  bottom: 460,       // 作者名 + 文案 + BGM + 底部导航栏（挂锚点/购物袋建议 560）
} as const;

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const mix = (a: number, b: number, p: number) => a + (b - a) * p;

// 主 ease-out：bezier(.22,1,.36,1)
const easeOut = Easing.bezier(0.22, 1, 0.36, 1);
export const p = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], { easing: easeOut, extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

// smoothstep
export const q = (t: number, a: number, b: number) => {
  const v = clamp((t - a) / (b - a));
  return v * v * (3 - 2 * v);
};

// 章节/擦出：bezier(.65,0,.2,1)
const chapterCurve = Easing.bezier(0.65, 0, 0.2, 1);
export const wipe = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], { easing: chapterCurve, extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

// 阻尼弹簧 1-exp(-8p)cos(9p)，默认 0.8s
export const springAt = (t: number, delay: number, duration = 0.8) => {
  const v = clamp((t - delay) / duration);
  return v === 1 ? 1 : 1 - Math.exp(-8 * v) * Math.cos(9 * v);
};

// 相机 quintic：端点零速度零加速度
export const quintic = (t: number, a: number, b: number) => {
  const v = clamp((t - a) / (b - a));
  return v * v * v * (v * (6 * v - 15) + 10);
};

// 按字符逐字打出
export const typed = (s: string, t: number, a: number, b: number) => {
  const chars = Array.from(s);
  return chars.slice(0, Math.floor(clamp((t - a) / (b - a)) * chars.length)).join('');
};

// 中文按方块字估宽，拉丁/符号按 0.58
export const textWidth = (s: string, size: number) =>
  Array.from(s).reduce((w, ch) => w + (/[\u0000-\u00ff]/.test(ch) ? 0.58 : 1) * size, 0);

// 2D 相机：支持 16:9（默认 1920×1080）与 9:16（1080×1920）中心点
export const cameraTransform = (
  focusX: number,
  focusY: number,
  zoom: number,
  push: number,
  stageW = 1920,
  stageH = 1080,
) => {
  const cx = stageW / 2;
  const cy = stageH / 2;
  const fx = mix(cx, focusX, push), fy = mix(cy, focusY, push), z = mix(1, zoom, push);
  return `translate(${cx}px, ${cy}px) scale(${z}) translate(${-fx}px, ${-fy}px)`;
};

// 口播时间点：传了 cues 就用真实口播秒数，没传就用默认节奏
export const cueAt = (cues: readonly number[] | undefined, i: number, fallback: number) =>
  cues && typeof cues[i] === 'number' && Number.isFinite(cues[i]) ? cues[i] : fallback;

// 按承载面取主蓝/亮蓝：深底（含白画布上的黑胶囊）用 #60A5FA，浅底用 #2563EB
export const accentOn = (dark: boolean) => (dark ? S.accentDark : S.accent);
export const inkOn = (dark: boolean) => (dark ? '#fff' : S.ink);

// 无过冲的平滑落定
export const settle = (t: number, delay: number, duration = 0.8) => p(t, delay, delay + Math.max(0.3, duration * 0.6));

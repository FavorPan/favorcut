#!/usr/bin/env node
/**
 * FavorCut Plan-B Batch Remotion Preview Renderer
 * - Uses ONE shared Remotion 4.0 runtime (.local/remotion-runner)
 * - Serves each Webpack bundle via a local fallback HTTP server so missing dynamic
 *   media paths (e.g. excluded recordings) cleanly fall back to FavorCut blue-white placeholders
 * - Renders 720p H.264 MP4 previews + midpoint JPG posters and saves progress incrementally
 */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');

process.on('unhandledRejection', (err) => {
  console.error('[Warn unhandledRejection]', String(err?.message || err).slice(0, 180));
});
process.on('uncaughtException', (err) => {
  console.error('[Warn uncaughtException]', String(err?.message || err).slice(0, 180));
});
const RUNNER_NM = path.join(ROOT, '.local/remotion-runner/node_modules');
const PH_DIR = path.join(ROOT, '.local/placeholders');
const FONTS_DIR = path.join(ROOT, 'library/fonts');
const BRAND_DIR = path.join(ROOT, 'skills/favorcut-video/assets/brand');

const require = createRequire(path.join(RUNNER_NM, '_resolver.cjs'));
const { bundle } = require('@remotion/bundler');
const { renderMedia, renderStill, getCompositions } = require('@remotion/renderer');

const CHROME_CANDIDATES = [
  path.join(RUNNER_NM, '.remotion/chrome-headless-shell/mac-x64/chrome-headless-shell-mac-x64/chrome-headless-shell'),
  path.join(RUNNER_NM, '.remotion/chrome-headless-shell/mac-arm64/chrome-headless-shell-mac-arm64/chrome-headless-shell'),
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
];
const BROWSER_EXEC = CHROME_CANDIDATES.find((p) => fs.existsSync(p));
console.log('[Runner] browserExecutable =', BROWSER_EXEC || 'auto');

const args = process.argv.slice(2);
const limitArg = args.includes('--limit') ? Number(args[args.indexOf('--limit') + 1]) : Infinity;
const filterArg = args.includes('--filter') ? args[args.indexOf('--filter') + 1] : '';
const shardArg = args.includes('--shard') ? args[args.indexOf('--shard') + 1] : '';
const force = args.includes('--force');
let shardIdx = 0, shardTotal = 1;
if (shardArg && /^\d+\/\d+$/.test(shardArg)) {
  [shardIdx, shardTotal] = shardArg.split('/').map(Number);
}

// Pre-index all .json files under components/projects/ so shifted relative JSON imports resolve cleanly
const JSON_INDEX = new Map();
function walkJson(dir) {
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    if (ent.name === 'node_modules' || ent.name === '.git') continue;
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) walkJson(full);
    else if (ent.name.endsWith('.json')) {
      if (!JSON_INDEX.has(ent.name)) JSON_INDEX.set(ent.name, []);
      JSON_INDEX.get(ent.name).push(full);
    }
  }
}
walkJson(path.join(ROOT, 'components/projects'));

function findClosestJson(requestPath, contextDir) {
  const bname = path.basename(requestPath);
  const cands = JSON_INDEX.get(bname);
  if (!cands || cands.length === 0) return null;
  // Prefer longest common path prefix with contextDir
  let best = cands[0], bestScore = -1;
  for (const c of cands) {
    let i = 0;
    const max = Math.min(c.length, contextDir.length);
    while (i < max && c[i] === contextDir[i]) i++;
    if (i > bestScore) { bestScore = i; best = c; }
  }
  return best;
}

const CLIP_SPEC_FALLBACK = path.join(ROOT, 'components/projects/ceaeefeb914d/runtime/clip-spec.ts');

class JsonFallbackPlugin {
  apply(compiler) {
    compiler.hooks.normalModuleFactory.tap('JsonFallbackPlugin', (nmf) => {
      nmf.hooks.beforeResolve.tap('JsonFallbackPlugin', (resolveData) => {
        if (!resolveData || !resolveData.request || !resolveData.request.startsWith('.')) return;
        if (resolveData.request.endsWith('/runtime/clip-spec') || resolveData.request.endsWith('/runtime/clip-spec.ts')) {
          const resolvedTs = path.resolve(resolveData.context, resolveData.request.endsWith('.ts') ? resolveData.request : resolveData.request + '.ts');
          if (!fs.existsSync(resolvedTs) && fs.existsSync(CLIP_SPEC_FALLBACK)) {
            resolveData.request = CLIP_SPEC_FALLBACK;
          }
          return;
        }
        if (!resolveData.request.endsWith('.json')) return;
        const resolved = path.resolve(resolveData.context, resolveData.request);
        if (!fs.existsSync(resolved)) {
          const fallback = findClosestJson(resolveData.request, resolveData.context);
          if (fallback) resolveData.request = fallback;
        }
      });
    });
  }
}

const planPath = path.join(ROOT, '.local/render-plan.json');
const outDir = path.join(ROOT, 'library/previews');
const reportPath = path.join(ROOT, shardTotal > 1 ? `.local/render-report-shard${shardIdx}.json` : '.local/render-report.json');
fs.mkdirSync(outDir, { recursive: true });

const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
const report = fs.existsSync(reportPath) ? JSON.parse(fs.readFileSync(reportPath, 'utf8')) : { rendered: {}, failed: {} };

const safeId = (id) => id.replace(/[^a-zA-Z0-9_-]/g, '_');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.mov': 'video/quicktime',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.otf': 'font/otf',
  '.ttf': 'font/ttf',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
};

function fallbackForPath(urlPath) {
  const lower = urlPath.toLowerCase();
  const ext = path.extname(lower);
  if (lower.includes('brand') && ext === '.png') {
    return path.join(BRAND_DIR, lower.includes('dark') ? 'dark.png' : 'light.png');
  }
  if (['.otf', '.ttf', '.woff', '.woff2'].includes(ext)) {
    if (lower.includes('heavy') || lower.includes('black')) return path.join(FONTS_DIR, 'MiSans-Heavy.otf');
    if (lower.includes('bold') || lower.includes('semi')) return path.join(FONTS_DIR, 'MiSans-Semibold.otf');
    if (lower.includes('code') || lower.includes('mono') || lower.includes('source')) return path.join(FONTS_DIR, 'SourceCodePro-Semibold.ttf');
    if (lower.includes('kai') || lower.includes('wenkai')) return path.join(FONTS_DIR, 'LXGWWenKai-Regular.ttf');
    if (lower.includes('smiley') || lower.includes('oblique')) return path.join(FONTS_DIR, 'SmileySans-Oblique.ttf');
    if (lower.includes('ruizi')) return path.join(FONTS_DIR, 'RuiZi.ttf');
    return path.join(FONTS_DIR, 'MiSans-Medium.otf');
  }
  if (ext === '.png') return path.join(PH_DIR, 'placeholder.png');
  if (ext === '.jpg' || ext === '.jpeg') return path.join(PH_DIR, 'placeholder.jpg');
  if (ext === '.webp') return path.join(PH_DIR, 'placeholder.webp');
  if (ext === '.svg') return path.join(PH_DIR, 'placeholder.svg');
  if (ext === '.mp4' || ext === '.mov') return path.join(PH_DIR, 'placeholder.mp4');
  if (ext === '.webm') return path.join(PH_DIR, 'placeholder.webm');
  if (ext === '.wav' || ext === '.mp3' || ext === '.m4a') return path.join(PH_DIR, 'placeholder.wav');
  if (ext === '.json') return path.join(PH_DIR, 'placeholder.json');
  return null;
}

function startBundleServer(bundleDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const rawPath = decodeURIComponent((req.url || '/').split('?')[0]);
      let rel = rawPath === '/' ? 'index.html' : rawPath.replace(/^\/+/, '');
      let filePath = path.join(bundleDir, rel);
      if (!filePath.startsWith(bundleDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        const fb = fallbackForPath(rawPath);
        if (fb && fs.existsSync(fb)) {
          filePath = fb;
        } else {
          res.writeHead(404);
          res.end('Not found');
          return;
        }
      }
      const stat = fs.statSync(filePath);
      const ext = path.extname(filePath).toLowerCase();
      const contentType = MIME[ext] || 'application/octet-stream';
      const range = req.headers.range;
      if (range) {
        const m = /^bytes=(\d+)-(\d*)$/.exec(range);
        if (m) {
          const start = Number(m[1]);
          const end = m[2] ? Math.min(Number(m[2]), stat.size - 1) : stat.size - 1;
          res.writeHead(206, {
            'Content-Type': contentType,
            'Content-Length': end - start + 1,
            'Content-Range': `bytes ${start}-${end}/${stat.size}`,
            'Accept-Ranges': 'bytes',
            'Access-Control-Allow-Origin': '*',
          });
          fs.createReadStream(filePath, { start, end }).pipe(res);
          return;
        }
      }
      res.writeHead(200, {
        'Content-Type': contentType,
        'Content-Length': stat.size,
        'Accept-Ranges': 'bytes',
        'Access-Control-Allow-Origin': '*',
      });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

function findPublicDir(entryAbs, projectAbs) {
  let cur = path.dirname(entryAbs);
  while (cur.startsWith(projectAbs) || cur === projectAbs) {
    const pub = path.join(cur, 'public');
    if (fs.existsSync(pub) && fs.statSync(pub).isDirectory()) return pub;
    const parent = path.dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }
  const fallback = path.join(projectAbs, 'public');
  fs.mkdirSync(fallback, { recursive: true });
  return fallback;
}

const groups = new Map();
for (const item of plan) {
  if (filterArg && !item.id.includes(filterArg) && !(item.label || '').includes(filterArg)) continue;
  const key = `${item.project}::${item.entry}`;
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push(item);
}
const groupEntries = Array.from(groups.entries()).filter((_, idx) => idx % shardTotal === shardIdx);

let processed = 0;
let okCount = 0;
let failCount = 0;

for (const [key, items] of groupEntries) {
  if (processed >= limitArg) break;
  const pending = items.filter((item) => {
    const mp4 = path.join(outDir, `${safeId(item.id)}.mp4`);
    const jpg = path.join(outDir, `${safeId(item.id)}.jpg`);
    return force || !(fs.existsSync(mp4) && fs.existsSync(jpg) && fs.statSync(mp4).size > 2000);
  });
  if (pending.length === 0) continue;

  const sample = pending[0];
  const entryAbs = path.join(ROOT, sample.entry);
  const projectAbs = path.join(ROOT, sample.project);
  const pubDir = findPublicDir(entryAbs, projectAbs);

  let bundleDir;
  try {
    console.log(`\n[Bundle] ${sample.entry} (${pending.length} comps)`);
    bundleDir = await bundle({
      entryPoint: entryAbs,
      publicDir: pubDir,
      webpackOverride: (config) => ({
        ...config,
        plugins: [...(config.plugins || []), new JsonFallbackPlugin()],
        resolve: {
          ...config.resolve,
          modules: [RUNNER_NM, 'node_modules', ...(config.resolve?.modules || [])],
        },
        resolveLoader: {
          ...config.resolveLoader,
          modules: [RUNNER_NM, 'node_modules', ...(config.resolveLoader?.modules || [])],
        },
      }),
    });
  } catch (err) {
    console.error(`  [Bundle FAIL] ${sample.entry}: ${String(err.message || err).slice(0, 200)}`);
    for (const item of pending) {
      report.failed[item.id] = { stage: 'bundle', entry: sample.entry, error: String(err.message || err).slice(0, 400) };
      failCount++;
      processed++;
    }
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
    continue;
  }

  const { server, url: serveUrl } = await startBundleServer(bundleDir);
  try {
    let availableComps = [];
    try {
      availableComps = await getCompositions(serveUrl, { logLevel: 'error', browserExecutable: BROWSER_EXEC, timeoutInMilliseconds: 45000 });
    } catch (err) {
      console.error(`  [Comps FAIL] ${sample.entry}: ${String(err.message || err).slice(0, 200)}`);
      for (const item of pending) {
        report.failed[item.id] = { stage: 'getCompositions', entry: sample.entry, error: String(err.message || err).slice(0, 400) };
        failCount++;
        processed++;
      }
      fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
      continue;
    }

    for (const item of pending) {
      if (processed >= limitArg) break;
      processed++;
      const sid = safeId(item.id);
      const mp4Path = path.join(outDir, `${sid}.mp4`);
      const jpgPath = path.join(outDir, `${sid}.jpg`);
      try {
        let comp = availableComps.find((c) => c.id === item.compositionId);
        if (!comp && item.label) {
          const lbl = item.label.toLowerCase().replace(/-v\d+$/, '');
          comp = availableComps.find((c) => c.id.toLowerCase() === item.label.toLowerCase() || c.id.toLowerCase() === lbl || c.id.toLowerCase().includes(lbl));
        }
        if (!comp && availableComps.length === 1) {
          comp = availableComps[0];
        }
        if (!comp) {
          throw new Error(`Composition "${item.compositionId}" not found. Available: ${availableComps.map((c) => c.id).slice(0, 8).join(', ')}`);
        }
        const totalFrames = comp.durationInFrames;
        const maxFrames = Math.min(totalFrames, Math.round(comp.fps * 5)); // crisp 5s preview
        const endFrame = Math.max(0, maxFrames - 1);
        const midFrame = Math.min(endFrame, Math.max(0, Math.round(maxFrames * 0.45)));
        const scale = comp.width > 1280 ? 1280 / comp.width : 1;

        await renderStill({
          composition: comp,
          serveUrl,
          output: jpgPath,
          frame: midFrame,
          imageFormat: 'jpeg',
          jpegQuality: 85,
          scale,
          browserExecutable: BROWSER_EXEC,
          timeoutInMilliseconds: 45000,
          logLevel: 'error',
        });
        await renderMedia({
          composition: comp,
          serveUrl,
          codec: 'h264',
          crf: 26,
          pixelFormat: 'yuv420p',
          outputLocation: mp4Path,
          frameRange: [0, endFrame],
          scale,
          muted: true,
          concurrency: 2,
          browserExecutable: BROWSER_EXEC,
          timeoutInMilliseconds: 90000,
          logLevel: 'error',
        });
        report.rendered[item.id] = {
          label: item.label,
          compositionId: comp.id,
          fps: comp.fps,
          width: Math.round(comp.width * scale),
          height: Math.round(comp.height * scale),
          durationSeconds: Number((maxFrames / comp.fps).toFixed(3)),
          mp4: `library/previews/${sid}.mp4`,
          jpg: `library/previews/${sid}.jpg`,
        };
        delete report.failed[item.id];
        okCount++;
        console.log(`  [OK ${okCount}/${Object.keys(report.rendered).length}] ${item.label || item.id} (${comp.id}, ${maxFrames}f @ ${comp.fps}fps)`);
      } catch (err) {
        report.failed[item.id] = {
          stage: 'render',
          entry: sample.entry,
          compositionId: item.compositionId,
          error: String(err.message || err).slice(0, 400),
        };
        failCount++;
        console.error(`  [FAIL] ${item.label || item.id}: ${String(err.message || err).slice(0, 180)}`);
      }
      fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
    }
  } finally {
    server.close();
    try { fs.rmSync(bundleDir, { recursive: true, force: true }); } catch {}
  }
}

console.log(`\nBatch render finished: session OK=${okCount}, FAIL=${failCount}, total rendered=${Object.keys(report.rendered).length}`);

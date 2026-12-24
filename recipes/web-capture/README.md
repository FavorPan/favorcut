# Recipe: Web Capture (`recipes/web-capture/`)

Headless Playwright harvester for **2x Retina webpage screenshots** and **official high-resolution chart/benchmark images**, ready to drop into Remotion `public/images/` as crisp B-roll.

## Prerequisites

```bash
pip install playwright
playwright install chromium
```

Or point `FAVORCUT_CHROMIUM=/path/to/chrome` to any existing local Chrome / Chromium binary.

## Usage

### Single URL quick capture
```bash
python3.11 recipes/web-capture/capture.py \
  --url https://github.com/FavorPan/favorcut \
  --name favorcut_repo \
  --out ./raw_assets \
  --scrolls 0,850
```

### Batch config capture
```bash
python3.11 recipes/web-capture/capture.py \
  --config recipes/web-capture/targets.example.json \
  --out ./raw_assets
```

Outputs:
- `<out>/<name>.png`, `<out>/<name>_s1.png`, ... (`device_scale_factor=2` Retina PNGs)
- `<out>/<name>_img1.png` ... (when `"extract_imgs": true`, downloads large `>=450×220` images via `curl -sL`)
- `<out>/harvest_report.json` (structured capture manifest with HTTP status, page titles, and file paths)

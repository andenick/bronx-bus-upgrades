# Bronx Bus Upgrades — Public Static Site

Self-contained static editorial website built with pure **HTML5 + CSS3 + Vanilla JS**. Zero build step, zero external CDN dependencies, zero trackers. Works both offline (double-clicking `index.html` via `file://`) and hosted on any static host.

## What's Inside

```text
site/
├── index.html   # Semantic HTML5 layout & accessible lightbox
├── styles.css   # Warm editorial newsroom stylesheet (Playfair Display, Plus Jakarta Sans, Inter)
├── app.js       # Route lookup, walk-speed chart, SVG map, gallery, sortable tables & lightbox
├── data.js      # Offline-safe window.BRONX_BUS_DATA bundle from outputs/public/public_story_data.json
├── fonts/       # Local variable fonts (PlayfairDisplay.ttf, PlusJakartaSans.ttf, Inter.ttf)
└── posters/     # 26 high-res 2400×3000 corridor PNGs (+ 3 explainer_*.png print graphics)
```

> **Note on explainer graphics:** `index.html` wires in three annotated print illustrations inside `posters/`:
> - `posters/explainer_4_street_designs.png`
> - `posters/explainer_how_to_read.png`
> - `posters/explainer_bronx_map.png`
>
> Until those three PNGs are copied into `site/posters/`, the page gracefully hides the broken image icon and shows a subtle pending-illustration note.

## Preview Locally

### Option 1 — Quick local web server (recommended)

```bash
cd /home/antigravity/bronx-bus-upgrades/site
python3 -m http.server 8000
```

Then open `http://localhost:8000` in your browser.

### Option 2 — Direct offline open

Double-click `index.html` directly in your file manager. Because data is loaded from `data.js` (`window.BRONX_BUS_DATA`) and fonts live in `fonts/`, everything renders without CORS errors or internet access.

## Publish in One Step

### GitHub Pages

1. Commit the contents of `site/` (or point GitHub Pages at `site/` via a small workflow or copying `site/*` to a `docs/` folder or `gh-pages` branch).
2. In your GitHub repo: **Settings → Pages → Build and deployment → Source: Deploy from a branch**, pick your branch/folder, and save.
3. Your live site appears at `https://<username>.github.io/<repo>/`.

### Cloudflare Pages

```bash
npx wrangler pages deploy /home/antigravity/bronx-bus-upgrades/site --project-name=bronx-bus-upgrades
```

Or connect the GitHub repository in the Cloudflare dashboard with:
- **Build command:** *(leave empty)*
- **Build output directory:** `site`

## Updating Data

Regenerate `data.js` after updating `outputs/public/public_story_data.json`:

```bash
python3 -c '
import json
d = json.load(open("outputs/public/public_story_data.json", encoding="utf-8"))
with open("site/data.js", "w", encoding="utf-8") as f:
    f.write("window.BRONX_BUS_DATA = ")
    json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    f.write(";\n")
'
```

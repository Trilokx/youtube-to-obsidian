# Assets

Visual assets for the README and GitHub social preview. All visuals are illustrative mockups rendered from HTML/SVG with fictional demo data; they are not live screen recordings. Sources are in `src/` (HTML/SVG, rendered with headless Chrome; the demo is encoded with ffmpeg).

## Asset inventory

| File | Dimensions / format | Source | Notes |
|---|---|---|---|
| `banner.png` | 1600 × 800 PNG | `src/banner.html` | README hero banner and social-preview base artwork. |
| `social-preview.png` | 1280 × 640 PNG | `src/banner.html` (social variant) | GitHub social preview; upload manually in Settings → General → Social preview. |
| `icon.png` | 512 × 512 PNG | `src/icon.html` | Square project icon. |
| `screenshot-cli.png` | 1600 × 900 PNG | `src/cli.html` | Illustrative CLI `--prepare` and `--validate` output. |
| `screenshot-note.png` | 1600 × 1500 PNG | `src/note.html` | Illustrative Obsidian note with YAML properties and required sections. |
| `demo.gif` | 960 × 540 GIF, 8 fps, 20 s loop | `src/demo.html`, encoded with ffmpeg | Silent animated walkthrough of the prepare → synthesize → validate → save flow. |
| `demo.mp4` | 960 × 540 H.264 MP4, 24 fps, 20 s, no audio | `src/demo.html`, encoded with ffmpeg | Video version of the demo. |
| `demo-poster.png` | 960 × 540 PNG | `src/demo.html` | Poster frame for the demo. |
| `src/*.html` | HTML/SVG sources | Author-created for this project | Reproducible sources for every visual. |

Typography uses system font stacks only (SF Pro / Helvetica Neue / Arial and SF Mono / Menlo); no font files are bundled. Logo path data is embedded in the HTML sources under `src/`.

## Logo attribution

- The YouTube and Obsidian logo shapes come from [Simple Icons](https://simpleicons.org) (`youtube`, `obsidian`), released under CC0 1.0. YouTube is shown in its brand red (#FF0000) with the white play triangle; Obsidian is shown with a purple gradient fill.
- YouTube is a trademark of Google LLC. Obsidian is a trademark of its respective owner. The logos identify the services this tool works with only; this project is independent and is not affiliated with, sponsored or endorsed by either company.
- All note and CLI content in the screenshots and demo is fictional demo data, including the example video, channel, timestamps, transcript details, and file paths.

All product names, logos and brands are property of their respective owners. Use of these names, logos and brands does not imply endorsement.

<p align="center">
  <img src="docs/assets/banner.png" alt="YouTube to Obsidian — agent skill and CLI helper for validated Obsidian source notes" width="100%">
</p>

<h1 align="center">YouTube to Obsidian</h1>

<p align="center"><strong>Turn public YouTube videos into validated Obsidian source notes.</strong></p>

<p align="center">
  <a href="https://github.com/Trilokx/youtube-to-obsidian/actions/workflows/test.yml"><img src="https://github.com/Trilokx/youtube-to-obsidian/actions/workflows/test.yml/badge.svg" alt="Tests status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2ea44f.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776ab?logo=python&logoColor=white" alt="Python 3.11, 3.12, and 3.13">
</p>

<p align="center">
  <a href="#demo">Demo</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#cli-usage">CLI usage</a> ·
  <a href="SKILL.md">Skill workflow</a> ·
  <a href="docs/assets/README.md">Assets &amp; attribution</a>
</p>

YouTube talks, tutorials, and interviews hold useful material, but raw transcripts are noisy to search and reuse. YouTube to Obsidian is an agent skill and a small command-line helper that turn a public YouTube URL into a finished, validated **Obsidian source note** in a flat vault. It is built for Obsidian users and agent workflows across Claude, Codex, DSH, and Orca, and it contains no machine-specific paths, credentials, or paid-service dependencies.

## Why YouTube to Obsidian

Saving a video into a second brain usually means copying a transcript by hand, pasting it into an unstructured note, and hoping future-you can find it again. Generic summarizers skip the vault contract: flat root-level files, complete YAML properties, semantic classification, filename-only wikilinks, and explicit source attribution.

This project keeps preparation separate from writing. The helper only reads public source material into a private temporary directory, the agent reads the complete transcript and synthesizes one note directly in the vault, and a structural validator gates the result before the agent claims success.

## Features

- Extracts the video ID from standard YouTube, `youtu.be`, Shorts, Live, and embed URLs.
- Fetches metadata with `yt-dlp` and looks up captions with the optional `youtube-transcript-api` package, falling back to `yt-dlp` subtitles.
- Writes a manifest and timestamped transcript into a private temporary directory, reporting the method, language, estimated token count, and transcript SHA-256.
- Guides the agent to search the vault first, update an existing source instead of duplicating it, and synthesize the whole available source rather than a transcript excerpt.
- Enforces an Obsidian vault contract with a structural validator: complete YAML frontmatter, semantic classification, filename-only wikilinks, required section headings, public source URL, `processed: true`, and root-level naming.
- Portable across Claude, Codex, DSH, and Orca with only Python's standard library plus public-source tools.
- No cookies, browser profiles, logins, paid transcription APIs, or secrets.

## Demo

**Illustrative mockups rendered from HTML/SVG with fictional demo data; not live screen recordings.**

<p align="center">
  <img src="docs/assets/demo.gif" alt="Illustrative mockup: prepare, synthesize, validate, and save a YouTube link as an Obsidian note" width="800">
</p>

The 20-second looping animation walks through the intended flow: prepare a public URL, synthesize the note, validate it, and save it in the vault root. If you prefer a video or a still frame, use the [MP4 version](docs/assets/demo.mp4) or the [poster image](docs/assets/demo-poster.png).

### CLI output

<p align="center">
  <img src="docs/assets/screenshot-cli.png" alt="Illustrative mockup: CLI manifest from --prepare and valid JSON from --validate for a demo video" width="100%">
</p>

`scripts/link.py --prepare URL --compact` prints a JSON manifest for the prepared source material and marks it `prepared_only`. `--validate PATH` prints `{"valid": true, ...}` once the agent has written a conforming note. Every value in the mockup is fictional demo data.

### Note in Obsidian

<p align="center">
  <img src="docs/assets/screenshot-note.png" alt="Illustrative mockup: Obsidian note with YAML properties and the five required sections for a demo video" width="720">
</p>

The finished note lives directly in the vault root with complete YAML properties and the five required headings: `Executive Summary`, `Key Insights`, `Practical Applications`, `Limitations`, and `Sources`. The title, channel, timestamps, and source details shown are fictional demo data.

## Quick start

**Prerequisites:** Python 3.11–3.13 (tested in CI), [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) on `PATH` (or pointed to by `OBSIDIAN_CAPTURE_YTDLP`), and optionally [`youtube-transcript-api`](https://pypi.org/project/youtube-transcript-api/) in the same Python environment for the preferred captions path. The commands below assume a POSIX shell such as macOS or Linux; on Windows, activate the virtual environment with `.venv\Scripts\activate`.

```bash
git clone https://github.com/Trilokx/youtube-to-obsidian.git
cd youtube-to-obsidian
python3 -m venv .venv && source .venv/bin/activate
python -m pip install --upgrade pip yt-dlp
# Optional: preferred transcript provider
python -m pip install youtube-transcript-api
```

Verify the tools:

```bash
python3 --version
yt-dlp --version
```

Expected result: `python3 --version` reports a Python 3.11–3.13 release, and `yt-dlp --version` prints its installed version string. Time to first result: about 2 minutes of setup; capturing an actual note then depends on video length and agent runtime.

### Use as an agent skill

Copy or symlink this repository into the skills directory used by your agent — for example `~/.codex/skills/youtube-to-obsidian`, `~/.claude/skills/youtube-to-obsidian`, or the equivalent Orca/DSH skills location. Then point `OBSIDIAN_CAPTURE_VAULT` at your vault and ask the agent to capture a YouTube link:

```text
Use the youtube-to-obsidian skill to save this video to my vault: https://www.youtube.com/watch?v=ubzhh4kMCLo
```

The agent follows [SKILL.md](SKILL.md): search the vault, prepare the source, read the full transcript, write the note, and validate it. [`agents/openai.yaml`](agents/openai.yaml) provides optional interface metadata for Codex-style skill loaders.

## How it works

```mermaid
flowchart LR
  U[Public YouTube URL] --> P["scripts/link.py --prepare"]
  P --> T[Metadata and captions in a private temp directory]
  T --> A[Agent searches the vault and synthesizes the note]
  A --> N[Root-level Obsidian source note]
  N --> V["scripts/link.py --validate"]
  V -->|valid| S[Processed and validated source]
```

The helper validates that the URL is a public HTTP(S) address, fetches metadata with `yt-dlp`, and tries captions through `youtube-transcript-api` first and `yt-dlp` subtitles second. Its manifest is marked `stage: prepared_only` and `vault_written: false`; it never writes into the vault. The agent then reads the complete transcript, searches the vault for duplicates, and writes one synthesized note directly in the vault root. The validator checks the structural contract and fails loudly when a required property, heading, or minimum synthesis length is missing. The key design decision is the strict handoff: tooling prepares and validates, while the agent does the reading, synthesis, and writing. See [SKILL.md](SKILL.md) for the full step-by-step workflow.

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `OBSIDIAN_CAPTURE_VAULT` | no | `~/Obsidian` | Flat Obsidian vault root where final notes are written and validated. |
| `OBSIDIAN_CAPTURE_TMPDIR` | no | System temp directory | Parent directory for private `obsidian-capture-*` manifest and transcript folders. |
| `OBSIDIAN_CAPTURE_YTDLP` | no | `yt-dlp` | Path or name of the `yt-dlp` executable. |
| `OBSIDIAN_CAPTURE_PYTHON` | no | Current Python interpreter | Python used for the optional `youtube-transcript-api` captions lookup. |

## CLI usage

Set the vault location first. If `OBSIDIAN_CAPTURE_VAULT` is unset, the helper falls back to `~/Obsidian`. The vault must be a flat vault where notes live directly in its root.

```bash
export OBSIDIAN_CAPTURE_VAULT="$HOME/Obsidian"
```

### Prepare source material

```bash
python3 scripts/link.py --prepare "https://www.youtube.com/watch?v=ubzhh4kMCLo" --compact
```

`--compact` omits the long description and requirement list from stdout. The helper prints a JSON manifest containing fields such as `title`, `channel`, `duration`, `source_id`, `suggested_filename`, `transcript_path`, `transcript_method`, `transcript_estimated_tokens`, and `transcript_sha256`. All files are written under the system temporary directory (or `OBSIDIAN_CAPTURE_TMPDIR`) in a private `obsidian-capture-*` directory; nothing is written to the vault.

If the optional `youtube-transcript-api` package is not installed, preparation prints a warning for that provider to stderr and continues with `yt-dlp` subtitles. A result with `transcript_method: "yt-dlp-subtitles"` is expected in that setup.

### Validate a finished note

```bash
python3 scripts/link.py --validate "$OBSIDIAN_CAPTURE_VAULT/2026-01-15--source--example-video-note.md"
```

On success the helper prints JSON with `valid: true` and exits with status 0. On a structural failure it prints `ERROR: ...` to stderr and exits nonzero.

### List recent source notes

```bash
python3 scripts/link.py --feed
```

`--feed` lists up to 12 recent `*--source--*.md` files in the vault root. `--help` prints the helper's usage summary.

## Note format

Notes are Markdown files directly in the vault root, named `YYYY-MM-DD--source--semantic-slug.md`. Write the body in the language the user requests; English is the default.

The validator requires complete frontmatter. Example values below are illustrative:

```yaml
---
uid: 2026-01-15--source--example-video-note
title: "Example Video: A Concise Title"
type: source
status: processed
created: 2026-01-15
modified: 2026-01-15
date: 2026-01-15
source: youtube-to-obsidian
tier: personal
domain: knowledge
area: research
project: general
topics: [example-topic]
tags: [youtube, source]
people: []
agents: [claude]
links: []
assets: []
confidence: medium
review: on-demand
source_kind: youtube
source_url: "https://www.youtube.com/watch?v=example"
source_id: example
channel: "Example Channel"
duration: "12:34"
captured_at: "2026-01-15T12:00:00Z"
transcript_sha256: "0000000000000000000000000000000000000000000000000000000000000000"
transcript_method: yt-dlp-subtitles
processed: true
---
```

Required section headings:

- `## Executive Summary`
- `## Key Insights`
- `## Practical Applications`
- `## Limitations`
- `## Sources`

Validation requires a synthesized body of at least 1200 characters; raw transcript dumps, unfinished draft markers, and prepared-only material are rejected. Also keep content files directly in the vault root and use filename-only wikilinks such as `[[concept--risk-management]]`.

## Testing & quality

```bash
python3 -m unittest discover -s tests -v
```

The 14 offline tests cover URL validation, private-host rejection, filename/ID extraction, and validator behavior (valid fixtures, missing headings, missing `processed`, short bodies, nested notes, and unsafe source URLs). CI runs the same tests on Python 3.11, 3.12, and 3.13 via [`.github/workflows/test.yml`](.github/workflows/test.yml). The helper and the tests use only the Python standard library, and the tests never access the network or a real Obsidian vault.

## Security & privacy

- Read-only public sources only: no cookies, browser sessions, account configuration, paywalls, private tokens, or paid transcription/model APIs.
- Preparation writes only to a private temporary directory (`0700` directory, `0600` files) and never modifies the vault.
- The helper rejects non-HTTP(S) URLs, embedded credentials, localhost, and private/link-local addresses before network access.
- No secrets or personal paths are required in notes or commands.

## Limitations

- Transcripts depend on captions available for the video. If neither `youtube-transcript-api` nor `yt-dlp` can obtain captions, the helper reports a null `transcript_path`; it does not fabricate a transcript.
- Local audio transcription (for example with Whisper) is not a bundled fallback; use it only when it is demonstrably installed and verified on the host.
- Automatic captions can contain transcription errors, and metadata can be incomplete. Record material uncertainty in `## Limitations` and lower `confidence` when needed.
- Synthesized notes preserve established technical terms and follow the requested output language; English is the default.
- The structural validator is a quality gate, not a substitute for the agent's semantic second pass.
- GitHub's social preview image is set manually in the web UI under Settings → General → Social preview; this repository stores the 1280 × 640 source image, but uploading it is not automated.
- The visuals in `docs/assets/` are illustrative mockups, not recordings of a live run; the helper code and tests are the source of truth for CLI behavior.

## Repository layout

```text
.github/workflows/test.yml   CI: offline unit tests on Python 3.11–3.13
agents/openai.yaml           Optional Codex-style skill metadata
scripts/link.py              Prepare transcripts / validate finished notes
tests/test_link.py           Offline standard-library tests
docs/assets/                 README visuals, demo media, and attribution log
docs/assets/src/             HTML/SVG sources for the visuals and demo
SKILL.md                     Agent workflow instructions
README.md                    This file
LICENSE                      MIT License
```

### Visual assets

| Asset | Purpose |
|---|---|
| [`docs/assets/banner.png`](docs/assets/banner.png) | README hero banner (1600 × 800). |
| [`docs/assets/icon.png`](docs/assets/icon.png) | Square 512 × 512 project icon. |
| [`docs/assets/social-preview.png`](docs/assets/social-preview.png) | 1280 × 640 GitHub social preview; upload it manually in the web UI (Settings → General → Social preview). |
| [`docs/assets/demo.gif`](docs/assets/demo.gif) · [`demo.mp4`](docs/assets/demo.mp4) · [`demo-poster.png`](docs/assets/demo-poster.png) | Demo animation, video, and poster frame. |
| [`docs/assets/screenshot-cli.png`](docs/assets/screenshot-cli.png) · [`screenshot-note.png`](docs/assets/screenshot-note.png) | CLI and Obsidian-note mockups. |
| [`docs/assets/src/`](docs/assets/src/) | HTML/SVG sources for the visuals, rendered with headless Chrome; the demo is encoded with ffmpeg. |
| [`docs/assets/README.md`](docs/assets/README.md) | Asset inventory, logo attribution, and trademark notice. |

The visuals are illustrative mockups rendered from HTML/SVG with fictional demo data; they are not live screen recordings. Logo sources, attribution, and trademark information are recorded in [docs/assets/README.md](docs/assets/README.md).

## Contributing

Contributions are welcome. Open an issue to report a bug or propose a change, or submit a pull request that keeps `python3 -m unittest discover -s tests -v` passing and updates [SKILL.md](SKILL.md) when workflow behavior changes.

## License & credits

YouTube to Obsidian is released under the [MIT License](LICENSE) © 2026 Trilokx.

Bundled visual assets, their HTML/SVG sources, logo attribution, and trademark notices are documented in [docs/assets/README.md](docs/assets/README.md). The YouTube and Obsidian marks are sourced from Simple Icons (icon path data CC0 1.0); the trademarks remain with their respective owners.

All product names, logos and brands are property of their respective owners. Use of these names, logos and brands does not imply endorsement.

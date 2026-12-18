# YouTube to Obsidian

[![Tests](https://github.com/Trilokx/youtube-to-obsidian/actions/workflows/test.yml/badge.svg)](https://github.com/Trilokx/youtube-to-obsidian/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.13-3776ab?logo=python&logoColor=white)

An agent skill and a small command-line helper that turn a public YouTube URL into a finished, validated **Obsidian source note**.

The workflow is deliberately split into two stages:

1. `scripts/link.py --prepare URL` reads public metadata and available captions into a private temporary directory. It never writes to the vault.
2. The agent reads the complete transcript, writes one synthesized note directly in the vault root, and runs `scripts/link.py --validate PATH` before claiming success.

The skill is portable across Claude, Codex, DSH, and Orca, and contains no machine-specific paths, credentials, or paid-service dependencies.

## Features

- Extracts the video ID from standard YouTube, `youtu.be`, Shorts, Live, and embed URLs.
- Fetches metadata with `yt-dlp` and looks up captions with the optional `youtube-transcript-api` package, falling back to `yt-dlp` subtitles.
- Writes a manifest and timestamped transcript into a private temporary directory, reporting the method, language, estimated token count, and transcript SHA-256.
- Guides the agent to search the vault first, update an existing source instead of duplicating it, and synthesize the whole available source rather than a transcript excerpt.
- Enforces an Obsidian vault contract with a structural validator: complete YAML frontmatter, semantic classification, filename-only wikilinks, required section headings, public source URL, `processed: true`, and root-level naming.
- No cookies, browser profiles, logins, paid transcription APIs, or secrets.

## Installation

Requirements:

- Python 3.11–3.13 (only the standard library is used by the helper and tests).
- [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) on `PATH` (or set `OBSIDIAN_CAPTURE_YTDLP`), used for metadata and subtitle fallback.
- Optional: [`youtube-transcript-api`](https://pypi.org/project/youtube-transcript-api/) in the same Python environment for the preferred captions path.

```bash
git clone https://github.com/Trilokx/youtube-to-obsidian.git
cd youtube-to-obsidian

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install yt-dlp
# Optional: preferred transcript provider
python -m pip install youtube-transcript-api
```

Verify the tools:

```bash
python3 --version
yt-dlp --version
python3 -c "import youtube_transcript_api; print(youtube_transcript_api.__version__)"
```

## Use as an agent skill

Copy or symlink this repository into the skills directory used by your agent — for example `~/.codex/skills/youtube-to-obsidian`, `~/.claude/skills/youtube-to-obsidian`, or the equivalent Orca/DSH skills location. Then point `OBSIDIAN_CAPTURE_VAULT` at your vault and ask the agent to capture a YouTube link:

```text
Use the youtube-to-obsidian skill to save this video to my vault: https://www.youtube.com/watch?v=ubzhh4kMCLo
```

The agent follows `SKILL.md`: search the vault, prepare the source, read the full transcript, write the note, and validate it. `agents/openai.yaml` provides optional interface metadata for Codex-style skill loaders.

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

## Configuration

| Environment variable | Purpose | Default |
|---|---|---|
| `OBSIDIAN_CAPTURE_VAULT` | Flat Obsidian vault root | `~/Obsidian` |
| `OBSIDIAN_CAPTURE_TMPDIR` | Directory for prepared manifests/transcripts | System temp dir |
| `OBSIDIAN_CAPTURE_YTDLP` | Path or name of the `yt-dlp` executable | `yt-dlp` |
| `OBSIDIAN_CAPTURE_PYTHON` | Python used for the optional captions lookup | Current Python |

## Note format

Notes are Markdown files directly in the vault root, named `YYYY-MM-DD--source--semantic-slug.md`. Write the body in the language the user requests; English is the default.

The validator requires complete frontmatter:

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
transcript_sha256: "..."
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

Validation requires a synthesized body of at least 1200 characters with no raw transcript dump, placeholder, `TODO`, or prepared-only marker. Also keep content files directly in the vault root and use filename-only wikilinks such as `[[concept--risk-management]]`.

## Privacy and security

- Read-only public sources only: no cookies, browser sessions, account configuration, paywalls, private tokens, or paid transcription/model APIs.
- Preparation writes only to a private temporary directory and never modifies the vault.
- The helper rejects non-HTTP(S) URLs, embedded credentials, localhost, and private/link-local addresses before network access.
- No secrets or personal paths are required in notes or commands.

## Limitations

- Transcripts depend on captions available for the video. If neither `youtube-transcript-api` nor `yt-dlp` can obtain captions, the helper reports a null `transcript_path`; it does not fabricate a transcript.
- Local audio transcription (for example with Whisper) is not a bundled fallback; use it only when it is demonstrably installed and verified on the host.
- Automatic captions can contain transcription errors, and metadata can be incomplete. Record material uncertainty in `## Limitations` and lower `confidence` when needed.
- Synthesized notes preserve established technical terms and follow the requested output language; English is the default.
- The structural validator is a quality gate, not a substitute for the agent's semantic second pass.

## Development and tests

```bash
python3 -m unittest discover -s tests -v
```

The 14 offline tests cover URL validation, private-host rejection, filename/ID extraction, and validator behavior (valid fixtures, missing headings, missing `processed`, short bodies, nested notes, and unsafe source URLs). CI runs the same tests on Python 3.11, 3.12, and 3.13.

## Repository layout

```text
.github/workflows/test.yml   CI: offline unit tests on Python 3.11–3.13
agents/openai.yaml           Optional Codex-style skill metadata
scripts/link.py              Prepare transcripts / validate finished notes
tests/test_link.py           Offline standard-library tests
SKILL.md                     Agent workflow instructions
README.md                    This file
LICENSE                      MIT License
```

## License

[MIT](LICENSE) © 2026 Trilokx.

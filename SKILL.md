---
name: youtube-to-obsidian
description: Turn a public YouTube, youtu.be, Shorts, or YouTube Live URL into a finished, validated source note in a flat Obsidian vault. Use when the user shares a substantive YouTube link for analysis, asks for a video transcript or summary, or wants a YouTube source saved to Obsidian.
---

# YouTube to Obsidian

Turn one public YouTube URL into one finished, validated Obsidian source note. The skill is agent-agnostic and works with any assistant or coding agent that can read Markdown instructions and run a Python command, and it uses only Python's standard library plus optional public-source tools. It never writes to the vault during preparation; the agent writes and validates the final note.

Run commands from the skill directory, or replace `scripts/link.py` with the full path to the bundled helper. `--prepare` only reads public source data and writes private temporary files. `--validate` only checks an existing note.

## Configuration

- `OBSIDIAN_CAPTURE_VAULT` — absolute path to the flat Obsidian vault root. Defaults to `~/Obsidian` when unset.
- `OBSIDIAN_CAPTURE_TMPDIR` — directory for prepared manifests and transcripts. Defaults to the system temporary directory under an `obsidian-capture-*` subdirectory.
- `OBSIDIAN_CAPTURE_YTDLP` — `yt-dlp` executable. Defaults to `yt-dlp` on `PATH`.
- `OBSIDIAN_CAPTURE_PYTHON` — Python interpreter used for the optional `youtube-transcript-api` lookup. Defaults to the interpreter running `link.py`.

Always set `OBSIDIAN_CAPTURE_VAULT` when the vault is not at `~/Obsidian`, and quote paths:

```bash
export OBSIDIAN_CAPTURE_VAULT="$HOME/Obsidian"
```

## Workflow

1. Resolve the vault and read its governance notes. If the vault root contains `AGENTS.md`, `NOTE-SCHEMA.md`, or `ROUTING.md`, read the applicable rules before writing. Keep every content file directly in the vault root; never create inbox, source, category, template, or asset folders unless the vault contract explicitly allows them.
2. Extract the video ID and search the vault for both the exact URL and the ID. Update an existing durable source note instead of creating a duplicate. Do not resummarize an already processed identical source unless the user asks or the source changed.
3. Prepare metadata and the timestamped transcript without touching the vault:

   ```bash
   python3 scripts/link.py --prepare "YOUTUBE_URL" --compact
   ```

   The helper validates that the URL is a public HTTP(S) URL, fetches metadata with `yt-dlp`, and tries available captions through `youtube-transcript-api` first and `yt-dlp` subtitles second. It writes a manifest and transcript to a private temporary directory and prints a JSON summary with `transcript_path`, `transcript_method`, `transcript_language`, `transcript_estimated_tokens`, `transcript_sha256`, `source_id`, `suggested_filename`, and the resolved `vault` path. The output is marked `stage: prepared_only` and is not a finished note.
4. Check `transcript_path`. If it is null, do not disguise metadata, a title, or a description as a transcript summary. Do not claim local audio transcription unless a local transcription tool is demonstrably installed and verified on that host; it is not a bundled fallback. Report the exact extraction limitation and stop, or lower confidence and clearly label the scope only if the user accepts a metadata-only note.
5. Read the complete transcript once into the working context. Preserve timestamps for important claims, examples, rules, numbers, and caveats. Do not paste the raw transcript into the final note. For an unusually long transcript, inspect `transcript_estimated_tokens` first and process timestamped sections without rereading overlapping text.
6. Write one natural synthesis as a Markdown file directly in the vault root, named `YYYY-MM-DD--source--semantic-slug.md`. Use the language the user requested (English by default; follow the vault's language convention when one exists). The slug must be a semantic title, not only a raw video or source ID, with at least three slug words. Include complete YAML frontmatter with all of these keys:
   - `uid`, `title`, `type: source`, `status: processed`, `created`, `modified`, `date`, `source`, `tier`, `domain`, `area`, `project`, `topics`, `tags`, `people`, `agents`, `links`, `assets`, `confidence`, `review`;
   - source fields: `source_kind: youtube`, `source_url`, `source_id`, `channel`, `duration`, `captured_at`, `transcript_sha256`, `transcript_method`, `processed: true`.

   Use semantic `domain`, `area`, `topics`, and `tags`; never use generic `capture` or `captured-media` labels. Relate notes with `links` and filename-only wikilinks such as `[[concept--risk-management]]`, never path-qualified links. Keep established technical terms where natural. Include these exact headings:

   - `## Executive Summary`
   - `## Key Insights`
   - `## Practical Applications`
   - `## Limitations`
   - `## Sources`

   Preserve concrete numbers, rules, examples, caveats, and source attribution. Cover every major theme of the available source, not only its opening segment; long interviews normally need multiple substantive subheadings. Exclude raw transcript dumps, placeholders, TODOs, and administrative scaffolding.
7. Perform a second semantic pass against the transcript. Check coverage, factual grounding, specificity, actionability, and natural language, and rewrite until each dimension is at least 4/5. Explicitly distinguish the video's claims from the agent's interpretation. If extraction was incomplete, say exactly what was unavailable and lower `confidence`.
8. Validate before claiming success:

   ```bash
   python3 scripts/link.py --validate "$OBSIDIAN_CAPTURE_VAULT/FILENAME.md"
   ```

   The validator checks that the note is a `.md` file directly in the configured vault root, that the frontmatter has every required key and nonempty semantic values, that `source_url` is an allowed public URL, that `processed: true` and `status: processed` (or `active`) are present, that no generic `capture`/`captured-media` classification or prepared-only placeholder remains, that all required headings exist, that the body is at least 1200 characters, and that the filename follows `YYYY-MM-DD--source--semantic-slug.md`.
9. Verify that the note sits directly in the vault root and that no content directories were created. Run the vault's sync or health check when the vault governance notes require it.

## Safety and Usage Control

- Read-only public sources only: never use cookies, browser profiles, account configuration, logins, paywalls, private tokens, or paid transcription/model APIs. Never put secrets or personal paths in notes or commands.
- Keep metadata out of model context with `--compact`. Reuse the prepared transcript and manifest within one run; never prepare the same URL twice unnecessarily.
- Prefer one full-source synthesis over map-reduce for transcripts that fit the available context.
- The static validator is a structural gate, not a substitute for the semantic second pass.
- Never claim capture success when preparation, synthesis, validation, or the vault write failed.

## Completion

Reply briefly with the created or updated filename, the transcript method and language, and any material evidence limitation. Mention where the note was saved only when useful.

#!/usr/bin/env python3
"""Prepare and validate high-quality Obsidian source-note captures.

The helper has two deliberately separate stages:

* ``--prepare URL`` fetches metadata (and, for YouTube, a timestamped
  transcript) from a public HTTP(S) source into a private temporary directory.
  It never writes to the Obsidian vault. Its output is marked
  ``stage: prepared_only`` and is explicitly *not* a finished source note.
* ``--validate PATH`` runs the structural quality gate on a finished source
  note that an agent wrote directly in the vault root.

Source access is read-only and public: the helper rejects non-HTTP(S) URLs,
embedded credentials and local/private hosts, and it never uses cookies,
account configuration, logins, paywalls or paid transcription/model APIs.
"""
from __future__ import annotations

import datetime
import hashlib
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urlparse


# Used when OBSIDIAN_CAPTURE_VAULT is not set. Override it with the environment
# variable or change this fallback to match your local Obsidian vault.
DEFAULT_VAULT = Path.home() / "Obsidian"
REQUIRED_KEYS = {
    "uid", "title", "type", "status", "created", "modified", "date",
    "source", "tier", "domain", "area", "project", "topics", "tags",
    "people", "agents", "links", "assets", "confidence", "review",
}
REQUIRED_NONEMPTY_KEYS = ("uid", "title", "domain", "area", "topics", "tags")
REQUIRED_SOURCE_FIELDS = ("source_kind", "source_url", "captured_at")
REQUIRED_SOURCE_HEADINGS = (
    "## Executive Summary",
    "## Key Insights",
    "## Practical Applications",
    "## Limitations",
    "## Sources",
)
PREPARED_ONLY_MARKER = "PREPARED ONLY"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def vault_root():
    override = os.environ.get("OBSIDIAN_CAPTURE_VAULT")
    return Path(override or DEFAULT_VAULT).expanduser().resolve()


def temp_base():
    override = os.environ.get("OBSIDIAN_CAPTURE_TMPDIR")
    base = Path(override).expanduser() if override else Path(tempfile.gettempdir())
    base.mkdir(parents=True, exist_ok=True)
    return base


def yt_dlp_binary():
    return os.environ.get("OBSIDIAN_CAPTURE_YTDLP", "yt-dlp")


def transcript_python():
    return os.environ.get("OBSIDIAN_CAPTURE_PYTHON") or sys.executable


def write_private_text(path, text):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


def normalize_source_url(url):
    if not isinstance(url, str):
        raise ValueError("source URL must be a string")
    value = url.strip()
    if not value:
        raise ValueError("source URL is required")
    if any(character.isspace() or ord(character) < 32 for character in value):
        raise ValueError("source URL must not contain whitespace or control characters")
    if value.startswith("-"):
        raise ValueError("source URL must be a public http(s) URL, not an option")
    parsed = urlparse(value)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("source URL must use http or https")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("source URL must not contain credentials")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("source URL must include a hostname")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(
        (".localhost", ".local", ".internal", ".home.arpa")
    ):
        raise ValueError("source URL must point to a public host, not a local or private address")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    ):
        raise ValueError("source URL must point to a public host, not a local or private address")
    return value


def is_youtube_url(url):
    host = urlparse(url).netloc.lower().split(":", 1)[0]
    return host in {"youtu.be", "www.youtu.be", "youtube.com", "www.youtube.com", "m.youtube.com"}


def video_id(url):
    parsed = urlparse(url)
    host = parsed.netloc.lower().split(":", 1)[0]
    if host in {"youtu.be", "www.youtu.be"}:
        candidate = parsed.path.strip("/").split("/", 1)[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{6,}", candidate):
            return candidate
    if host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        candidate = parse_qs(parsed.query).get("v", [""])[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{6,}", candidate):
            return candidate
        match = re.match(r"/(?:shorts|live|embed)/([A-Za-z0-9_-]{6,})", parsed.path)
        if match:
            return match.group(1)
    match = re.search(r"(?:youtu\.be/|[?&]v=|(?:shorts|live|embed)/)([A-Za-z0-9_-]{6,})", url)
    return match.group(1) if match else hashlib.sha256(url.encode()).hexdigest()[:12]


def slugify(value):
    value = value.lower().encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:80] or "untitled-source"


def metadata(url):
    source_kind = "youtube" if is_youtube_url(url) else "article"
    try:
        result = subprocess.run(
            [
                yt_dlp_binary(),
                "--ignore-config",
                "--no-update",
                "--no-playlist",
                "--skip-download",
                "--dump-single-json",
                "--",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if result.returncode == 0 and result.stdout.strip():
            raw = json.loads(result.stdout)
            return {
                "source_kind": source_kind,
                "title": raw.get("title") or url,
                "channel": raw.get("channel") or raw.get("uploader") or "",
                "duration": raw.get("duration_string") or "",
                "upload_date": raw.get("upload_date") or "",
                "source_language": raw.get("language") or "",
                "description": raw.get("description") or "",
                "webpage_url": raw.get("webpage_url") or url,
            }
        if result.stderr.strip():
            print(f"metadata warning: {result.stderr.strip()}", file=sys.stderr)
    except Exception as exc:
        print(f"metadata warning: {exc}", file=sys.stderr)
    return {
        "source_kind": source_kind,
        "title": url,
        "channel": "",
        "duration": "",
        "upload_date": "",
        "source_language": "",
        "description": "",
        "webpage_url": url,
    }


def clean_caption_text(value):
    value = html.unescape(str(value or "")).replace("\n", " ")
    value = re.sub(r"\s+", " ", value).strip()
    if re.fullmatch(r"\[(?:music|muziek|applause|applaus|silence)\]", value, re.IGNORECASE):
        return ""
    return value


def timestamp(seconds):
    total = max(0, int(float(seconds or 0)))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"


def format_snippets(snippets, bucket_seconds=30):
    buckets = []
    current_bucket = None
    current_texts = []
    previous = None
    for snippet in snippets:
        text = clean_caption_text(snippet.get("text", ""))
        if not text or text == previous:
            continue
        previous = text
        start = float(snippet.get("start", 0) or 0)
        bucket = int(start // bucket_seconds) * bucket_seconds
        if current_bucket is not None and bucket != current_bucket:
            buckets.append(f"[{timestamp(current_bucket)}] {' '.join(current_texts)}")
            current_texts = []
        current_bucket = bucket
        current_texts.append(text)
    if current_bucket is not None and current_texts:
        buckets.append(f"[{timestamp(current_bucket)}] {' '.join(current_texts)}")
    return "\n".join(buckets).strip() + ("\n" if buckets else "")


def transcript_api_for(vid, path, languages):
    raw_path = path.parent / f"{vid}.youtube-transcript-api.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    code = (
        "import json;"
        "from youtube_transcript_api import YouTubeTranscriptApi;"
        f"t=YouTubeTranscriptApi().fetch(video_id={vid!r},languages={languages!r});"
        "payload={'language':getattr(t,'language_code',''),'is_generated':getattr(t,'is_generated',None),"
        "'snippets':t.to_raw_data()};"
        f"open({str(raw_path)!r},'w',encoding='utf-8').write(json.dumps(payload,ensure_ascii=False))"
    )
    try:
        result = subprocess.run(
            [str(transcript_python()), "-c", code],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if result.returncode == 0 and raw_path.exists():
            payload = json.loads(raw_path.read_text(encoding="utf-8"))
            text = format_snippets(payload.get("snippets", []))
            if text:
                write_private_text(path, text)
                return {
                    "path": path,
                    "method": "youtube-transcript-api",
                    "language": payload.get("language", ""),
                    "is_generated": payload.get("is_generated"),
                }
        if result.stderr.strip():
            print(f"youtube-transcript-api warning: {result.stderr.strip()}", file=sys.stderr)
    except Exception as exc:
        print(f"youtube-transcript-api warning: {exc}", file=sys.stderr)
    finally:
        raw_path.unlink(missing_ok=True)
    return None


def snippets_from_json3(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    snippets = []
    for event in raw.get("events", []):
        text = "".join(segment.get("utf8", "") for segment in event.get("segs", []))
        if text:
            snippets.append({
                "text": text,
                "start": float(event.get("tStartMs", 0) or 0) / 1000,
                "duration": float(event.get("dDurationMs", 0) or 0) / 1000,
            })
    return snippets


def yt_dlp_transcript_for(url, vid, path, source_language=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    preferred = []
    if source_language:
        base_language = source_language.split("-", 1)[0]
        preferred.extend([
            f"{source_language}-orig", source_language,
            f"{base_language}-orig", base_language,
        ])
    preferred.extend(["nl-orig", "nl", "en-orig", "en", "en-US", "en-GB"])
    language_priority = list(dict.fromkeys(preferred))
    try:
        with tempfile.TemporaryDirectory(prefix=f"{vid[:32]}-subs-", dir=path.parent) as temp_dir:
            output = str(Path(temp_dir) / "%(id)s.%(ext)s")
            result = subprocess.run(
                [
                    yt_dlp_binary(),
                    "--ignore-config",
                    "--no-update",
                    "--no-playlist",
                    "--skip-download",
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs", ",".join(language_priority),
                    "--sub-format", "json3",
                    "--output", output,
                    "--",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            candidates = list(Path(temp_dir).glob("*.json3"))
            if not candidates:
                if result.stderr.strip():
                    print(f"yt-dlp subtitle warning: {result.stderr.strip()}", file=sys.stderr)
                return None

            def rank(candidate):
                name = candidate.name
                for index, language in enumerate(language_priority):
                    if f".{language}." in name:
                        return index
                return len(language_priority)

            selected = min(candidates, key=rank)
            text = format_snippets(snippets_from_json3(selected))
            if not text:
                return None
            write_private_text(path, text)
            language = next(
                (language for language in language_priority if f".{language}." in selected.name),
                "",
            )
            return {
                "path": path,
                "method": "yt-dlp-subtitles",
                "language": language,
                "is_generated": None,
            }
    except Exception as exc:
        print(f"yt-dlp subtitle warning: {exc}", file=sys.stderr)
        return None


def transcript_for(url, vid, source_language, run_dir):
    path = run_dir / f"{vid}.txt"
    base_language = source_language.split("-", 1)[0] if source_language else ""
    languages = list(dict.fromkeys([
        source_language, base_language, "nl", "nl-NL", "en", "en-US", "en-GB",
    ]))
    languages = [language for language in languages if language]
    result = transcript_api_for(vid, path, languages)
    if result:
        return result
    return yt_dlp_transcript_for(url, vid, path, source_language=source_language)


def prepare(url, compact=False):
    source_url = normalize_source_url(url)
    run_dir = Path(tempfile.mkdtemp(prefix="obsidian-capture-", dir=temp_base()))
    os.chmod(run_dir, 0o700)
    meta = metadata(source_url)
    vid = video_id(source_url)
    transcript = (
        transcript_for(source_url, vid, meta.get("source_language", ""), run_dir)
        if meta["source_kind"] == "youtube" else None
    )
    transcript_path = transcript["path"] if transcript else None
    transcript_text = transcript_path.read_text(encoding="utf-8") if transcript_path else ""
    today = utc_now().strftime("%Y-%m-%d")
    manifest = {
        **meta,
        "stage": "prepared_only",
        "is_finished_source_note": False,
        "vault_written": False,
        "validated": False,
        "source_url": source_url,
        "source_id": vid,
        "captured_at": utc_now().strftime("%Y-%m-%d %H:%M:%SZ"),
        "source_rights": {
            "public_url_only": True,
            "credentials_used": False,
            "cookies_used": False,
            "paid_api_used": False,
            "vault_write": False,
        },
        "transcript_path": str(transcript_path) if transcript_path else None,
        "transcript_chars": len(transcript_text),
        "transcript_estimated_tokens": (len(transcript_text) + 3) // 4,
        "transcript_sha256": hashlib.sha256(transcript_text.encode()).hexdigest() if transcript_text else None,
        "transcript_method": transcript.get("method") if transcript else None,
        "transcript_language": transcript.get("language") if transcript else None,
        "transcript_is_generated": transcript.get("is_generated") if transcript else None,
        "suggested_filename": f"{today}--source--{slugify(meta['title'])}.md",
        "vault": str(vault_root()),
        "requirements": [
            "This is prepared source material only; it is not a finished source note.",
            "Synthesize the entire available source; do not paste a raw transcript excerpt.",
            "Use semantic topics/tags; never use generic capture or captured-media labels.",
            "Write a finished note with processed: true and status: processed.",
            "Include Executive Summary, Key Insights, Practical Applications, Limitations, and Sources.",
            "Write directly in the vault root and run --validate before reporting success.",
        ],
    }
    manifest_path = run_dir / f"{vid}.json"
    write_private_text(
        manifest_path,
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    )
    output = {**manifest, "manifest_path": str(manifest_path)}
    if compact:
        output.pop("description", None)
        output.pop("requirements", None)
    print(json.dumps(output, ensure_ascii=False, indent=2))
    print(
        "PREPARED ONLY: no Obsidian note was written or validated. "
        "This is prepared source material, not a finished source note. "
        "Synthesize the complete source, write the root note yourself, and "
        "run --validate before reporting success."
    )
    return output


def frontmatter_parts(text):
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise ValueError("missing YAML frontmatter")
    yaml_text, body = text[4:].split("\n---\n", 1)
    keys = set()
    for line in yaml_text.splitlines():
        match = re.match(r"^([A-Za-z0-9_-]+):", line)
        if match:
            keys.add(match.group(1))
    return yaml_text, body, keys


def _field_value(yaml_text, key):
    match = re.search(rf"^{re.escape(key)}:\s*(.*)$", yaml_text, re.MULTILINE)
    return match.group(1).strip() if match else None


def _has_nonempty_value(yaml_text, key):
    lines = yaml_text.splitlines()
    for index, line in enumerate(lines):
        match = re.match(rf"^{re.escape(key)}:\s*(.*)$", line)
        if not match:
            continue
        inline = match.group(1).strip()
        if inline not in {"", '""', "''", "[]", "{}", "null", "Null", "NULL", "~"}:
            return True
        for next_line in lines[index + 1:]:
            if not next_line.strip():
                continue
            if not next_line.startswith((" ", "\t", "-")):
                break
            stripped = next_line.strip()
            if stripped.startswith("-"):
                if stripped[1:].strip() not in {"", '""', "''"}:
                    return True
            elif ":" in stripped:
                if stripped.split(":", 1)[1].strip() not in {
                    "", '""', "''", "[]", "{}", "null", "Null", "NULL", "~",
                }:
                    return True
        return False
    return False


def validate(raw_path):
    root = vault_root()
    path = Path(raw_path).expanduser().resolve()
    if path.parent != root or path.suffix.lower() != ".md":
        raise ValueError("final note must be one Markdown file directly in the vault root")
    if not path.is_file():
        raise ValueError("final note must be an existing Markdown file")
    text = path.read_text(encoding="utf-8")
    yaml_text, body, keys = frontmatter_parts(text)
    missing = sorted(REQUIRED_KEYS - keys)
    if missing:
        raise ValueError(f"missing YAML keys: {', '.join(missing)}")
    for key in REQUIRED_NONEMPTY_KEYS:
        if not _has_nonempty_value(yaml_text, key):
            raise ValueError(f"YAML key {key} must have a semantic value")
    for key in REQUIRED_SOURCE_FIELDS:
        if not _has_nonempty_value(yaml_text, key):
            raise ValueError(f"source note must include {key}")
    source_url = (_field_value(yaml_text, "source_url") or "").strip().strip('"').strip("'")
    try:
        normalize_source_url(source_url)
    except ValueError as exc:
        raise ValueError(f"source_url is not an allowed public source: {exc}") from exc
    if not re.search(r"^processed:\s*true\s*$", yaml_text, re.MULTILINE):
        raise ValueError("source note must contain processed: true")
    if not re.search(r"^status:\s*(processed|active)\s*$", yaml_text, re.MULTILINE):
        raise ValueError("source note status must be processed or active")
    classification = "\n".join(
        line for line in yaml_text.splitlines() if re.match(r"^(topics|tags|area):", line)
    )
    if re.search(r"(?i)\b(capture|captured-media)\b", classification):
        raise ValueError("generic capture/captured-media classification is forbidden")
    forbidden = (
        "Hermes: add",
        "Hermes: synthesize",
        "## Transcript excerpt",
        "_(geen transcript",
        "TODO",
        PREPARED_ONLY_MARKER,
    )
    if any(marker in text for marker in forbidden):
        raise ValueError("draft placeholder, prepared-only material or raw transcript section remains")
    missing_headings = [
        heading for heading in REQUIRED_SOURCE_HEADINGS
        if not re.search(rf"^{re.escape(heading)}\s*$", body, re.MULTILINE)
    ]
    if missing_headings:
        raise ValueError(f"missing source-note sections: {', '.join(missing_headings)}")
    if len(body.strip()) < 1200:
        raise ValueError("source synthesis is too short to be useful")
    match = re.fullmatch(r"\d{4}-\d{2}-\d{2}--source--(.+)\.md", path.name)
    if not match or len([part for part in match.group(1).split("-") if part]) < 3:
        raise ValueError("filename must use a semantic title slug, not only a raw source id")
    result = {
        "valid": True,
        "path": str(path),
        "body_chars": len(body.strip()),
        "vault_root": str(root),
    }
    print(json.dumps(result, ensure_ascii=False))
    return result


def feed():
    for path in sorted(vault_root().glob("*--source--*.md"))[-12:]:
        print(path.name)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    compact = "--compact" in args
    args = [arg for arg in args if arg != "--compact"]
    if not args:
        print(__doc__)
        return 2
    if args[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    if args[0] == "--feed":
        if len(args) != 1:
            raise ValueError("usage: link.py --feed")
        feed()
        return 0
    if args[0] == "--validate":
        if len(args) != 2:
            raise ValueError("usage: link.py --validate /absolute/path/to/note.md")
        validate(args[1])
        return 0
    if args[0] == "--prepare":
        if len(args) != 2:
            raise ValueError("usage: link.py --prepare URL [--compact]")
        prepare(args[1].strip(), compact=compact)
        return 0
    if args[0].startswith("-"):
        raise ValueError("usage: link.py --prepare URL [--compact] | --validate PATH | --feed")
    if len(args) != 1:
        raise ValueError("usage: link.py --prepare URL [--compact] | --validate PATH | --feed")
    prepare(args[0].strip(), compact=compact)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)

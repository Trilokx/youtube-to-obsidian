"""Offline tests for scripts/link.py.

These tests never access the network and never touch a real Obsidian vault.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "link.py"
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import link  # noqa: E402


def valid_note() -> str:
    return """---
uid: 2026-01-15--source--example-video-note
title: "Example video: a concise summary"
type: source
status: processed
created: 2026-01-15
modified: 2026-01-15
date: 2026-01-15
source: youtube
tier: personal
domain: knowledge-management
area: research
project: example-project
topics: [note-taking, summarization, obsidian]
tags: [youtube, source-notes]
people: []
agents: []
links: ["[[concept--flat-vault]]"]
assets: []
confidence: medium
review: on-demand
source_kind: youtube
source_url: "https://www.youtube.com/watch?v=ubzhh4kMCLo"
source_id: ubzhh4kMCLo
channel: "Example Channel"
duration: "20:07"
captured_at: "2026-01-15T10:00:00Z"
transcript_sha256: "0000000000000000000000000000000000000000000000000000000000000000"
transcript_method: "yt-dlp-subtitles"
processed: true
---

# Example video

## Executive Summary

This example video explains how to turn a loose source into a durable note. The speaker emphasizes that you first check your existing notes and only then add new material. The main argument is that one well-written summary is worth more than several raw excerpts that become hard to find later. The video follows a concrete four-step method and uses a twenty-minute conversation as an example.

## Key Insights

The first step is always to search for an existing note about the same topic. If one exists, update it instead of creating a second copy. Then read the entire source and mark the timestamps of statements, rules, and numbers that must be verifiable later. The speaker suggests a threshold of about five concrete examples per source. Finally, write a second version that critically reviews coverage, factual support, specificity, and natural language.

## Practical Applications

Use this method for every substantive video you want to keep. Store the note directly in the root of your vault and use filenames only as wikilinks so the note stays portable. Add a clear source reference, publication date, and duration. When a transcript is missing, state that limitation explicitly in the Limitations section and lower confidence. When the source material is unclear, separate the video's claims from your own interpretation.

## Limitations

This example is fictional and exists only to show the structure of a valid note. Automatic captions can contain errors in names and wording, and the visuals were not checked. The validator checks structure only, not factual accuracy.

## Sources

- [Example video](https://www.youtube.com/watch?v=ubzhh4kMCLo), Example Channel, duration 20:07, retrieved on 15 January 2026.
- Related note: [[concept--flat-vault]].
"""


class UrlValidationTests(unittest.TestCase):
    def test_rejects_local_hosts_and_private_addresses(self):
        urls = [
            "http://localhost/watch?v=abc123",
            "http://video.localhost/watch?v=abc123",
            "http://printer.local/file",
            "http://service.internal/video",
            "http://device.home.arpa/",
            "http://127.0.0.1/watch?v=abc123",
            "http://10.0.0.5/watch?v=abc123",
            "http://192.168.1.20/watch?v=abc123",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::1]/watch?v=abc123",
            "http://0.0.0.0/",
        ]
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    link.normalize_source_url(url)

    def test_rejects_embedded_credentials(self):
        urls = [
            "https://user:secret@www.youtube.com/watch?v=ubzhh4kMCLo",
            "https://user@www.youtube.com/watch?v=ubzhh4kMCLo",
            "http://admin:@example.com/video",
        ]
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    link.normalize_source_url(url)

    def test_rejects_invalid_url_forms(self):
        urls = [
            "",
            "   ",
            "ftp://example.com/video",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "-https://www.youtube.com/watch?v=ubzhh4kMCLo",
            "https://www.youtube.com/watch?v=has space",
            "https:///watch?v=ubzhh4kMCLo",
        ]
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    link.normalize_source_url(url)

    def test_accepts_public_http_urls(self):
        urls = [
            "https://www.youtube.com/watch?v=ubzhh4kMCLo",
            "https://youtu.be/ubzhh4kMCLo",
            "https://example.com/article",
            "http://93.184.216.34/resource",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(link.normalize_source_url(url), url)

    def test_extracts_youtube_video_ids(self):
        cases = {
            "https://www.youtube.com/watch?v=ubzhh4kMCLo": "ubzhh4kMCLo",
            "https://youtu.be/ubzhh4kMCLo?t=30": "ubzhh4kMCLo",
            "https://www.youtube.com/shorts/ubzhh4kMCLo": "ubzhh4kMCLo",
            "https://www.youtube.com/live/ubzhh4kMCLo": "ubzhh4kMCLo",
            "https://www.youtube.com/embed/ubzhh4kMCLo": "ubzhh4kMCLo",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(link.video_id(url), expected)

    def test_default_vault_is_user_configured_location(self):
        self.assertEqual(link.DEFAULT_VAULT, Path.home() / "Obsidian")


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.vault = Path(self._tmp.name).resolve()
        self.env = os.environ.copy()
        self.env["OBSIDIAN_CAPTURE_VAULT"] = str(self.vault)

    def run_validator(self, path: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--validate", str(path)],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=30,
        )

    def write_note(self, name: str, content: str, directory: Path | None = None) -> Path:
        target_dir = directory or self.vault
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_validate_accepts_valid_fixture(self):
        path = self.write_note("2026-01-15--source--example-video-note.md", valid_note())
        result = self.run_validator(path)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["valid"])
        self.assertEqual(payload["vault_root"], str(self.vault))
        self.assertGreaterEqual(payload["body_chars"], 1200)

    def test_validate_rejects_missing_heading(self):
        content = valid_note().replace("## Limitations\n", "")
        self.assertNotEqual(content, valid_note())
        path = self.write_note("2026-01-15--source--missing-heading.md", content)
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing source-note sections", result.stderr)

    def test_validate_rejects_missing_processed_flag(self):
        content = valid_note().replace("processed: true\n", "processed: false\n")
        self.assertNotEqual(content, valid_note())
        path = self.write_note("2026-01-15--source--not-processed.md", content)
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("processed: true", result.stderr)

    def test_validate_rejects_private_or_credentialed_source_url(self):
        for index, url in enumerate(
            [
                "http://localhost/watch?v=ubzhh4kMCLo",
                "https://user:secret@www.youtube.com/watch?v=ubzhh4kMCLo",
            ]
        ):
            with self.subTest(url=url):
                content = valid_note().replace(
                    "https://www.youtube.com/watch?v=ubzhh4kMCLo", url, 1
                )
                self.assertNotEqual(content, valid_note())
                path = self.write_note(
                    f"2026-01-15--source--unsafe-source-{index}.md", content
                )
                result = self.run_validator(path)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("source_url is not an allowed public source", result.stderr)

    def test_validate_rejects_generic_capture_classification(self):
        content = valid_note().replace(
            "topics: [note-taking, summarization, obsidian]",
            "topics: [capture, summarization, obsidian]",
        )
        self.assertNotEqual(content, valid_note())
        path = self.write_note("2026-01-15--source--generic-topic.md", content)
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("generic capture/captured-media classification", result.stderr)

    def test_validate_rejects_short_synthesis(self):
        content = valid_note()
        frontmatter = content.split("## Executive Summary", 1)[0]
        content = frontmatter + (
            "## Executive Summary\n\nBrief.\n\n"
            "## Key Insights\n\nBrief.\n\n"
            "## Practical Applications\n\nBrief.\n\n"
            "## Limitations\n\nBrief.\n\n"
            "## Sources\n\nBrief.\n"
        )
        path = self.write_note("2026-01-15--source--too-short-note.md", content)
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("too short", result.stderr)

    def test_validate_rejects_nested_note(self):
        nested = self.vault / "sources"
        path = self.write_note(
            "2026-01-15--source--nested-video-note.md", valid_note(), directory=nested
        )
        self.assertTrue(nested.is_dir())
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("directly in the vault root", result.stderr)

    def test_validate_rejects_non_semantic_filename(self):
        path = self.write_note("2026-01-15--source--abc123.md", valid_note())
        result = self.run_validator(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("semantic title slug", result.stderr)


if __name__ == "__main__":
    unittest.main()

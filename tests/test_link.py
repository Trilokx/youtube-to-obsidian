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
tags: [youtube, dutch-notes]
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

In deze voorbeeldvideo wordt uitgelegd hoe je een losse bron omzet in een duurzame notitie. De spreker benadrukt dat je eerst de bestaande aantekeningen controleert en pas daarna nieuwe inhoud toevoegt. Het belangrijkste argument is dat één goed geschreven samenvatting meer waarde heeft dan meerdere ruwe fragmenten die later moeilijk terug te vinden zijn. De video gebruikt een concrete werkwijze met vier stappen en een voorbeeld van een gesprek van twintig minuten.

## Key Insights

De eerste stap is altijd zoeken naar een bestaande notitie over hetzelfde onderwerp. Als die er is, werk je die bij in plaats van een tweede kopie aan te maken. Daarna lees je de volledige bron door en markeer je de tijdstippen van uitspraken, regels en getallen die later controleerbaar moeten zijn. De spreker noemt een drempel van ongeveer vijf concrete voorbeelden per bron. Tot slot schrijf je een tweede versie die kritisch kijkt naar dekking, feitelijke onderbouwing, specificiteit en natuurlijk taalgebruik.

## Practical Applications

Gebruik de werkwijze voor iedere inhoudelijke video die je wilt bewaren. Bewaar de notitie direct in de hoofdmap van je kluis en gebruik uitsluitend bestandsnamen als wikilinks, zodat de notitie verplaatsbaar blijft. Voeg een duidelijke bronvermelding, publicatiedatum en duur toe. Wanneer een transcript ontbreekt, noteer je die beperking expliciet in de sectie over beperkingen en verlaag je het vertrouwen. Wanneer bronmateriaal onduidelijk is, scheid je de bewering van de video van je eigen interpretatie.

## Limitations

Het voorbeeld is fictief en dient alleen om de structuur van een geldige notitie te tonen. De automatische ondertiteling kan naam- en taalfouten bevatten en de schermbeelden zijn niet gecontroleerd. De validator controleert uitsluitend de structuur en niet de inhoudelijke juistheid.

## Sources

- [Voorbeeldvideo](https://www.youtube.com/watch?v=ubzhh4kMCLo), Example Channel, duur 20:07, opgehaald op 15 januari 2026.
- Verwante notitie: [[concept--flat-vault]].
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

import hashlib
import html
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

import build_index


class BuildIndexTest(unittest.TestCase):
    def asset(self, package, digest="a" * 64, url="https://example.invalid/package.whl?x=1&y=2"):
        return {
            "name": f"{package.replace('-', '_')}-2.0.1-py3-none-any.whl",
            "browser_download_url": url,
            "digest": f"sha256:{digest}",
        }

    def release(self, assets, publication="2026-12-01T00:00:00Z", release_id=1, draft=False):
        return {"assets": assets, "published_at": publication, "id": release_id, "draft": draft}

    def test_collect_and_render_both_projects(self):
        assets = [self.asset(package) for package in build_index.PROJECTS]
        projects = build_index.collect_wheels([self.release(assets)])
        self.assertEqual(set(projects), set(build_index.PROJECTS))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            build_index.write_site(output, projects)
            simple = (output / "simple/index.html").read_text()
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertTrue((output / ".nojekyll").exists())
            for asset, package in zip(assets, build_index.PROJECTS):
                with self.subTest(package=package):
                    self.assertEqual([w.name for w in projects[package]], [asset["name"]])
                    self.assertIn(f'href="{package}/">{package}</a>', simple)
                    page = (output / "simple" / package / "index.html").read_text()
                    href = html.escape(asset["browser_download_url"] + "#sha256=" + "a" * 64, quote=True)
                    self.assertIn(f'href="{href}"', page)
                    self.assertIn(asset["name"], page)
                    self.assertIn('data-requires-python="&gt;=3.10,&lt;3.14"', page)
                    other = next(a for a in assets if a != asset)
                    self.assertNotIn(other["name"], page)
                    entry = manifest["projects"][package]
                    self.assertEqual(entry["files"][0]["sha256"], "a" * 64)
                    self.assertEqual(entry["content_sha256"], hashlib.sha256(page.encode()).hexdigest())
            self.assertIn(
                "pip install --pre --extra-index-url https://ascend-catlass.github.io/simple/ ascend-catlass</code>",
                (output / "index.html").read_text(),
            )

    def test_each_prefix_is_independent_and_absent_projects_are_skipped(self):
        for package in build_index.PROJECTS:
            with self.subTest(package=package), tempfile.TemporaryDirectory() as directory:
                projects = build_index.collect_wheels([self.release([self.asset(package)])])
                self.assertEqual(list(projects), [package])
                output = Path(directory)
                build_index.write_site(output, projects)
                for candidate in build_index.PROJECTS:
                    page = output / "simple" / candidate / "index.html"
                    self.assertEqual(page.exists(), candidate == package)
                    self.assertEqual(f'href="{candidate}/"' in (output / "simple/index.html").read_text(), candidate == package)

    def test_rebuild_removes_stale_project_page(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            projects = build_index.collect_wheels([self.release([self.asset(p) for p in build_index.PROJECTS])])
            build_index.write_site(output, projects)
            projects["ascend-catlass-dsl"] = []
            build_index.write_site(output, projects)
            self.assertFalse((output / "simple/ascend-catlass-dsl/index.html").exists())
            self.assertNotIn("ascend-catlass-dsl", (output / "simple/index.html").read_text())

    def test_rejects_invalid_digest_for_either_package(self):
        for package in build_index.PROJECTS:
            for digest in (None, "", "sha256:bad", "sha512:" + "a" * 64):
                with self.subTest(package=package, digest=digest):
                    asset = self.asset(package)
                    asset["digest"] = digest
                    with self.assertRaisesRegex(RuntimeError, "SHA256"):
                        build_index.collect_wheels([self.release([asset])])

    def test_ignores_drafts_and_unrelated_assets(self):
        valid = self.asset("ascend-catlass")
        ignored = [{"name": name} for name in ("notes.txt", "ascend_catlass_extra-1-py3-none-any.whl", "ascend_catlass-1.tar.gz")]
        projects = build_index.collect_wheels([
            self.release([self.asset("ascend-catlass-dsl", digest="bad")], draft=True),
            self.release([valid] + ignored),
        ])
        self.assertEqual(list(projects), ["ascend-catlass"])

    def test_rejects_no_wheels(self):
        for releases in ([], [self.release([])], [self.release([self.asset("ascend-catlass")], draft=True)], [self.release([{"name": "notes.txt"}])]):
            with self.subTest(releases=releases), self.assertRaisesRegex(RuntimeError, "No supported wheels"):
                build_index.collect_wheels(releases)
        for projects in ({}, {"ascend-catlass": []}):
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "site"
                with self.assertRaisesRegex(RuntimeError, "No supported wheels"):
                    build_index.write_site(output, projects)
                self.assertFalse(output.exists())

    def test_prefers_newest_release_for_duplicate_filename(self):
        for package in build_index.PROJECTS:
            older = self.release([self.asset(package)], publication="2026-11-30T00:00:00Z", release_id=9)
            newer = self.release([self.asset(package, digest="b" * 64, url="https://example.invalid/new.whl")])
            for releases in ([older, newer], [newer, older]):
                with self.subTest(package=package, order=releases):
                    self.assertEqual(build_index.collect_wheels(releases)[package], [
                        build_index.Wheel(newer["assets"][0]["name"], "https://example.invalid/new.whl", "b" * 64)
                    ])

    def test_rejects_ambiguous_duplicate_filename(self):
        for package in build_index.PROJECTS:
            first = self.release([self.asset(package)])
            second = self.release([self.asset(package, digest="b" * 64)])
            newest = self.release([self.asset(package)], publication="2026-12-02T00:00:00Z")
            for releases in ([first, second], [second, first], [newest, first, second]):
                with self.subTest(package=package, order=releases), self.assertRaisesRegex(RuntimeError, "same publication order"):
                    build_index.collect_wheels(releases)

    def test_identical_duplicate_is_allowed(self):
        for package in build_index.PROJECTS:
            release = self.release([self.asset(package)] * 2)
            self.assertEqual(len(build_index.collect_wheels([release, release])[package]), 1)


if __name__ == "__main__":
    unittest.main()

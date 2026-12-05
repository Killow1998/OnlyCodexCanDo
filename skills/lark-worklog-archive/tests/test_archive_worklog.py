from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from xml.etree import ElementTree as ET


SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parents[1]
SCRIPT_PATH = SKILL_DIR / "scripts" / "archive_worklog.py"
CHECK_PATH = SKILL_DIR / "scripts" / "check.py"
INSTALL_PATH = SKILL_DIR / "scripts" / "install.py"


def load_archive_module():
    spec = importlib.util.spec_from_file_location("archive_worklog_under_test", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_install_module():
    spec = importlib.util.spec_from_file_location("install_under_test", INSTALL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class FakeLark:
    def __init__(self, markdown: str, xml: str | None = None, user_open_id: str = "ou_test"):
        self.doc = "doc-test"
        self.markdown = markdown
        self.xml = xml or '<title id="title-1">05-2026 工作记录</title>'
        self.user_open_id = user_open_id
        self.revision = 1
        self.search_results: list[dict] = []
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str], check: bool = True, **kwargs) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(args))
        if args == ["auth", "status", "--json", "--verify"]:
            return self.completed(
                args,
                {
                    "identity": "user",
                    "identities": {
                        "user": {
                            "status": "ready",
                            "available": True,
                            "tokenStatus": "valid",
                            "openId": self.user_open_id,
                        }
                    },
                },
            )
        if args[:2] == ["docs", "+search"]:
            return self.completed(args, {"data": {"results": self.search_results}})
        if args[:2] == ["docs", "+fetch"]:
            content = self.xml if "--detail" in args else self.markdown
            return self.completed(args, {"data": {"document": {"content": content, "revision_id": self.revision}}})
        if args[:2] == ["docs", "+create"]:
            content = value_after(args, "--content")
            self.markdown = xml_document_to_markdown(content)
            self.revision += 1
            return self.completed(args, {"data": {"document": {"url": self.doc, "revision_id": self.revision}}})
        if args[:2] == ["docs", "+update"]:
            command = value_after(args, "--command")
            if command == "str_replace":
                if getattr(self, "fail_str_replace", False):
                    return subprocess.CompletedProcess(["lark-cli", *args], 1, "", "pattern not found")
                pattern = value_after(args, "--pattern")
                content = value_after(args, "--content")
                if pattern not in self.markdown:
                    return subprocess.CompletedProcess(["lark-cli", *args], 1, "", "pattern not found")
                if getattr(self, "corrupt_str_replace", False):
                    content = content.replace("# 05-20-2026\n\n", "")
                self.markdown = self.markdown.replace(pattern, content, 1)
            elif command == "block_insert_after":
                content_xml = value_after(args, "--content")
                inserted = xml_day_section_to_markdown(content_xml)
                self.markdown = "\n\n".join(part for part in (inserted, self.markdown.strip()) if part)
            elif command == "overwrite":
                content = value_after(args, "--content")
                if content.startswith("@"):
                    content = Path(content[1:]).read_text(encoding="utf-8")
                self.markdown = xml_document_to_markdown(content)
            else:
                return subprocess.CompletedProcess(["lark-cli", *args], 1, "", f"unsupported command {command}")
            self.revision += 1
            return self.completed(args, {"data": {"document": {"revision_id": self.revision}}})
        return subprocess.CompletedProcess(["lark-cli", *args], 1, "", f"unexpected lark args: {args}")

    @staticmethod
    def completed(args: list[str], payload: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["lark-cli", *args], 0, json.dumps(payload), "")

    def commands(self) -> list[str]:
        result: list[str] = []
        for args in self.calls:
            if "--command" in args:
                result.append(value_after(args, "--command"))
        return result

    def count_calls(self, prefix: list[str]) -> int:
        return sum(1 for args in self.calls if args[: len(prefix)] == prefix)


def value_after(args: list[str], flag: str) -> str:
    return args[args.index(flag) + 1]


def xml_day_section_to_markdown(content_xml: str) -> str:
    root = ET.fromstring(f"<root>{content_xml}</root>")
    lines: list[str] = []
    h1 = root.find("h1")
    if h1 is not None and h1.text:
        lines.extend([f"# {h1.text.strip()}", ""])
    ul = root.find("ul")
    if ul is not None:
        lines.extend(xml_list_to_markdown(ul, 0))
    return "\n".join(lines).strip()


def xml_document_to_markdown(content_xml: str) -> str:
    root = ET.fromstring(f"<root>{content_xml}</root>")
    lines: list[str] = []
    for child in root:
        if child.tag == "title":
            continue
        if child.tag == "h1" and child.text:
            if lines:
                lines.append("")
            lines.extend([f"# {child.text.strip()}", ""])
        elif child.tag == "ul":
            lines.extend(xml_list_to_markdown(child, 0))
    return "\n".join(lines).strip()


def xml_list_to_markdown(ul: ET.Element, level: int) -> list[str]:
    lines: list[str] = []
    for li in ul.findall("li"):
        text = (li.text or "").strip()
        if text:
            lines.append(f"{'  ' * level}- {text}")
        child = li.find("ul")
        if child is not None:
            lines.extend(xml_list_to_markdown(child, level + 1))
    return lines


@contextlib.contextmanager
def argv(*args: str):
    old = sys.argv
    sys.argv = ["archive_worklog.py", "--no-cache", "--no-replay-failed", *args]
    try:
        yield
    finally:
        sys.argv = old


class ArchiveWorklogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = load_archive_module()

    @contextlib.contextmanager
    def chdir(self, path: str):
        old = os.getcwd()
        os.chdir(path)
        try:
            yield
        finally:
            os.chdir(old)

    def test_date_and_section_normalization(self) -> None:
        sections = self.mod.split_sections("# 2026-05-20\n\n- new\n\n# 05-19-2026\n\n- old")
        self.assertEqual([date for date, _ in sections], ["05-20-2026", "05-19-2026"])

    def test_today_falls_back_when_windows_tzdata_is_missing(self) -> None:
        with mock.patch.object(self.mod, "ZoneInfo", side_effect=self.mod.ZoneInfoNotFoundError):
            self.assertIsInstance(self.mod.today("Asia/Shanghai"), self.mod.dt.date)
            self.assertIsInstance(self.mod.today("UTC"), self.mod.dt.date)
            self.assertIsInstance(self.mod.today("utc"), self.mod.dt.date)
            with self.assertRaises(SystemExit) as raised:
                self.mod.today("Mars/Base")
        self.assertIn("Install the Python tzdata package", str(raised.exception))

    def test_import_falls_back_when_python_zoneinfo_is_unavailable(self) -> None:
        real_import = __import__

        def import_without_zoneinfo(name, *args, **kwargs):
            if name in {"zoneinfo", "backports.zoneinfo"}:
                raise ImportError(name)
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", new=import_without_zoneinfo):
            module = load_archive_module()

        self.assertIsInstance(module.today("Asia/Shanghai"), module.dt.date)
        self.assertIsInstance(module.today("UTC"), module.dt.date)

    def test_redact_masks_lark_secrets_and_bearer_tokens(self) -> None:
        text = (
            "app_secret: secret-value tenant_access_token=tenant-token "
            "Authorization: Bearer abc.def.ghi refresh_token='refresh-value'"
        )
        redacted = self.mod.redact(text)
        self.assertNotIn("secret-value", redacted)
        self.assertNotIn("tenant-token", redacted)
        self.assertNotIn("abc.def.ghi", redacted)
        self.assertNotIn("refresh-value", redacted)

    def test_grouping_preserves_legacy_subcategories_without_guessing_domains(self) -> None:
        section = """# 05-19-2026

- 验证与测试
  - 清理旧迁移遗留的未知分类，确认跨对话并发保护内容归入飞书 CLI 分类。
- 开发环境
  - 整理 Codex、Claude Code、Gemini CLI 的命令输出配置。
- 其他
  - 工作内容
    - 整理 RL 工作区，建立 /home/user/rl_ws/demo_rl 作为新的统一工作区。
"""
        groups = self.mod.normalize_section_groups(section)
        self.assertEqual(set(groups), {"其他"})
        self.assertEqual(
            self.flatten(groups["其他"]["结果"]),
            ["清理旧迁移遗留的未知分类，确认跨对话并发保护内容归入飞书 CLI 分类。"],
        )
        self.assertEqual(
            self.flatten(groups["其他"]["工作内容"]),
            [
                "整理 Codex、Claude Code、Gemini CLI 的命令输出配置。",
                "整理 RL 工作区，建立 /home/user/rl_ws/demo_rl 作为新的统一工作区。",
            ],
        )

    def test_normalize_section_groups_skips_round_trip_header_placeholders(self) -> None:
        section = """# 05-20-2026

- 其他
  - 工作内容
    - 工作内容
  - 代码与仓库
    - 代码与仓库
  - 验证与测试
    - Windows 路径已本机验证。
"""
        groups = self.mod.normalize_section_groups(section)
        self.assertNotIn("工作内容", groups.get("其他", {}).get("工作内容", []))
        self.assertNotIn("代码与仓库", groups.get("其他", {}).get("代码与仓库", []))
        self.assertIn("Windows 路径已本机验证。", self.flatten(groups["其他"]["结果"]))

    def test_merge_document_appends_same_subcategory_after_existing_items(self) -> None:
        current = """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
"""
        merged = self.mod.merge_document(
            current,
            "05-19-2026",
            ["工作记录 / 知识管理::工作内容::安装到全局 Codex skills。"],
        )
        self.assertLess(merged.index("创建 lark-worklog-archive Skill。"), merged.index("安装到全局 Codex skills。"))

    def test_markdown_to_xml_preserves_nested_lists(self) -> None:
        markdown = """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 Skill。
  - 验证与测试
    - Skill 校验通过。
"""
        xml = self.mod.markdown_to_xml(markdown, "05-2026 工作记录")
        self.assertIn("<li>工作记录 / 知识管理<ul>", xml)
        self.assertIn("<li>工作内容<ul><li>创建 Skill。</li></ul></li>", xml)
        self.assertIn("<li>结果<ul><li>Skill 校验通过。</li></ul></li>", xml)

    def test_markdown_to_xml_renders_work_item_links(self) -> None:
        markdown = """# 05-20-2026

- 工作记录 / 知识管理
  - 工作内容
    - 编写 [使用说明](https://example.com/docx/doc-test)，用于团队查看。
"""
        xml = self.mod.markdown_to_xml(markdown, "05-2026 工作记录")
        self.assertIn('<a href="https://example.com/docx/doc-test">使用说明</a>', xml)
        self.assertIn("，用于团队查看。", xml)

    def test_canonical_item_unescapes_link_markdown(self) -> None:
        item = r"工作记录 / 知识管理::工作内容::编写 \[使用说明\]\(https://example.com/docx/doc-test\)。"
        self.assertEqual(
            self.mod.canonical_item(item),
            "编写 [使用说明](https://example.com/docx/doc-test)。",
        )

    def test_verification_key_normalizes_windows_backslash_runs(self) -> None:
        self.assertEqual(
            self.mod.verification_key(r"运行 python -B -m unittest discover -s skills\\lark-worklog-archive\\tests。"),
            r"运行 python -B -m unittest discover -s skills\lark-worklog-archive\tests。",
        )

    def test_markdown_section_replace_is_risky_for_windows_and_markdown_escapes(self) -> None:
        self.assertFalse(
            self.mod.markdown_section_replace_is_risky("# 05-20-2026\n\n- 工作记录 / 知识管理\n  - 工作内容\n    - 创建 Skill。")
        )
        self.assertTrue(
            self.mod.markdown_section_replace_is_risky(
                r"# 05-20-2026\n\n- 工作记录 / 知识管理\n  - 验证与测试\n    - 运行 skills\lark-worklog-archive\tests。"
            )
        )
        self.assertTrue(
            self.mod.markdown_section_replace_is_risky("# 05-20-2026\n\n- 清理 __pycache__。")
        )

    def test_canonical_item_unescapes_markdown_underscore(self) -> None:
        self.assertEqual(self.mod.canonical_item(r"清理 \_\_pycache\_\_。"), "清理 __pycache__。")

    def test_canonical_item_unescapes_repeated_lark_markdown_punctuation(self) -> None:
        self.assertEqual(
            self.mod.canonical_item(r"同步到 \\\\\\\~/.codex/skills，并清理 \\_\\_pycache\\_\\_。"),
            "同步到 ~/.codex/skills，并清理 __pycache__。",
        )

    def test_normalize_date_section_cleans_lark_markdown_escape_amplification(self) -> None:
        section = r"""# 05-25-2026

- Agent 工具 / 自动化
  - 工作内容
    - 同步到 \\\\\\\~/.codex/skills，并清理 \\_\\_pycache\\_\\_。
"""
        normalized = self.mod.normalize_date_section("05-25-2026", section)
        self.assertIn("同步到 ~/.codex/skills，并清理 __pycache__。", normalized)
        self.assertNotIn(r"\~", normalized)
        self.assertNotIn(r"\_", normalized)

    def test_has_author_signature_does_not_treat_windows_paths_as_authors(self) -> None:
        self.assertTrue(self.mod.has_author_signature("Alice：完成任务"))
        self.assertTrue(self.mod.has_author_signature("Alice: 完成任务"))
        self.assertFalse(self.mod.has_author_signature(r"C:\repo\worklog updated"))
        self.assertFalse(self.mod.has_author_signature("D:/repo/worklog updated"))

    def test_section_signature_tolerates_lark_markdown_escaping(self) -> None:
        expected = r"""# 05-20-2026

- 工作记录 / 知识管理
  - 验证与测试
    - 运行 python -B -m unittest discover -s skills\\lark-worklog-archive\\tests，清理 __pycache__。
"""
        actual = r"""# 05-20-2026

- 工作记录 / 知识管理
  - 验证与测试
    - 运行 python -B -m unittest discover -s skills\\\lark-worklog-archive\\\tests，清理 \_\_pycache\_\_。
"""
        self.assertEqual(self.mod.section_signature(actual), self.mod.section_signature(expected))

    def test_repair_notes_report_excessive_markdown_escaping(self) -> None:
        section = r"""# 05-20-2026

- 工作记录 / 知识管理
  - 验证与测试
    - 运行 python -B -m unittest discover -s skills\\\\\\\\\lark-worklog-archive\\\\\\\\\tests。
  - 开发环境
    - 清理 \\\*\\\*pycache\\\*\\\* 目录。
"""
        notes = self.mod.repair_notes(section)
        self.assertIn("05-20-2026: 2 item(s) contain excessive Markdown/Windows path escaping", notes)

    def test_verify_items_accepts_prefixed_items_and_windows_path_round_trip(self) -> None:
        fake = FakeLark(
            r"""# 05-20-2026

- 工作记录 / 知识管理
  - 验证与测试
    - 运行 python -B -m unittest discover -s skills\lark-worklog-archive\tests，36 tests OK。
"""
        )
        self.mod.run_lark = fake
        revision = self.mod.verify_items(
            fake.doc,
            "05-20-2026",
            [
                r"工作记录 / 知识管理::验证与测试::运行 python -B -m unittest discover -s skills\\lark-worklog-archive\\tests，36 tests OK。"
            ],
        )
        self.assertEqual(revision, 1)

    def test_main_same_day_uses_guarded_section_replace_and_verifies(self) -> None:
        fake = FakeLark(
            """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-19",
                "--item",
                "工作记录 / 知识管理::工作内容::安装到全局 Codex skills。",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("str_replace", fake.commands())
        self.assertNotIn("overwrite", fake.commands())
        self.assertIn("Updated worklog 05-2026 工作记录 for 05-19-2026 with 1 item(s).", output.getvalue())
        self.assertNotIn(fake.doc, output.getvalue())
        self.assertTrue(fake.markdown.startswith("# 05-19-2026"))
        self.assertLess(fake.markdown.index("创建 lark-worklog-archive Skill。"), fake.markdown.index("安装到全局 Codex skills。"))

    def test_main_same_day_uses_overwrite_for_windows_escape_sensitive_content(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                r"工作记录 / 知识管理::验证与测试::Windows 验证：运行 python -B -m unittest discover -s skills\lark-worklog-archive\tests，并确认 __pycache__ 正常显示。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertNotIn("str_replace", fake.commands())
        self.assertIn("overwrite", fake.commands())
        self.assertIn(r"skills\lark-worklog-archive\tests", fake.markdown)
        self.assertIn("__pycache__", fake.markdown)

    def test_main_same_day_falls_back_to_overwrite_when_section_replace_fails(self) -> None:
        fake = FakeLark(
            """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
"""
        )
        fake.fail_str_replace = True
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-19",
                "--item",
                "工作记录 / 知识管理::工作内容::安装到全局 Codex skills。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertEqual(fake.commands().count("str_replace"), 1)
        self.assertIn("overwrite", fake.commands())
        self.assertIn("安装到全局 Codex skills。", fake.markdown)

    def test_main_refuses_automatic_overwrite_for_unsupported_xml(self) -> None:
        fake = FakeLark(
            """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 保留原记录。
""",
            xml='<title id="title-1">05-2026 工作记录</title><image id="image-1" token="asset"/>',
        )
        fake.fail_str_replace = True
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-19",
                "--item",
                "工作记录 / 知识管理::工作内容::新增记录。",
            ):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("unsupported block types: image", str(raised.exception))
        self.assertNotIn("overwrite", fake.commands())
        self.assertIn("保留原记录。", fake.markdown)

    def test_force_overwrite_allows_reviewed_unsupported_xml(self) -> None:
        fake = FakeLark(
            "# 05-19-2026\n\n- 工作记录 / 知识管理\n  - 工作内容\n    - 保留原记录。",
            xml='<title id="title-1">05-2026 工作记录</title><table id="table-1"/>',
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--force-overwrite",
                "--date",
                "2026-05-19",
                "--item",
                "工作记录 / 知识管理::工作内容::新增记录。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())

    def test_main_same_day_falls_back_to_overwrite_when_section_verification_fails(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
  - 验证与测试
    - 保留旧验证。

# 05-19-2026

- 实机 / 硬件部署
  - 工作内容
    - 保留相邻日期。
"""
        )
        fake.corrupt_str_replace = True
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::安装到全局 Codex skills。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("str_replace", fake.commands())
        self.assertIn("overwrite", fake.commands())
        self.assertTrue(fake.markdown.startswith("# 05-20-2026"))
        self.assertIn("创建 lark-worklog-archive Skill。", fake.markdown)
        self.assertIn("保留旧验证。", fake.markdown)
        self.assertIn("安装到全局 Codex skills。", fake.markdown)
        self.assertIn("# 05-19-2026", fake.markdown)
        self.assertIn("保留相邻日期。", fake.markdown)

    def test_archive_full_overwrite_verification_detects_lost_adjacent_date(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 工作记录 / 知识管理
  - 工作内容
    - 保留当天记录。

# 05-19-2026

- 实机 / 硬件部署
  - 工作内容
    - 必须保留的相邻日期记录。
"""
        )
        original_call = fake.__call__

        def lose_adjacent_date_after_overwrite(args: list[str], check: bool = True, **kwargs):
            proc = original_call(args, check, **kwargs)
            if args[:2] == ["docs", "+update"] and value_after(args, "--command") == "overwrite":
                fake.markdown = dict(self.mod.split_sections(fake.markdown))["05-20-2026"]
            return proc

        self.mod.run_lark = lose_adjacent_date_after_overwrite
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                r"工作记录 / 知识管理::结果::强制风险路径：验证 __pycache__ 和 skills\tests。",
            ):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()

        self.assertIn("full-document rewrite did not preserve all worklog sections", str(raised.exception))
        self.assertIn("强制风险路径", fake.markdown)
        self.assertNotIn("05-19-2026", fake.markdown)

    def test_main_same_day_long_section_skips_section_replace(self) -> None:
        old_item = "旧内容" + "x" * 6500
        fake = FakeLark(
            f"""# 05-20-2026

- 工作记录 / 知识管理
  - 工作内容
    - {old_item}
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::新增短内容。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertNotIn("str_replace", fake.commands())
        self.assertIn(old_item, fake.markdown)
        self.assertIn("新增短内容。", fake.markdown)

    def test_main_same_day_force_overwrite_skips_section_replace(self) -> None:
        fake = FakeLark(
            """# 05-19-2026

- 工作记录 / 知识管理
  - 工作内容
    - 创建 lark-worklog-archive Skill。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--force-overwrite",
                "--date",
                "2026-05-19",
                "--item",
                "工作记录 / 知识管理::工作内容::安装到全局 Codex skills。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertNotIn("str_replace", fake.commands())

    def test_main_new_day_uses_block_insert_after(self) -> None:
        fake = FakeLark("# 05-19-2026\n\n- 开发环境 / 系统配置\n  - 开发环境\n    - 配置代理。")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::继续完善归档 Skill。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("block_insert_after", fake.commands())
        self.assertTrue(fake.markdown.startswith("# 05-20-2026"))
        self.assertIn("继续完善归档 Skill。", fake.markdown)

    def test_main_new_day_force_overwrite_skips_block_insert(self) -> None:
        fake = FakeLark("# 05-19-2026\n\n- 开发环境 / 系统配置\n  - 开发环境\n    - 配置代理。")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--force-overwrite",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::继续完善归档 Skill。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertNotIn("block_insert_after", fake.commands())
        self.assertTrue(fake.markdown.startswith("# 05-20-2026"))

    def test_main_prefix_content_uses_overwrite_to_restore_date_heading(self) -> None:
        fake = FakeLark(
            """<title>05-2026 工作记录</title>

- 工作记录 / 知识管理
  - 工作内容
    - 修复旧内容。

# 05-19-2026

- 开发环境 / 系统配置
  - 开发环境
    - 配置代理。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "机器人 / 开发环境::工作内容::完成远程 Codex 开发环境准备。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertNotIn("block_insert_after", fake.commands())
        self.assertTrue(fake.markdown.startswith("# 05-20-2026"))
        self.assertIn("修复旧内容。", fake.markdown)
        self.assertIn("完成远程 Codex 开发环境准备。", fake.markdown)
        self.assertIn("# 05-19-2026", fake.markdown)

    def test_legacy_subcategory_prefixes_are_migrated_to_summary_sections(self) -> None:
        cases = {
            "代码与仓库": "结果",
            "验证与测试": "结果",
            "开发环境": "工作内容",
            "问题与风险": "问题与下一步",
        }
        for old, new in cases.items():
            with self.subTest(old=old):
                rendered = self.mod.merge_document("", "05-20-2026", [f"工作记录 / 知识管理::{old}::迁移旧分类。"])
                self.assertIn(f"  - {new}\n    - 迁移旧分类。", rendered)
                self.assertNotIn(f"  - {old}\n", rendered)

    def test_explicit_work_domain_is_preserved(self) -> None:
        markdown = """# 05-20-2026

- Custom Project
  - 工作内容
    - 完成 Unitree onboard computer 的远程 Codex 开发环境准备。
  - 结果
    - 已验证远端机器为 Ubuntu 20.04.5 LTS、aarch64、Tegra 环境。
"""
        normalized = self.mod.normalize_date_section("05-20-2026", markdown)
        self.assertIn("- Custom Project\n  - 工作内容", normalized)
        self.assertIn("完成 Unitree onboard computer 的远程 Codex 开发环境准备。", normalized)
        self.assertNotIn("- 仿真 / 训练", normalized)

    def test_helper_preserves_content_under_existing_domain(self) -> None:
        markdown = """# 05-25-2026

- 实机 / 硬件部署
  - 工作内容
    - 连续完成 Isaac 诊断和 PPO 训练排查，定位 lateral controller 的仿真接触问题。
  - 结果
    - 当前 checkpoint 仍需继续评估。
"""
        normalized = self.mod.normalize_date_section("05-25-2026", markdown)
        self.assertIn("- 实机 / 硬件部署\n  - 工作内容", normalized)
        self.assertIn("连续完成 Isaac 诊断和 PPO 训练排查", normalized)
        self.assertNotIn("- 仿真 / 训练", normalized)

    def test_unstructured_items_fall_back_without_keyword_inference(self) -> None:
        markdown = """# 05-25-2026

- 更新 taskwatch 单测和 check.py，修正全局 skill 一致性检查。
"""
        normalized = self.mod.normalize_date_section("05-25-2026", markdown)
        self.assertIn("- 其他\n  - 工作内容", normalized)
        self.assertIn("更新 taskwatch 单测和 check.py", normalized)

    def test_structure_only_prints_parsed_structure_without_calling_lark(self) -> None:
        def fail_lark(args, check=True):
            raise AssertionError(f"lark-cli should not be called: {args}")

        self.mod.run_lark = fail_lark
        with argv("--structure-only", "--item", "ROS / SLAM::结果::验证 Humble launch smoke。"):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(self.mod.main(), 0)
        self.assertIn("ROS / SLAM :: 结果 :: 验证 Humble launch smoke。", output.getvalue())

    def test_preview_does_not_call_lark_and_prints_short_grouping(self) -> None:
        def fail_lark(args, check=True):
            raise AssertionError(f"lark-cli should not be called: {args}")

        self.mod.run_lark = fail_lark
        with argv(
            "--preview",
            "--date",
            "2026-05-20",
            "--item",
            "工作记录 / 知识管理::代码与仓库::新增 doctor/init/preview 入口。",
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(self.mod.main(), 0)
        text = output.getvalue()
        self.assertIn("Preview: 05-2026 工作记录 / 05-20-2026", text)
        self.assertIn("- 工作记录 / 知识管理\n  - 结果\n    - 新增 doctor/init/preview 入口。", text)

    def test_lark_cli_command_prefers_environment_override(self) -> None:
        with mock.patch.dict(os.environ, {"LARK_CLI": "/custom/lark-cli"}, clear=False):
            self.assertEqual(self.mod.lark_cli_command(), "/custom/lark-cli")

    def test_lark_cli_command_prefers_windows_cmd_wrapper(self) -> None:
        def fake_which(name: str) -> str | None:
            return {"lark-cli.cmd": r"C:\Users\me\AppData\Roaming\npm\lark-cli.cmd"}.get(name)

        with mock.patch.object(self.mod.os, "name", "nt"), mock.patch.object(self.mod.shutil, "which", fake_which):
            self.assertEqual(self.mod.lark_cli_command(), r"C:\Users\me\AppData\Roaming\npm\lark-cli.cmd")

    def test_lark_cli_command_falls_back_to_windows_exe_wrapper(self) -> None:
        def fake_which(name: str) -> str | None:
            return {"lark-cli.exe": r"C:\Tools\lark-cli.exe"}.get(name)

        with mock.patch.object(self.mod.os, "name", "nt"), mock.patch.object(self.mod.shutil, "which", fake_which):
            self.assertEqual(self.mod.lark_cli_command(), r"C:\Tools\lark-cli.exe")

    def test_lark_cli_argv_bypasses_npm_cmd_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            npm_root = Path(root)
            command = npm_root / "lark-cli.cmd"
            run_js = npm_root / "node_modules" / "@larksuite" / "cli" / "scripts" / "run.js"
            node = npm_root / "node.exe"
            command.write_text("@echo off\n", encoding="utf-8")
            run_js.parent.mkdir(parents=True)
            run_js.write_text("// test entrypoint\n", encoding="utf-8")
            node.write_bytes(b"")
            with mock.patch.object(self.mod, "lark_cli_command", return_value=str(command)):
                self.assertEqual(self.mod.lark_cli_argv(), [str(node), str(run_js)])

    def test_lark_cli_env_uses_codex_managed_runtime_and_migrates_legacy_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            legacy_config = Path(home) / ".lark-cli"
            legacy_data = Path(home) / ".local" / "share" / "lark-cli"
            (legacy_config / "config.json").parent.mkdir(parents=True, exist_ok=True)
            (legacy_data / "master.key").parent.mkdir(parents=True, exist_ok=True)
            (legacy_config / "config.json").write_text('{"apps":[]}\n', encoding="utf-8")
            (legacy_data / "master.key").write_text("secret", encoding="utf-8")
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home, "CODEX_THREAD_ID": "thread-1"}, clear=True):
                env = self.mod.lark_cli_env()
            config_dir = Path(env["LARKSUITE_CLI_CONFIG_DIR"])
            data_dir = Path(env["LARKSUITE_CLI_DATA_DIR"])
            self.assertEqual(config_dir, Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "config")
            self.assertEqual(data_dir, Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "data")
            self.assertEqual((config_dir / "config.json").read_text(encoding="utf-8"), '{"apps":[]}\n')
            self.assertEqual((data_dir / "lark-cli" / "master.key").read_text(encoding="utf-8"), "secret")
            self.assertEqual(env["LARK_CLI_NO_PROXY"], "1")

    def test_lark_cli_env_uses_managed_runtime_outside_codex_too(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}, clear=True):
                env = self.mod.lark_cli_env()
            self.assertEqual(
                Path(env["LARKSUITE_CLI_CONFIG_DIR"]),
                Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "config",
            )
            self.assertEqual(
                Path(env["LARKSUITE_CLI_DATA_DIR"]),
                Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "data",
            )

    def test_config_divergence_reports_difference_without_login_advice(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            managed = Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "config"
            legacy = Path(home) / ".lark-cli"
            managed.mkdir(parents=True)
            legacy.mkdir(parents=True)
            (managed / "config.json").write_text("{}", encoding="utf-8")
            (legacy / "config.json").write_text('{"profile":"different"}', encoding="utf-8")
            old = 1_600_000_000
            os.utime(managed / "config.json", (old, old))
            os.utime(legacy / "config.json", (old + 100, old + 100))
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}, clear=True):
                warning = self.mod.legacy_store_divergence()
            self.assertIsNotNone(warning)
            self.assertIn("configs differ", warning)
            self.assertNotIn("auth login", warning)

    def test_config_divergence_ignores_timestamps_and_newer_logs(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            managed = Path(home) / ".codex" / "memories" / "runtime" / "lark-cli" / "config"
            legacy = Path(home) / ".lark-cli"
            managed.mkdir(parents=True)
            legacy.mkdir(parents=True)
            (managed / "config.json").write_text("{}", encoding="utf-8")
            (legacy / "config.json").write_text("{}", encoding="utf-8")
            old = 1_600_000_000
            os.utime(legacy / "config.json", (old, old))
            os.utime(managed / "config.json", (old + 100, old + 100))
            (legacy / "recent.log").write_text("new log, same config", encoding="utf-8")
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}, clear=True):
                self.assertIsNone(self.mod.legacy_store_divergence())

    def test_lark_cli_env_respects_explicit_runtime_overrides(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "CODEX_THREAD_ID": "thread-1",
                "LARKSUITE_CLI_CONFIG_DIR": "/tmp/custom-config",
                "LARKSUITE_CLI_DATA_DIR": "/tmp/custom-data",
            },
            clear=True,
        ):
            env = self.mod.lark_cli_env()
        self.assertEqual(env["LARKSUITE_CLI_CONFIG_DIR"], "/tmp/custom-config")
        self.assertEqual(env["LARKSUITE_CLI_DATA_DIR"], "/tmp/custom-data")

    def test_month_lock_enabled_uses_system_tempdir(self) -> None:
        key = "unit-test-lock"
        path = Path(tempfile.gettempdir()) / f"lark-worklog-archive-{key}.lock"
        with contextlib.suppress(FileNotFoundError):
            path.unlink()
        with self.mod.month_lock(key, enabled=True):
            self.assertTrue(path.exists())

    def test_run_lark_uses_utf8_decoding_and_resolved_command(self) -> None:
        captured: dict[str, object] = {}

        def fake_run(args, **kwargs):
            captured["args"] = args
            captured.update(kwargs)
            return subprocess.CompletedProcess(args, 0, '{"ok": true, "message": "授权成功"}', "")

        with mock.patch.object(self.mod, "lark_cli_command", return_value="lark-cli.cmd"), mock.patch.object(self.mod.subprocess, "run", fake_run):
            proc = self.mod.run_lark(["auth", "status"])
        self.assertEqual(captured["args"], ["lark-cli.cmd", "auth", "status"])
        self.assertEqual(captured["encoding"], "utf-8")
        self.assertEqual(captured["errors"], "replace")
        self.assertEqual(captured["env"]["LARK_CLI_NO_PROXY"], "1")
        self.assertIn("授权成功", proc.stdout)

    def test_run_lark_preserves_ampersand_argument_with_node_entrypoint(self) -> None:
        captured: dict[str, object] = {}
        url = "https://example.invalid/device?flow_id=test&user_code=ABCD"

        def fake_run(args, **kwargs):
            captured["args"] = args
            return subprocess.CompletedProcess(args, 0, '{"ok": true}', "")

        with mock.patch.object(
            self.mod, "lark_cli_argv", return_value=["node", "run.js"]
        ), mock.patch.object(self.mod.subprocess, "run", fake_run):
            self.mod.run_lark(["auth", "qrcode", url, "--output", "qr.png"])
        self.assertEqual(
            captured["args"],
            ["node", "run.js", "auth", "qrcode", url, "--output", "qr.png"],
        )

    def test_run_lark_suppresses_success_stderr_by_default(self) -> None:
        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, '{"ok": true}', "debug progress\n")

        with mock.patch.object(self.mod, "RUN_LARK_VERBOSE", False), mock.patch.object(
            self.mod, "lark_cli_command", return_value="lark-cli.cmd"
        ), mock.patch.object(
            self.mod.subprocess, "run", fake_run
        ), contextlib.redirect_stderr(
            io.StringIO()
        ) as stderr:
            proc = self.mod.run_lark(["auth", "status"])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_run_lark_prints_success_stderr_when_verbose(self) -> None:
        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, '{"ok": true}', "debug progress\n")

        with mock.patch.object(self.mod, "RUN_LARK_VERBOSE", True), mock.patch.object(
            self.mod, "lark_cli_command", return_value="lark-cli.cmd"
        ), mock.patch.object(
            self.mod.subprocess, "run", fake_run
        ), contextlib.redirect_stderr(
            io.StringIO()
        ) as stderr:
            proc = self.mod.run_lark(["auth", "status"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("debug progress", stderr.getvalue())

    def test_run_lark_writes_long_content_to_utf8_temp_file_and_cleans_up(self) -> None:
        captured: dict[str, object] = {}
        temp_path_holder: dict[str, str] = {}

        def fake_run(args, **kwargs):
            captured["args"] = args
            content_arg = args[args.index("--content") + 1]
            self.assertTrue(content_arg.startswith("@./.lark-worklog-archive-tmp/"))
            self.assertFalse(Path(content_arg[1:]).is_absolute())
            temp_path = str(Path(content_arg[1:]).resolve())
            temp_path_holder["path"] = temp_path
            self.assertEqual(Path(temp_path).parent.name, ".lark-worklog-archive-tmp")
            self.assertTrue(Path(temp_path).exists())
            self.assertEqual(Path(temp_path).read_text(encoding="utf-8"), "<p>一</p>\n<p>二</p>")
            return subprocess.CompletedProcess(args, 0, '{"ok": true}', "")

        with tempfile.TemporaryDirectory(prefix="space dir ") as tempdir:
            with self.chdir(tempdir):
                with mock.patch.object(
                    self.mod, "LARK_CONTENT_INLINE_LIMIT", 4
                ), mock.patch.object(
                    self.mod, "lark_cli_command", return_value="lark-cli.cmd"
                ), mock.patch.object(
                    self.mod.subprocess, "run", fake_run
                ):
                    self.mod.run_lark(["docs", "+update", "--content", "<p>一</p>\r\n<p>二</p>"])
        self.assertEqual(captured["args"][0], "lark-cli.cmd")
        self.assertFalse(Path(temp_path_holder["path"]).exists())

    def test_run_lark_does_not_fail_if_temp_cleanup_fails(self) -> None:
        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, '{"ok": true}', "")

        with tempfile.TemporaryDirectory() as tempdir:
            with self.chdir(tempdir):
                with mock.patch.object(
                    self.mod, "LARK_CONTENT_INLINE_LIMIT", 4
                ), mock.patch.object(
                    self.mod, "lark_cli_command", return_value="lark-cli.cmd"
                ), mock.patch.object(
                    self.mod.subprocess, "run", fake_run
                ), mock.patch.object(
                    self.mod.os, "unlink", side_effect=OSError("locked")
                ):
                    proc = self.mod.run_lark(["docs", "+update", "--content", "<p>long</p>"])
        self.assertEqual(proc.returncode, 0)

    def test_release_check_uses_current_python_interpreter(self) -> None:
        text = CHECK_PATH.read_text(encoding="utf-8")
        self.assertIn("python = sys.executable", text)
        self.assertIn('env.setdefault("PYTHONUTF8", "1")', text)
        self.assertIn("cache_dir_scan()", text)
        self.assertNotIn('["python3"', text)

    def test_agent_docs_include_windows_friendly_commands(self) -> None:
        setup = (SKILL_DIR / "references" / "setup.md").read_text(encoding="utf-8")
        skill = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        changelog = (SKILL_DIR / "references" / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn('lark-cli.cmd', setup)
        self.assertIn("Windows Terminal", setup)
        self.assertIn("--lark-cli auth login", setup)
        self.assertIn("--no-wait", setup)
        self.assertIn("--device-code", setup)
        self.assertIn("auth status --json --verify", setup)
        self.assertIn("lark-cli 1.0.87", setup)
        self.assertIn("current stable CLI", skill)
        self.assertIn("lark-cli 1.0.87 compatibility", changelog)
        self.assertNotIn("\nLARK_CLI_NO_PROXY=1 lark-cli auth login", setup)
        self.assertIn("release check commands", setup)
        self.assertIn("python3 skills/lark-worklog-archive/scripts/check.py", skill)
        self.assertIn("```powershell\npy -3.12 skills/lark-worklog-archive/scripts/archive_worklog.py --doctor", setup)
        self.assertLessEqual(len(skill.splitlines()), 100)
        self.assertLessEqual(len(skill.encode("utf-8")), 5000)
        self.assertIn("references/setup.md", skill)
        self.assertIn("references/worklog-writing-guide.md", skill)

    def test_install_node_version_parser_flags_old_node(self) -> None:
        install = load_install_module()
        self.assertEqual(install.node_version_tuple("v20.8.0"), (20, 8, 0))
        self.assertLess(install.node_version_tuple("v20.8.0"), (20, 12, 0))
        self.assertGreaterEqual(install.node_version_tuple("v20.12.0"), (20, 12, 0))

    def test_auth_status_accepts_lark_cli_1_0_87_verified_user_identity(self) -> None:
        payload = {
            "identity": "user",
            "verified": True,
            "identities": {"user": {"status": "ready", "available": True, "tokenStatus": "valid", "openId": "ou_test"}},
        }
        self.assertEqual(self.mod.authorized_user_open_id(payload), ("ou_test", None))

    def test_auth_status_rejects_lark_cli_missing_token(self) -> None:
        payload = {
            "identity": "none",
            "identities": {
                "user": {
                    "status": "missing",
                    "available": False,
                    "tokenStatus": "no_token",
                    "openId": "ou_test",
                    "message": "User identity: missing (no token in keychain)",
                }
            },
            "note": "No usable identity is available.",
        }
        self.assertEqual(self.mod.authorized_user_open_id(payload), (None, "User identity: missing (no token in keychain)"))

    def test_auth_status_rejects_ready_identity_without_token(self) -> None:
        payload = {
            "identity": "none",
            "identities": {
                "user": {
                    "status": "ready",
                    "available": False,
                    "tokenStatus": "no_token",
                    "openId": "ou_test",
                }
            },
        }
        open_id, detail = self.mod.authorized_user_open_id(payload)
        self.assertIsNone(open_id)
        self.assertIn("no_token", detail or "")

    def test_auth_fix_hint_mentions_windows_sandbox_for_keychain_miss(self) -> None:
        with mock.patch.object(self.mod.os, "name", "nt"):
            hint = self.mod.auth_fix_hint("User identity: missing (no token in keychain)")
        self.assertIn("Windows Codex sandbox", hint)
        self.assertIn("non-sandbox", hint)

    def test_auth_status_rejects_explicit_verification_failure(self) -> None:
        for user_verified, effective_verified in ((False, None), (None, False)):
            with self.subTest(user_verified=user_verified, effective_verified=effective_verified):
                payload = {
                    "identity": "user", "verified": effective_verified, "verifyError": "network timeout",
                    "identities": {"user": {"status": "ready", "available": True, "tokenStatus": "valid",
                                             "openId": "ou_test", "verified": user_verified, "message": "network timeout"}},
                }
                self.assertEqual(self.mod.authorized_user_open_id(payload), (None, "network timeout"))

    def test_auth_fix_hints_do_not_request_login_for_unproven_expiry(self) -> None:
        cases = [
            ("network timeout", {}, "network/proxy"),
            ("missing_scope", {}, "reported missing user scopes"),
            ("forbidden", {}, "target resource"),
            ("unexpected response", {}, "Cause not established"),
            ("missing", {"tokenStatus": "no_token"}, "same app/user/config"),
            ("needs refresh", {"tokenStatus": "needs_refresh"}, "attempt renewal"),
        ]
        for error, user, expected in cases:
            with self.subTest(error=error):
                hint = self.mod.auth_fix_hint(error, {"identities": {"user": user}})
                self.assertIn(expected, hint)
                self.assertNotIn("auth login", hint)

    def test_expired_or_revoked_refresh_hint_preserves_cli_configuration(self) -> None:
        cases = [
            ("expired", {"tokenStatus": "expired", "refreshExpiresAt": "2000-01-01T00:00:00Z"}, "2000-01-01"),
            ("invalid_grant: revoked", {"tokenStatus": "needs_refresh"}, "rejected or revoked"),
        ]
        for error, user, expected in cases:
            with self.subTest(error=error):
                hint = self.mod.auth_fix_hint(error, {"identities": {"user": user}})
                self.assertIn(expected, hint)
                self.assertIn('--lark-cli auth login', hint)
                self.assertIn('--no-wait --json', hint)
                self.assertNotIn('auth logout', hint)

    def test_doctor_checks_registry_without_printing_doc_locator(self) -> None:
        fake = FakeLark("# 05-20-2026\n\n- 工作记录 / 知识管理\n  - 工作内容\n    - existing")
        self.mod.run_lark = fake
        self.mod.shutil.which = lambda command: f"/usr/bin/{command}"
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(
                json.dumps({"schema_version": 1, "owner_open_id": "ou_test", "docs": {"2026-05": fake.doc}}),
                encoding="utf-8",
            )
            with argv("--doctor", "--registry", str(registry), "--date", "2026-05-20"):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
        text = output.getvalue()
        self.assertIn("[ok] current month: 05-2026 工作记录 readable; revision 1", text)
        self.assertNotIn(fake.doc, text)

    def test_init_creates_monthly_doc_and_schema_versioned_registry(self) -> None:
        fake = FakeLark("")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            with argv(
                "--init",
                "--registry",
                str(registry),
                "--no-lock",
                "--no-search-existing",
                "--date",
                "2026-05-20",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
            payload = json.loads(registry.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["docs"]["2026-05"], fake.doc)
        self.assertIn("Created worklog 05-2026 工作记录", output.getvalue())
        self.assertNotIn(fake.doc, output.getvalue())

    def test_team_init_requires_explicit_metadata_and_stores_allowed_user(self) -> None:
        fake = FakeLark("")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            with argv(
                "--init",
                "--team",
                "--team-id",
                "shared-dev",
                "--title-prefix",
                "Shared Dev",
                "--registry",
                str(registry),
                "--no-lock",
                "--no-search-existing",
                "--date",
                "2026-05-20",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
            payload = json.loads(registry.read_text(encoding="utf-8"))
        self.assertEqual(payload["mode"], "team")
        self.assertEqual(payload["team_id"], "shared-dev")
        self.assertEqual(payload["doc_title_prefix"], "Shared Dev")
        self.assertIn("ou_test", payload["allowed_user_open_ids"])
        self.assertIn("Shared Dev 05-2026 工作记录", output.getvalue())

    def test_team_registry_blocks_writes_without_explicit_team_flag(self) -> None:
        fake = FakeLark("# 05-20-2026\n\n- old")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "mode": "team",
                        "team_id": "shared-dev",
                        "allowed_user_open_ids": ["ou_test"],
                        "docs": {"2026-05": fake.doc},
                    }
                ),
                encoding="utf-8",
            )
            with argv("--registry", str(registry), "--no-lock", "--date", "2026-05-20", "--item", "测试。"):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("Team registry requires explicit --team", str(raised.exception))
        self.assertEqual(fake.commands(), [])

    def test_team_work_content_requires_author(self) -> None:
        fake = FakeLark("# 05-20-2026\n\n- old")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "mode": "team",
                        "team_id": "shared-dev",
                        "allowed_user_open_ids": ["ou_test"],
                        "docs": {"2026-05": fake.doc},
                    }
                ),
                encoding="utf-8",
            )
            with argv("--team", "--registry", str(registry), "--no-lock", "--date", "2026-05-20", "--item", "工作内容::完成飞书 CLI 归档。"):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("requires --author", str(raised.exception))

    def test_team_work_content_is_signed_by_author(self) -> None:
        fake = FakeLark("# 05-20-2026\n\n- 工作记录 / 知识管理\n  - 工作内容\n    - Alice：创建团队文档。")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "mode": "team",
                        "team_id": "shared-dev",
                        "allowed_user_open_ids": ["ou_test"],
                        "docs": {"2026-05": fake.doc},
                    }
                ),
                encoding="utf-8",
            )
            with argv(
                "--team",
                "--author",
                "Bob",
                "--registry",
                str(registry),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::完善团队署名。",
                "--item",
                "工作记录 / 知识管理::验证与测试::验证团队归档。",
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("Alice：创建团队文档。", fake.markdown)
        self.assertIn("Bob：完善团队署名。", fake.markdown)
        self.assertIn("验证团队归档。", fake.markdown)

    def test_normalize_only_specific_date_uses_full_rewrite(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 验证与测试
  - 清理旧迁移遗留的未知分类，确认跨对话并发保护内容归入飞书 CLI 分类。

# 05-19-2026

- 开发环境 / 系统配置
  - 开发环境
    - 配置代理。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--normalize-only",
                "--date",
                "2026-05-20",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertNotIn("str_replace", fake.commands())
        self.assertIn("moved top-level subcategory '验证与测试'", output.getvalue())
        self.assertIn("- 其他\n  - 结果", fake.markdown)
        self.assertIn("# 05-20-2026", fake.markdown)
        self.assertIn("# 05-19-2026", fake.markdown)

    def test_normalize_only_all_dates_uses_overwrite_and_report(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 验证与测试
  - 清理旧迁移遗留的未知分类，确认跨对话并发保护内容归入飞书 CLI 分类。

# 05-19-2026

- 开发环境
  - 整理命令输出配置。
"""
        )
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--normalize-only",
                "--all-dates",
                "--date",
                "2026-05-20",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
        self.assertIn("overwrite", fake.commands())
        self.assertIn("Repair report:", output.getvalue())
        self.assertIn("Repaired worklog 05-2026 工作记录 for all dates.", output.getvalue())
        self.assertIn("清理旧迁移遗留的未知分类", fake.markdown)
        self.assertIn("整理命令输出配置。", fake.markdown)

    def test_normalize_only_all_dates_verifies_after_overwrite(self) -> None:
        fake = FakeLark(
            """# 05-20-2026

- 验证与测试
  - 清理旧迁移遗留的未知分类。
"""
        )
        original_call = fake.__call__

        def corrupt_overwrite(args: list[str], check: bool = True):
            proc = original_call(args, check)
            if args[:2] == ["docs", "+update"] and value_after(args, "--command") == "overwrite":
                fake.markdown = "# 05-20-2026\n\n- 其他\n  - 工作内容\n    - 损坏。"
            return proc

        self.mod.run_lark = corrupt_overwrite
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--doc",
                fake.doc,
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--normalize-only",
                "--all-dates",
                "--date",
                "2026-05-20",
            ):
                with self.assertRaises(SystemExit) as raised:
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.mod.main()
        self.assertIn("Repair verification failed", str(raised.exception))

    def test_old_flat_registry_schema_still_loads(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(json.dumps({"2026-05": "doc-old", "title_template": "legacy"}), encoding="utf-8")
            docs, owner = self.mod.load_registry(str(registry))
        self.assertEqual(docs, {"2026-05": "doc-old"})
        self.assertIsNone(owner)

    def test_registry_accepts_utf8_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_bytes(b"\xef\xbb\xbf" + json.dumps({"docs": {"2026-05": "doc-old"}}).encode("utf-8"))
            docs, owner = self.mod.load_registry(str(registry))
        self.assertEqual(docs, {"2026-05": "doc-old"})
        self.assertIsNone(owner)

    def test_bare_registry_cache_and_failed_queue_paths_work(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            with self.chdir(tempdir):
                self.assertTrue(self.mod.save_registry("monthly-docs.json", {"2026-05": "doc-a"}, "ou_test"))
                docs, owner = self.mod.load_registry("monthly-docs.json")
                self.assertEqual(docs, {"2026-05": "doc-a"})
                self.assertEqual(owner, "ou_test")
                self.mod.remember_doc_cache("cache.json", "monthly-docs.json", "2026-05", "05-2026 工作记录", "doc-a", 3)
                self.assertEqual(self.mod.cached_doc("cache.json", "monthly-docs.json", "2026-05", "05-2026 工作记录"), "doc-a")
                self.mod.append_failed_queue("failed-queue.jsonl", "monthly-docs.json", "05-20-2026", "05-2026 工作记录", ["item"], "reason")
                self.assertEqual(self.mod.failed_queue_items("failed-queue.jsonl", "monthly-docs.json", "05-20-2026"), ["item"])
                self.assertTrue(self.mod.remove_failed_queue_date("failed-queue.jsonl", "monthly-docs.json", "05-20-2026"))

    def test_private_state_writes_are_atomic_and_permissioned(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            private_dir = Path(tempdir) / "lark-worklog-archive"
            private_dir.mkdir(mode=0o755)
            registry = private_dir / "registry.json"
            cache = private_dir / "cache.json"
            queue = private_dir / "failed.jsonl"
            for path in (registry, cache, queue):
                path.write_text("{}\n", encoding="utf-8")
                path.chmod(0o664)

            self.mod.save_registry(str(registry), {"2026-05": "doc-a"}, "ou_test")
            self.mod.save_json_file(str(cache), {"scope": {}})
            self.mod.write_failed_queue(str(queue), [{"date": "05-20-2026"}])

            if os.name != "nt":
                self.assertEqual(0o700, private_dir.stat().st_mode & 0o777)
                for path in (registry, cache, queue):
                    self.assertEqual(0o600, path.stat().st_mode & 0o777, path)
            self.assertEqual([], list(private_dir.glob(".*.json*.*")))

    def test_private_atomic_write_works_without_fchmod(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            target = Path(tempdir) / "lark-worklog-archive" / "registry.json"
            with mock.patch.object(self.mod.os, "fchmod", None, create=True):
                self.mod.atomic_write_private(str(target), "{}\n")
            self.assertEqual("{}\n", target.read_text(encoding="utf-8"))
            if os.name != "nt":
                self.assertEqual(0o600, target.stat().st_mode & 0o777)

    def test_doc_cache_is_scoped_by_registry_and_title(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            cache = str(Path(tempdir) / "cache.json")
            registry = str(Path(tempdir) / "registry.json")
            other_registry = str(Path(tempdir) / "other.json")
            self.mod.remember_doc_cache(cache, registry, "2026-05", "05-2026 工作记录", "doc-a", 7)
            self.assertEqual(self.mod.cached_doc(cache, registry, "2026-05", "05-2026 工作记录"), "doc-a")
            self.assertIsNone(self.mod.cached_doc(cache, registry, "2026-05", "06-2026 工作记录"))
            self.assertIsNone(self.mod.cached_doc(cache, other_registry, "2026-05", "05-2026 工作记录"))

    def test_doc_cache_write_failure_does_not_fail_archive_flow(self) -> None:
        with mock.patch.object(self.mod, "save_json_file", side_effect=OSError("read-only cache")):
            self.mod.remember_doc_cache("cache.json", "monthly-docs.json", "2026-05", "05-2026 工作记录", "doc-a", 7)

    def test_find_doc_by_title_uses_nested_search_result_url(self) -> None:
        fake = FakeLark("")
        fake.search_results = [
            {
                "title_highlighted": "<h>05-2026</h> <h>工作记录</h>",
                "result_meta": {"url": "https://example.com/docx/doc-test"},
            }
        ]
        self.mod.run_lark = fake
        self.assertEqual(self.mod.find_doc_by_title("05-2026 工作记录"), "https://example.com/docx/doc-test")
        self.assertEqual(fake.count_calls(["docs", "+search"]), 1)

    def test_init_existing_only_registers_found_doc_without_creating(self) -> None:
        fake = FakeLark("")
        existing_doc = "https://example.com/docx/doc-test"
        fake.search_results = [
            {
                "title_highlighted": "<h>05-2026</h> <h>工作记录</h>",
                "result_meta": {"url": existing_doc},
            }
        ]
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            with argv(
                "--init",
                "--existing-only",
                "--registry",
                str(registry),
                "--no-lock",
                "--date",
                "2026-05-20",
            ):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(self.mod.main(), 0)
            payload = json.loads(registry.read_text(encoding="utf-8"))
        self.assertEqual(payload["docs"]["2026-05"], existing_doc)
        self.assertEqual(fake.count_calls(["docs", "+create"]), 0)
        self.assertIn("Registered worklog 05-2026 工作记录", output.getvalue())

    def test_archive_resolves_registry_after_acquiring_month_lock(self) -> None:
        fake = FakeLark("# 05-20-2026\n\n- 工作记录 / 知识管理\n  - 工作内容\n    - 已有记录。")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"

            @contextlib.contextmanager
            def competing_first_writer(_key: str, enabled: bool = True):
                registry.write_text(json.dumps({"docs": {"2026-05": fake.doc}}), encoding="utf-8")
                yield

            with mock.patch.object(self.mod, "month_lock", competing_first_writer):
                with argv(
                    "--registry",
                    str(registry),
                    "--date",
                    "2026-05-20",
                    "--item",
                    "工作记录 / 知识管理::工作内容::并发后的新增记录。",
                ):
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(self.mod.main(), 0)

        self.assertEqual(0, fake.count_calls(["docs", "+search"]))
        self.assertEqual(0, fake.count_calls(["docs", "+create"]))
        self.assertIn("并发后的新增记录。", fake.markdown)

    def test_init_existing_only_fails_without_creating_when_not_found(self) -> None:
        fake = FakeLark("")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            with argv(
                "--init",
                "--existing-only",
                "--registry",
                str(registry),
                "--no-lock",
                "--date",
                "2026-05-20",
            ):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("No existing monthly worklog found", str(raised.exception))
        self.assertEqual(fake.count_calls(["docs", "+create"]), 0)
        self.assertFalse(registry.exists())

    def test_archive_existing_only_fails_without_creating_when_not_found(self) -> None:
        fake = FakeLark("")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            with argv(
                "--existing-only",
                "--registry",
                str(Path(tempdir) / "registry.json"),
                "--no-lock",
                "--date",
                "2026-05-20",
                "--item",
                "工作记录 / 知识管理::工作内容::验证已有文档保护。",
            ):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("No existing monthly worklog found", str(raised.exception))
        self.assertEqual(fake.count_calls(["docs", "+create"]), 0)

    def test_failed_queue_round_trip_and_remove_by_date(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            queue = str(Path(tempdir) / "failed.jsonl")
            registry = str(Path(tempdir) / "registry.json")
            self.mod.append_failed_queue(queue, registry, "05-20-2026", "05-2026 工作记录", ["- A", "- A", "- B"], "failed")
            self.mod.append_failed_queue(queue, registry, "05-19-2026", "05-2026 工作记录", ["- old"], "failed")
            self.assertEqual(self.mod.failed_queue_items(queue, registry, "05-20-2026"), ["- A", "- B"])
            self.assertTrue(self.mod.remove_failed_queue_date(queue, registry, "05-20-2026"))
            self.assertEqual(self.mod.failed_queue_items(queue, registry, "05-20-2026"), [])
            self.assertEqual(self.mod.failed_queue_items(queue, registry, "05-19-2026"), ["- old"])

    def test_registry_owner_guard_blocks_foreign_registry(self) -> None:
        fake = FakeLark("# 05-19-2026\n\n- old")
        self.mod.run_lark = fake
        with tempfile.TemporaryDirectory() as tempdir:
            registry = Path(tempdir) / "registry.json"
            registry.write_text(
                json.dumps({"owner_open_id": "ou_other", "docs": {"2026-05": fake.doc}}),
                encoding="utf-8",
            )
            with argv("--registry", str(registry), "--no-lock", "--item", "测试。"):
                with self.assertRaises(SystemExit) as raised:
                    self.mod.main()
        self.assertIn("Registry owner does not match", str(raised.exception))
        self.assertEqual(fake.commands(), [])

    def test_private_url_scan_checks_host_not_public_source_path(self) -> None:
        spec = importlib.util.spec_from_file_location("check_under_test", CHECK_PATH)
        checker = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(checker)
        pattern = checker.FORBIDDEN_PATTERNS[0]
        for host in ("example.feishu.cn", "example.larksuite.com", "EXAMPLE.FEISHU.CN:443"):
            with self.subTest(host=host):
                self.assertIsNotNone(pattern.search("https://" + host + "/docx/synthetic"))
        self.assertIsNone(pattern.search("https://github.com/larksuite/cli/blob/v1.0.87/internal/auth/token_store.go"))

    def test_public_files_do_not_contain_private_lark_values(self) -> None:
        forbidden = [
            re.compile(r"https?://(?:[a-z0-9-]+\.)*(?:feishu\.cn|larksuite\.com)(?=[:/]|$)\S*", re.IGNORECASE),
            re.compile(r"\bou_[0-9a-f]{16,}\b"),
            re.compile(r"\bcli_[a-f0-9]{12,}\b"),
        ]
        paths = sorted(REPO_ROOT.glob("README*.md"))
        if (REPO_ROOT / ".gitignore").exists():
            paths.append(REPO_ROOT / ".gitignore")
        paths.extend(path for path in SKILL_DIR.rglob("*") if path.is_file())
        violations: list[str] = []
        for path in paths:
            relative = path.relative_to(REPO_ROOT)
            if "__pycache__" in relative.parts or relative.name.endswith(".pyc"):
                continue
            if relative.as_posix().endswith("monthly-docs.local.json"):
                continue
            text = path.read_text(encoding="utf-8")
            for pattern in forbidden:
                if pattern.search(text):
                    violations.append(str(relative))
        self.assertEqual(violations, [])

    @staticmethod
    def flatten(items: list[str]) -> list[str]:
        return [item[2:].strip() if item.startswith("- ") else item.strip() for item in items]


if __name__ == "__main__":
    unittest.main()

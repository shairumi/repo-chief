from __future__ import annotations

import shutil
import unittest
import uuid
from pathlib import Path

from scripts import RepoConfig
from scripts.apply_fixes import apply_safe_fixes
from scripts.generate_docs import build_env_example_content, discover_env_var_names, generate_env_example


def _temp_repo() -> Path:
    root = Path(__file__).resolve().parents[1] / ".tmp-tests"
    root.mkdir(exist_ok=True)
    target = root / f"generate-docs-{uuid.uuid4().hex}"
    target.mkdir()
    return target


class GenerateDocsTests(unittest.TestCase):
    def test_discover_env_var_names_finds_explicit_python_and_node_references(self) -> None:
        repo_path = _temp_repo()
        try:
            (repo_path / "requirements.txt").write_text("flask\n", encoding="utf-8")
            (repo_path / "app.py").write_text(
                "import os\n"
                "token = os.getenv('API_TOKEN')\n"
                "mode = os.environ['APP_MODE']\n",
                encoding="utf-8",
            )
            (repo_path / "client.js").write_text(
                "const baseUrl = process.env.API_BASE_URL;\n"
                "const port = process.env['PORT'];\n",
                encoding="utf-8",
            )
            config = RepoConfig(name="Demo", path=str(repo_path), ecosystem="auto")
            discovered = discover_env_var_names(config, repo_path)
        finally:
            shutil.rmtree(repo_path, ignore_errors=True)
        self.assertEqual(discovered, ["API_TOKEN", "APP_MODE", "API_BASE_URL", "PORT"])

    def test_generate_env_example_creates_placeholder_only_file_in_live_mode(self) -> None:
        repo_path = _temp_repo()
        try:
            (repo_path / "package.json").write_text('{"name":"demo"}\n', encoding="utf-8")
            (repo_path / "README.md").write_text("API_KEY=sk-live-123\nNEXT_PUBLIC_API_URL=https://example.test\n", encoding="utf-8")
            config = RepoConfig(name="Demo", path=str(repo_path), ecosystem="auto")
            changed = generate_env_example(config, repo_path, live_mode=True)
            content = (repo_path / ".env.example").read_text(encoding="utf-8")
        finally:
            shutil.rmtree(repo_path, ignore_errors=True)
        self.assertEqual(changed, [".env.example"])
        self.assertIn("API_KEY=replace_me", content)
        self.assertIn("NEXT_PUBLIC_API_URL=replace_me", content)
        self.assertNotIn("sk-live-123", content)
        self.assertNotIn("https://example.test", content)

    def test_build_env_example_content_uses_generic_placeholders(self) -> None:
        content = build_env_example_content(["API_KEY", "PORT"])
        self.assertIn("API_KEY=replace_me", content)
        self.assertIn("PORT=replace_me", content)

    def test_apply_safe_fixes_reports_env_example_as_dry_run_docs_config_update(self) -> None:
        repo_path = _temp_repo()
        try:
            (repo_path / "requirements.txt").write_text("flask\n", encoding="utf-8")
            (repo_path / "settings.py").write_text("import os\nDB_URL = os.getenv('DATABASE_URL')\n", encoding="utf-8")
            config = RepoConfig(name="Demo", path=str(repo_path), ecosystem="auto", allow_auto_fix=True)
            actions = apply_safe_fixes(config, findings=[], repo_path=repo_path, live_mode=False)
        finally:
            shutil.rmtree(repo_path, ignore_errors=True)
        docs_actions = [action for action in actions if action.category == "docs"]
        self.assertEqual(len(docs_actions), 1)
        self.assertEqual(docs_actions[0].description, "Proposed documentation/config improvements")
        self.assertIn(str(repo_path / ".env.example"), docs_actions[0].files_changed)
        self.assertFalse(docs_actions[0].applied)


if __name__ == "__main__":
    unittest.main()

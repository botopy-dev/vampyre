"""Regression + new-feature tests for the sandboxed PC workspace tools.

Run with: .venv\\Scripts\\python.exe -m pytest tests -v
"""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("GARLIC_WORKSPACE", str(tmp_path))
    import workspace_tools
    importlib.reload(workspace_tools)
    return workspace_tools


def test_within_rejects_escape(workspace):
    with pytest.raises(ValueError):
        workspace.within("../outside.txt")


def test_write_then_read_round_trip(workspace):
    workspace.write_file("notes/todo.txt", "buy milk")
    result = workspace.read_file("notes/todo.txt")
    assert result["content"] == "buy milk"


def test_list_files_reports_missing_folder_with_hint(workspace):
    workspace.write_file("real/file.txt", "x")
    with pytest.raises(ValueError, match="does not exist"):
        workspace.list_files("real/typo")


def test_run_command_echo(workspace):
    result = workspace.run_command("Write-Output hello")
    assert result["exit_code"] == 0
    assert "hello" in result["output"]


def test_search_files_finds_match_with_line_number(workspace):
    workspace.write_file("src/main.py", "def alpha():\n    pass\n\ndef beta():\n    return alpha()\n")
    result = workspace.search_files("beta")
    assert result["matches"]
    match = result["matches"][0]
    assert match["path"] == "src/main.py"
    assert match["line"] == 4
    assert "beta" in match["text"]


def test_search_files_is_case_insensitive(workspace):
    workspace.write_file("README.md", "This Project Does Things\n")
    result = workspace.search_files("project does")
    assert any("README.md" == m["path"] for m in result["matches"])


def test_search_files_rejects_short_query(workspace):
    with pytest.raises(ValueError):
        workspace.search_files("a")


def test_search_files_scopes_to_subfolder(workspace):
    workspace.write_file("a/needle.txt", "needle here")
    workspace.write_file("b/needle.txt", "needle here too")
    result = workspace.search_files("needle", path="a")
    assert {m["path"] for m in result["matches"]} == {"a/needle.txt"}


def test_search_files_skips_binary_looking_files(workspace):
    path = workspace.within("blob.bin")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"needle\x00\x01\x02binary")
    result = workspace.search_files("needle")
    assert result["matches"] == []


def test_search_files_caps_result_count(workspace):
    for i in range(250):
        workspace.write_file(f"many/file{i}.txt", "needle\n")
    result = workspace.search_files("needle", path="many")
    assert len(result["matches"]) <= 200
    assert result["truncated"] is True


def test_detect_test_runner_finds_npm_test_script(workspace):
    workspace.write_file("package.json", '{"scripts": {"test": "jest"}}')
    result = workspace.detect_test_runner()
    assert result["command"] == "npm test"


def test_detect_test_runner_ignores_package_json_without_test_script(workspace):
    workspace.write_file("package.json", '{"scripts": {"build": "webpack"}}')
    with pytest.raises(ValueError):
        workspace.detect_test_runner()


def test_detect_test_runner_finds_dotnet_project(workspace):
    workspace.write_file("App.csproj", "<Project></Project>")
    result = workspace.detect_test_runner()
    assert result["command"] == "dotnet test"


def test_detect_test_runner_finds_pytest_via_pyproject(workspace):
    workspace.write_file("pyproject.toml", "[tool.pytest.ini_options]\n")
    result = workspace.detect_test_runner()
    assert "pytest" in result["command"]


def test_detect_test_runner_finds_pytest_via_tests_folder(workspace):
    workspace.write_file("tests/test_x.py", "def test_ok(): assert True\n")
    result = workspace.detect_test_runner()
    assert "pytest" in result["command"]


def test_detect_test_runner_raises_when_nothing_recognized(workspace):
    workspace.write_file("README.md", "just docs")
    with pytest.raises(ValueError, match="No recognized test runner"):
        workspace.detect_test_runner()


def test_detect_test_runner_scopes_to_subfolder(workspace):
    workspace.write_file("backend/pyproject.toml", "[tool.pytest.ini_options]\n")
    with pytest.raises(ValueError):
        workspace.detect_test_runner()
    result = workspace.detect_test_runner("backend")
    assert "pytest" in result["command"]


def test_edit_file_replaces_unique_match(workspace):
    workspace.write_file("code.py", "def alpha():\n    return 1\n")
    result = workspace.edit_file("code.py", "return 1", "return 2")
    assert result["path"] == "code.py"
    assert workspace.read_file("code.py")["content"] == "def alpha():\n    return 2\n"


def test_edit_file_errors_when_old_text_missing(workspace):
    workspace.write_file("code.py", "def alpha():\n    return 1\n")
    with pytest.raises(ValueError, match="not found"):
        workspace.edit_file("code.py", "return 999", "return 2")


def test_edit_file_errors_when_old_text_ambiguous(workspace):
    workspace.write_file("code.py", "x = 1\nx = 1\n")
    with pytest.raises(ValueError, match="matches 2 places"):
        workspace.edit_file("code.py", "x = 1", "x = 2")


def test_edit_file_errors_on_missing_file(workspace):
    with pytest.raises(ValueError, match="does not exist"):
        workspace.edit_file("missing.py", "a", "b")


def test_write_file_stashes_backup_then_revert_restores_it(workspace):
    workspace.write_file("notes.txt", "version one")
    workspace.write_file("notes.txt", "version two")
    assert workspace.read_file("notes.txt")["content"] == "version two"
    workspace.revert_file("notes.txt")
    assert workspace.read_file("notes.txt")["content"] == "version one"


def test_edit_file_also_stashes_backup(workspace):
    workspace.write_file("notes.txt", "original")
    workspace.edit_file("notes.txt", "original", "edited")
    workspace.revert_file("notes.txt")
    assert workspace.read_file("notes.txt")["content"] == "original"


def test_revert_file_errors_when_no_backup_exists(workspace):
    workspace.write_file("fresh.txt", "only version")
    with pytest.raises(ValueError, match="No backup"):
        workspace.revert_file("fresh.txt")


def test_backup_dir_hidden_from_list_files_and_search_files(workspace):
    workspace.write_file("notes.txt", "version one")
    workspace.write_file("notes.txt", "version two")
    listing = workspace.list_files("")
    assert all(e["name"] != ".vampyre-backups" for e in listing["entries"])
    result = workspace.search_files("version one")
    assert result["matches"] == []


def test_read_file_without_pagination_is_unchanged(workspace):
    workspace.write_file("a.txt", "line1\nline2\nline3\n")
    assert workspace.read_file("a.txt") == {"path": "a.txt", "content": "line1\nline2\nline3\n"}


def test_read_file_paginates_by_line(workspace):
    workspace.write_file("a.txt", "line1\nline2\nline3\nline4\n")
    result = workspace.read_file("a.txt", offset=2, limit=2)
    assert result["content"] == "line2\nline3"
    assert result["next_offset"] == 4


def test_read_file_pagination_reports_no_next_offset_at_end(workspace):
    workspace.write_file("a.txt", "line1\nline2\n")
    result = workspace.read_file("a.txt", offset=1, limit=100)
    assert result["next_offset"] is None


def test_find_files_matches_glob_pattern(workspace):
    workspace.write_file("src/a.py", "x")
    workspace.write_file("src/nested/b.py", "x")
    workspace.write_file("src/readme.md", "x")
    result = workspace.find_files("**/*.py")
    paths = {m["path"] for m in result["matches"]}
    assert paths == {"src/a.py", "src/nested/b.py"}


def test_find_files_excludes_backup_dir(workspace):
    workspace.write_file("a.py", "1")
    workspace.write_file("a.py", "2")
    result = workspace.find_files("**/*.py")
    assert all(".vampyre-backups" not in m["path"] for m in result["matches"])

"""Reviewed desktop workspace operations for vampyre's PC bridge."""
import json
import os
import subprocess
import queue
import threading
import time
import shutil
from pathlib import Path

BACKUP_DIR_NAME = ".vampyre-backups"

ROOT = Path(os.environ.get("GARLIC_WORKSPACE", r"E:\CODE\vampyre")).resolve()
try:
    ROOT.mkdir(parents=True, exist_ok=True)
except PermissionError:
    # This hosted session can only write beneath its workspace; a normal local
    # launch will still use the requested E:\CODE\vampyre folder.
    ROOT = (Path(__file__).resolve().parent.parent / "vampyre").resolve()
    ROOT.mkdir(parents=True, exist_ok=True)


def within(relative):
    if not isinstance(relative, str) or "\x00" in relative or len(relative) > 500:
        raise ValueError("Invalid workspace path")
    path = Path(relative.replace("/", "\\"))
    if ".." in path.parts or (path.drive and not path.is_absolute()):
        raise ValueError("Use a path inside the vampyre workspace")
    target = (path if path.is_absolute() else ROOT / path).resolve()
    if not target.is_relative_to(ROOT):
        raise ValueError(f"Path leaves the vampyre workspace: {ROOT}")
    return target


def list_files(relative=""):
    folder = within(relative)
    normalized = folder.relative_to(ROOT).as_posix()
    if normalized == ".":
        normalized = ""
    if not folder.exists():
        parent = folder.parent
        while parent != ROOT and not parent.exists():
            parent = parent.parent
        available = [p.name + ("/" if p.is_dir() else "") for p in parent.iterdir() if not p.is_symlink()][:40] if parent.is_dir() else []
        raise ValueError(f"Folder does not exist: {normalized or relative!r}. Existing parent: {parent.relative_to(ROOT).as_posix()}; entries: {available}")
    if not folder.is_dir():
        raise ValueError("Not a directory")
    entries = []
    for child in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:300]:
        if child.is_symlink() or child.name == BACKUP_DIR_NAME:
            continue
        entries.append({"name": child.name, "type": "directory" if child.is_dir() else "file",
                        "size": child.stat().st_size if child.is_file() else 0})
    return {"root": str(ROOT), "path": normalized, "entries": entries}


def _backup_path(path):
    return ROOT / BACKUP_DIR_NAME / path.relative_to(ROOT)


def _stash_backup(path):
    """Keep the single most recent prior version of a file before it is overwritten."""
    if not path.is_file():
        return
    backup = _backup_path(path)
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, backup)


def revert_file(relative):
    """Restore the most recently stashed backup of a file, if one exists."""
    path = within(relative)
    backup = _backup_path(path)
    if not backup.is_file():
        raise ValueError(f"No backup is available for {relative}. Backups are only kept for the "
                          "single most recent write_file/edit_file overwrite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(backup, path)
    return {"ok": True, "path": str(path), "bytes": path.stat().st_size}


def desktop_tools():
    """Read-only inventory of command-line build tools installed on this PC."""
    found = {name: shutil.which(name) for name in
             ("dotnet", "msbuild", "devenv", "python", "py", "node", "npm", "git", "code", "cmake")}
    vswhere = Path(r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe")
    if vswhere.is_file():
        found["vswhere"] = str(vswhere)
        try:
            result = subprocess.run([str(vswhere), "-latest", "-products", "*", "-property", "installationPath"],
                                    capture_output=True, text=True, timeout=5,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            install = result.stdout.strip()
            if install:
                found["visual_studio"] = install
                for name, relative in (("devenv", r"Common7\IDE\devenv.exe"),
                                       ("msbuild", r"MSBuild\Current\Bin\MSBuild.exe")):
                    candidate = Path(install) / relative
                    if candidate.is_file():
                        found[name] = str(candidate)
        except (OSError, subprocess.TimeoutExpired):
            pass
    editors = Path(r"C:\Program Files\Unity\Hub\Editor")
    if editors.is_dir():
        found["unity_editors"] = [str(p / "Editor" / "Unity.exe") for p in editors.iterdir()
                                  if (p / "Editor" / "Unity.exe").is_file()][:12]
    found["ghidra_headless"] = shutil.which("analyzeHeadless") or shutil.which("analyzeHeadless.bat")
    if not found["ghidra_headless"]:
        for root in (Path(r"C:\Program Files\Ghidra"), Path(r"C:\Ghidra"), Path(r"E:\CODE\Ghidra")):
            if not root.is_dir():
                continue
            for folder in [root, *list(root.iterdir())[:20]]:
                path = folder / "support" / "analyzeHeadless.bat"
                if path.is_file():
                    found["ghidra_headless"] = str(path)
                    break
            if found["ghidra_headless"]:
                break
    return {"workspace": str(ROOT), "tools": {name: path for name, path in found.items() if path}}


def search_files(query, path=""):
    """Case-insensitive substring search over text files under the workspace."""
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 200:
        raise ValueError("Enter a search term of 2 to 200 characters")
    needle = query.strip().lower()
    folder = within(path)
    if not folder.is_dir():
        raise ValueError("Not a directory")
    matches = []
    scanned = 0
    truncated = False
    for file_path in sorted(folder.rglob("*")):
        if not file_path.is_file() or file_path.is_symlink() or BACKUP_DIR_NAME in file_path.relative_to(ROOT).parts:
            continue
        scanned += 1
        if scanned > 5000:
            truncated = True
            break
        try:
            if file_path.stat().st_size > 2_000_000:
                continue
            text = file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if "\x00" in text:
            continue
        relative_path = file_path.relative_to(ROOT).as_posix()
        for line_number, line in enumerate(text.splitlines(), start=1):
            if needle in line.lower():
                matches.append({"path": relative_path, "line": line_number, "text": line.strip()[:300]})
                if len(matches) >= 200:
                    truncated = True
                    break
        if truncated:
            break
    return {"query": query, "matches": matches, "truncated": truncated}


def detect_test_runner(relative=""):
    """Identify the right test command for a project folder; never runs anything."""
    folder = within(relative)
    if not folder.is_dir():
        raise ValueError("Not a directory")
    package_json = folder / "package.json"
    if package_json.is_file():
        try:
            scripts = json.loads(package_json.read_text(encoding="utf-8")).get("scripts", {})
        except (ValueError, OSError):
            scripts = {}
        if isinstance(scripts, dict) and "test" in scripts:
            return {"command": "npm test", "description": "npm test (package.json scripts.test)"}
    if any(folder.glob("*.sln")) or any(folder.glob("*.csproj")):
        return {"command": "dotnet test", "description": "dotnet test (.sln/.csproj found)"}
    if ((folder / "pytest.ini").is_file() or (folder / "conftest.py").is_file()
            or (folder / "pyproject.toml").is_file() or (folder / "tests").is_dir()):
        return {"command": "python -m pytest -q", "description": "pytest (pytest.ini/conftest.py/pyproject.toml/tests found)"}
    raise ValueError("No recognized test runner found in this folder (checked package.json "
                      "scripts.test, *.sln/*.csproj, pytest.ini/conftest.py/pyproject.toml/tests/). "
                      "Use run_command with the project's own test command instead.")


def read_file(relative, offset=1, limit=None):
    path = within(relative)
    if not path.exists():
        raise ValueError(f"File does not exist: {relative}. List its parent folder to see exact names.")
    if not path.is_file():
        raise ValueError(f"This is a directory, not a file: {relative}. Use list_files.")
    if path.stat().st_size > 2_000_000:
        raise ValueError(f"File is {path.stat().st_size:,} bytes; read_file supports text under 2 MB. Use an approved terminal command for selected lines or binary metadata.")
    content = path.read_text(encoding="utf-8")
    if offset in (1, "1", None) and limit in (None, ""):
        return {"path": relative, "content": content}
    try:
        offset = int(offset) if offset not in (None, "") else 1
        if offset < 1:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("offset must be a positive integer (1-based line number)")
    lines = content.split("\n")
    start = offset - 1
    if limit in (None, ""):
        end = len(lines)
    else:
        try:
            limit = int(limit)
            if limit < 1:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("limit must be a positive integer")
        end = start + limit
    next_offset = end + 1 if end < len(lines) else None
    return {"path": relative, "content": "\n".join(lines[start:end]), "next_offset": next_offset, "total_lines": len(lines)}


def write_file(relative, content):
    if not isinstance(content, str) or len(content.encode("utf-8")) > 2_000_000:
        raise ValueError("File must be UTF-8 text smaller than 2 MB")
    path = within(relative)
    if path == ROOT:
        raise ValueError("Enter a filename")
    _stash_backup(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path), "bytes": path.stat().st_size}


def edit_file(relative, old_text, new_text):
    """Replace one exact, unique occurrence of old_text with new_text in an existing file."""
    if not isinstance(old_text, str) or not old_text:
        raise ValueError("old_text must be a non-empty string")
    if not isinstance(new_text, str):
        raise ValueError("new_text must be a string")
    path = within(relative)
    if not path.exists():
        raise ValueError(f"File does not exist: {relative}. Use list_files or search_files first.")
    if not path.is_file():
        raise ValueError(f"{relative} is a directory, not a file.")
    if path.stat().st_size > 2_000_000:
        raise ValueError(f"File is too large for edit_file (over 2 MB): {relative}.")
    content = path.read_text(encoding="utf-8")
    count = content.count(old_text)
    if count == 0:
        raise ValueError(f"old_text was not found in {relative}. Read the file again and copy the "
                          "exact text, including whitespace and indentation.")
    if count > 1:
        raise ValueError(f"old_text matches {count} places in {relative}. Include more surrounding "
                          "context so it matches exactly once.")
    _stash_backup(path)
    path.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
    return {"path": relative, "bytes": path.stat().st_size}


def find_files(pattern, relative=""):
    """Glob-match file and folder names under the workspace (filename search, not content)."""
    if not isinstance(pattern, str) or not 1 <= len(pattern.strip()) <= 200:
        raise ValueError("Enter a glob pattern of 1 to 200 characters")
    folder = within(relative)
    if not folder.is_dir():
        raise ValueError("Not a directory")
    try:
        found = sorted(folder.glob(pattern))
    except ValueError as exc:
        raise ValueError(f"Invalid glob pattern: {exc}") from exc
    results = []
    for item in found:
        if item.is_symlink() or BACKUP_DIR_NAME in item.relative_to(ROOT).parts:
            continue
        results.append({"path": item.relative_to(ROOT).as_posix(), "type": "directory" if item.is_dir() else "file"})
        if len(results) >= 200:
            break
    return {"pattern": pattern, "matches": results, "truncated": len(found) > len(results)}


def run_command(command):
    if not isinstance(command, str) or not command.strip() or len(command) > 4000:
        raise ValueError("Enter a command shorter than 4,000 characters")
    ROOT.mkdir(parents=True, exist_ok=True)
    try:
        done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                              cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"exit_code": done.returncode, "output": (done.stdout + done.stderr)[-100000:]}
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "output": "Command exceeded the 60-second limit."}


def stream_command(command):
    """Yield PowerShell output as it arrives; cap runtime and returned transcript."""
    if not isinstance(command, str) or not command.strip() or len(command) > 4000:
        raise ValueError("Enter a command shorter than 4,000 characters")
    ROOT.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                               cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, errors="replace", bufsize=1,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    chunks = queue.Queue()
    def collect():
        try:
            for line in process.stdout:
                chunks.put(line)
        finally:
            chunks.put(None)
    threading.Thread(target=collect, daemon=True).start()
    transcript = ""
    deadline = time.monotonic() + 900
    try:
        while True:
            if time.monotonic() > deadline:
                process.kill()
                yield {"type": "output", "text": "\nCommand exceeded the 15-minute limit.\n"}
                yield {"type": "done", "exit_code": 124, "output": transcript[-16000:]}
                return
            try:
                chunk = chunks.get(timeout=1)
            except queue.Empty:
                continue
            if chunk is None:
                break
            transcript = (transcript + chunk)[-100000:]
            yield {"type": "output", "text": chunk}
        yield {"type": "done", "exit_code": process.wait(timeout=5), "output": transcript[-16000:]}
    finally:
        if process.poll() is None:
            process.kill()

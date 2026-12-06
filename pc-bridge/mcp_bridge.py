"""Small MCP stdio client for explicitly configured desktop tool servers."""
import json
import os
import queue
import subprocess
import threading
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "mcp-servers.json"


def servers():
    if not CONFIG.exists():
        return []
    return json.loads(CONFIG.read_text(encoding="utf-8")).get("servers", [])


def register(name, command, args):
    if not isinstance(name, str) or not 1 <= len(name) <= 40 or not all(c.isalnum() or c in "-_" for c in name):
        raise ValueError("Server name must use letters, numbers, - or _")
    if not isinstance(command, str) or not command.strip() or len(command) > 300:
        raise ValueError("Enter the server executable")
    if not isinstance(args, list) or len(args) > 30 or any(not isinstance(a, str) or len(a) > 1000 for a in args):
        raise ValueError("Arguments must be a JSON array of strings")
    entries = [s for s in servers() if s["name"] != name]
    entries.append({"name": name, "command": command, "args": args})
    CONFIG.write_text(json.dumps({"servers": entries}, indent=2), encoding="utf-8")
    return {"name": name}


def remove(name):
    entries = [s for s in servers() if s["name"] != name]
    if len(entries) == len(servers()):
        raise LookupError("MCP server not found")
    CONFIG.write_text(json.dumps({"servers": entries}, indent=2), encoding="utf-8")


def exchange(name, tool=None, arguments=None):
    server = next((item for item in servers() if item["name"] == name), None)
    if server is None:
        raise LookupError("MCP server not found")
    try:
        process = subprocess.Popen([server["command"], *server["args"]], cwd=CONFIG.parent,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                   bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        raise ValueError(f"Could not start MCP server: {exc}") from exc
    messages = queue.Queue()
    def reader():
        try:
            for line in process.stdout:
                try: messages.put(json.loads(line))
                except json.JSONDecodeError: pass
        finally:
            messages.put(None)
    threading.Thread(target=reader, daemon=True).start()
    def send(message):
        process.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        process.stdin.flush()
    def call(number, method, params):
        send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        while True:
            try: response = messages.get(timeout=25)
            except queue.Empty: raise ValueError("MCP server did not respond in 25 seconds")
            if response is None: raise ValueError("MCP server closed its connection")
            if response.get("id") == number:
                if "error" in response: raise ValueError(str(response["error"]))
                return response.get("result", {})
    try:
        call(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "Vampyre Console", "version": "1.0"}})
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listing = call(2, "tools/list", {})
        if tool is None:
            return listing.get("tools", [])
        if tool not in {item.get("name") for item in listing.get("tools", [])}:
            raise ValueError("Tool is not advertised by this MCP server")
        return call(3, "tools/call", {"name": tool, "arguments": arguments or {}})
    finally:
        process.terminate()
        try: process.wait(timeout=3)
        except subprocess.TimeoutExpired: process.kill()

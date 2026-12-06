# Vampyre Web Console

The PS4 runs the model's HTTP API on your LAN (e.g. `192.168.1.50:8080` — set this in `GARLIC_PS4_HOST`). This Windows bridge provides HTTPS access through [Tailscale Funnel](https://tailscale.com/kb/1223/funnel), published at your own device's `https://<device>.<tailnet>.ts.net/` address. The PC must remain on and signed in to Tailscale. The PS4 API and FTP ports are LAN-only.

## Features

- One continuous chat stream has right-aligned user bubbles and left-aligned model replies. Activity appears as a single live line with the latest thought or action; its arrow opens the full reasoning, action summaries, and PC output. Proposed commands and file changes are collapsed for review before they run; raw API requests and tool-call JSON are hidden from the chat. Follow can be disabled while reading earlier output. Saved chats and projects are stored in `history.sqlite3` on the bridge, separate for each user.
- The composer stays enabled while the agent works. Follow-up prompts appear immediately and are sent with the next tool result, or after the current reply if no tool is pending. The queue is limited to ten follow-ups per tab.
- Admin-managed user accounts: new accounts start as **chat only**. File access can be granted separately; only admin can access the PC workspace, terminal, MCP, and user management. Sign-in cookies persist on the device until sign-out or clearing browser data.
- PS4 FTP browser starts at `/`, with navigation, upload, download, rename, folder creation, multiple selection, and recursive deletion. Confirm permanent deletion carefully.
- PC project file pane and workspace for admin file editing and approved agent output. Set `GARLIC_WORKSPACE` to the writable root you want the agent to work in; the UI always displays the actual location in use. PowerShell commands and configured stdio MCP tool calls require review in the interface. Read-only workspace tools may run automatically while Agent tools is checked. The native agent can call `ask_user` for decisions and continue after an answer. Agent tools is admin-only.
- Creating an admin project creates a PC folder with the same name inside the workspace. Chats in that project browse and write files there; approved agent commands start in that folder. A newly created project contains a short README. Project names must be valid Windows folder names.
- File tools accept relative paths and absolute paths within the displayed workspace root. Paths outside that root are rejected. Repeating the same failed action twice pauses the agent, and pending native tool approvals reappear when a saved chat is reopened.
- Quoted paths are normalized, missing folders report the nearest existing parent, and a requested filename with one exact match in the current project resolves to that file. The agent retains the first user request alongside recent tool steps, allowing the PS4 to reuse its prompt state during long agent tasks. Claims that desktop software is installed require an executable that actually exists.
- On an agent tool approval card, **Approve all this session** allows later writes, PC commands, and connected MCP calls in that browser tab without another prompt. A visible **Tool approvals on · Revoke** control restores individual review; signing out or closing the tab also ends the approval session. Only an administrator can use agent tools.
- Agent commands stream their output into the chat terminal while running, with a 15-minute ceiling. The read-only `desktop_tools` function locates installed .NET, Visual Studio Build Tools, Unity editors, and other developer tools. A reviewed PowerShell command can invoke their command-line interfaces. Interactive GUI automation needs an installed, configured MCP desktop adapter; the built-in filesystem and terminal tools do not operate mouse-driven application windows.
- If a required PC program is missing, the admin agent researches its publisher's official HTTPS source and proposes an install with its exact download/install and verification commands. The client always asks for explicit installation approval, even when **Approve all this session** is active. After approval it runs the install, checks the result, then runs the verification command before resuming the task. Skipping the install returns the decision to the agent. Restart the home bridge to advertise `install_tool` as a native PS4 API function; the client also accepts the JSON proposal until the bridge restarts.
- Admin agents can use `web_search` to find public web sources and `web_fetch` to read HTTPS pages. Results include source URLs and are treated as untrusted research data. These read-only tools run through the home bridge; local network and private addresses are rejected. Restart the bridge after updating its Python files to enable the new endpoints.
- Clickable appearance preview, custom color wheel, solid and gradient fills, local fonts, thinking setting, temperature, and up to 8,192 answer tokens. Preferences are kept in browser storage.

## Run on the home PC

Install Python 3 and sign this PC in to [Tailscale](https://tailscale.com) (free), with HTTPS Certificates enabled under the tailnet's DNS settings and Funnel enabled for this device. Start `Start-Home-Bridge-Tray.ps1` in PowerShell — it runs as a system tray icon (check "Show hidden icons") rather than a console window, and its right-click menu offers **Restart server** and **Close server**. (`Start-Home-Bridge.ps1` is the same logic without the tray icon, kept for manual/console use.)

The first run prompts for a strong administrator password, installs Flask and Waitress in a virtual environment, starts the local bridge, and publishes it with `tailscale funnel` at this device's own `https://<name>.<tailnet>.ts.net/` address — the tray icon's tooltip shows you the exact address once it's up.

Open vampyre on the PS4 and enable its API with L3. Enable GoldHEN FTP on port 2121 for file transfers. Configure `GARLIC_PS4_API_KEY` on the PC if the PS4 API requires a key.

For an existing running installation, keep `.session-secret` and `history.sqlite3` when updating the source. Do not publish those files, any Tailscale auth key, or `mcp-servers.json` if it contains secrets. Keep the administrator password in the bridge's process environment, not in source files.

### Starting it automatically at logon

Create a Windows **Scheduled Task**: Trigger — *At log on*; Action — program `powershell.exe`, arguments
`-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "<full path to>\Start-Home-Bridge-Tray.ps1"`;
Security options — *Run only when user is logged on* (so the tray icon can appear on your desktop).

## Model version

vampyre (1.22-src) offers native tool calls and reasoning. The bridge detects this and sends OpenAI-compatible tool schemas; the administrator still approves writes, commands, and MCP calls. The app shows incoming prompts and outgoing API text on the PS4 screen.

The bridge's PS4 FTP path is deliberately the full root as requested. Newly created users remain chat-only unless their role is changed. An admin account can run arbitrary terminal commands on the home PC.

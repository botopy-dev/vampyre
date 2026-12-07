<p align="center"><img src="docs/vampyre-logo.png" width="160" alt="vampyre logo"></p>

<h1 align="center">vampyre</h1>

<p align="center">
  A local LLM chat app that runs entirely on a jailbroken PS4 — no cloud, no subscription, no internet
  required to chat — plus an optional PC-side web console so you can keep talking to it from your phone
  or laptop, with a coding-agent that can read and edit files on your home PC.
</p>

<p align="center">
  <a href="https://github.com/botopy-dev/vampyre/releases/latest"><strong>⬇ Download the latest release</strong></a>
</p>

---

## What is this?

**vampyre** is a continuation of [DarkGarlic LLM](https://github.com/leonardo-alegria/garlic-llm), itself a
fork of the original **Garlic LLM** project — a homebrew PS4 application (GoldHEN plugin) that loads a
quantized LLM into the console's spare memory and lets you chat with it fully offline, with voice input,
text-to-speech, and a PS4-native UI driven entirely with a DualShock/DualSense controller.

vampyre keeps everything that made Garlic LLM and DarkGarlic work, and adds:

- **Rebranded identity** — new icon, loading screen, in-app logo and QR/web-chat payload.
- **Background customisation** — a Theme or a custom two-colour Gradient background, with its own
  controller-driven settings page (live preview, Up/Down to pick a field, Left/Right to adjust).
- **Busy-state UI glow** — a soft pulsing glow behind the chat icon while the model is generating.
- **Faster single-model flow** — the model picker is skipped entirely when only one model is installed.
- **Engine profiling hook** — optional per-token GPU-vs-CPU wall time logging (`/data/garlic_prof.txt`).
- **Video fix** — an `sfence` added before the framebuffer flip, fixing an occasional trailing-edge
  flicker of the previous frame.
- **A brand-new PC bridge** (`pc-bridge/`) — an optional Flask web console, published to the internet
  over [Tailscale Funnel](https://tailscale.com/kb/1223/funnel), so you can chat with your PS4's model
  from any browser, anywhere — complete with a coding agent that can search, read, write and test files
  on your home PC, approval-gated for anything that changes something, and now running as a proper
  system-tray app instead of a console window.

## Where vampyre comes from

```
Garlic LLM (upstream)  →  DarkGarlic LLM (fork, 1.19–1.22)  →  vampyre (this repo)
```

| Project | What it added |
| --- | --- |
| **Garlic LLM** | The original: a GoldHEN PS4 plugin running a quantized LLM fully offline, with voice, dictation, Python mode and a think mode. |
| **DarkGarlic LLM** | Settings and colour themes, a web chat surface, an agent-ready HTTP API, C-library locks, long pre-tokens kept whole, and a 1.22 release pairing a 27B model alongside the 9B. |
| **vampyre** (here) | The rebrand and UI changes above, plus the entire `pc-bridge/` web console and coding agent — built from scratch in this repo. |

See [`docs/UPSTREAM-README.md`](docs/UPSTREAM-README.md) for the original Garlic LLM documentation
(controls, voice setup, Python mode, think mode) — all of it still applies to vampyre's PS4 app, since
the on-console experience is unchanged except where noted above. [`DARKGARLIC-1.22-MERGE.md`](DARKGARLIC-1.22-MERGE.md)
documents how the 1.22 context runtime was merged with the DarkGarlic client features.

## Changelog

### vampyre (this fork)

- **App identity** — web-chat/QR JSON payload now reports `"vampyre"` instead of `"DarkGarlic LLM"`; new
  home-screen icon, loading-screen art and in-app logo.
- **Settings** — a Background option (Theme or a custom two-colour Gradient), with its own settings page
  (live preview, Up/Down to pick a field, Left/Right to adjust, faster while held), persisted in the
  settings file.
- **UI** — a soft pulsing glow behind the chat icon while the model is busy.
- **Model chooser** — the selection screen is skipped when only one model is present.
- **Engine** — optional per-token GPU-vs-CPU wall time profiling, enabled by writing `1` to
  `/data/garlic_prof.txt`.
- **Video** — the write-combined framebuffer is drained with an `sfence` before the flip, fixing an
  occasional trailing-edge flicker of the previous frame.
- **27B agent build (v1.3.0)** — the 27B is now an API-only model for agent clients (Hermes, the PC
  bridge, any OpenAI-compatible tool):
  - **Uncensored weights** converted from
    [`AtomicChat/Ternary-Bonsai-2.5-27B-Uncensored-GGUF`](https://huggingface.co/AtomicChat/Ternary-Bonsai-2.5-27B-Uncensored-GGUF)
    (Apache-2.0, based on `prism-ml/Ternary-Bonsai-2.5-27B`) with `pc/convert_27b.py` (63-layer core +
    a 512 MiB extension: `--drop=14 --ext`, 3-bit KV, an 8-layer 2K sliding window). They replace the
    self-abliterated file of v1.1–v1.2 described below. No MTP head (it no longer fits at 64K).
  - **64K context** on a base PS4 for the standalone 27B package (`vampyre-27b`): attention kernels laid
    out for 8 cache blocks (`kernels64.bin`, `pc/export_kernels_27b.py --blocks=8`); if 64K does not fit,
    the engine falls back to 32K by itself. The 27B inside the dual package runs at 32K.
  - **Status screen instead of the chat UI**: the console shows only the logo, whether the API is up, the
    console's address and the model's figures (context, GPU memory, requests answered, tokens and speed),
    in black and red. No on-console chat, keyboard, history, settings, voice or dictation; the API is always
    on. That frees the screen copies (24 MiB) and most fonts (~9 MiB of system RAM) for the context.
  - Tested on a base PS4: chat, tool calls, tool results and streaming; prompts up to 28K tokens read
    back correctly (about 30 tokens/s to read a prompt, about 12 tokens/s to write).
  - Known issues: prompts beyond 32K are not tested yet; one 28K prompt failed once while files were being
    uploaded to the console over FTP at the same time (it passed when repeated).
- **27B option (v1.1)** — the official Ternary Bonsai 2.5 27B weights, self-abliterated the same way the
  built-in 9B already ships: install the `--dual` package and it loads unrestricted — **once the weights
  are on the console** (see "A note on model weights" below; this isn't automatic for a fresh console).
  - The refusal direction was recovered without a GPU or a forward pass: by comparing, byte for byte, the
    public weight files of [`Qwen/Qwen3.8-27B`](https://huggingface.co/Qwen/Qwen3.8-27B) (the 27B's base
    model) against [`huihui-ai/Huihui-Qwen3.8-27B-abliterated`](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated)
    (their already-abliterated version of it) via targeted HTTP byte-range reads — no full download.
  - That diff turned out to be a clean, single-direction (rank-1) edit confined to `o_proj`, `down_proj`
    and `linear_attn.out_proj` of 35 middle layers (17–51 of 64), each changed by about the same amount.
    The shared direction was recovered with one SVD per layer (cosine agreement > 0.99999 across every
    layer and tensor checked, confirming it is a single global direction, not many).
  - That same direction was then projected out of the *official* ternary `bonsai-2.5-27b-t1.bin` at the
    identical layers and tensors — decoded with this repo's own `tl4t13s4` layout code
    (`pc/convert_27b.py`), each matrix's existing 4-bit scale table reused, and re-ternarized with the
    same error-minimising quantizer the original conversion uses. Every other byte of the file, including
    the embeddings, `lm_head` and the MTP head, is untouched.
  - An attempt to use a ready-made abliterated GGUF directly (`huihui-ai`'s own Ternary Bonsai PTQ1_0
    release) was tried first and discarded: its linear-attention tensors don't match the built-in model's
    exact head count, so a straight swap would have produced an incompatible file. Patching the direction
    into the official weights avoided that entirely.
- **PC bridge (new)** — a Flask + Waitress web console (`pc-bridge/`) that proxies to the PS4's own
  OpenAI-compatible `/v1/chat/completions` API:
  - Single-admin login, CSRF-protected, DPAPI-encrypted secrets at rest.
  - Streaming chat with native tool-calling (or a JSON-text compatibility path on older firmware).
  - A coding agent with `web_search`, `web_fetch`, `geocode`, `list_files`, `search_files`, `find_files`
    (glob), `read_file` (paginated), `write_file`, `edit_file` (targeted diff), `revert_file`,
    `run_command`, `run_tests` (auto-detects pytest/npm/dotnet), `install_tool`, `update_plan` (a live
    progress checklist), `ask_user` and `mcp_call`.
  - Human-approval gate on every action that writes, runs or installs anything.
  - Published to the internet over Tailscale Funnel, with a per-user password and session cookie.
  - Runs as a **system tray app** (`Start-Home-Bridge-Tray.ps1`) instead of a visible console window —
    right-click the tray icon to restart or close the server.

### DarkGarlic LLM (inherited, 1.19 → 1.22)

- Settings, colour themes and an in-browser web chat (1.21).
- An agent-ready HTTP API, C-library locks, and long pre-tokens kept whole.
- Garlic LLM 1.22: a 27B model ("Ternary Bonsai 2.5") running alongside the 9B ("Qwen3.5-9B"), in three
  install packages.

Full upstream history (Garlic LLM 1.0 → DarkGarlic 1.22) is preserved in this repository's git log.

## Requirements

- A **jailbroken PS4** running [GoldHEN](https://github.com/GoldHEN/GoldHEN).
- Enough free RAM for whichever model package you install (see the release notes for each package's
  requirement).
- *(Optional, for the PC bridge)* A Windows PC with [Tailscale](https://tailscale.com/) installed and a
  [Funnel](https://tailscale.com/kb/1223/funnel)-capable account, plus Python 3.11+.

## Installation

1. **Download** the latest release from the
   [Releases page](https://github.com/botopy-dev/vampyre/releases/latest) — pick the package matching
   your PS4's available memory (see the release notes).
2. **Install the PKG** on your PS4 using GoldHEN's package installer, the same way you would install any
   other homebrew package. If you have an older Garlic LLM, DarkGarlic LLM or vampyre package already
   installed, uninstall it first — vampyre reuses that package's title ID so it can update it in place,
   and an installer can otherwise refuse to reinstall over an equal-or-newer version.
3. **Place the model weights** — see "A note on model weights" below. This is the step a fresh console
   (one that never had Garlic LLM / DarkGarlic LLM installed before) is missing by default.
4. Launch **vampyre** from your PS4's home screen like any other app.

### A note on model weights

To keep the installable package small, it ships the app, kernels and model index only — **not** the
multi-gigabyte model weight files themselves. The app expects those already on the console, at a fixed
path recorded in the package's `model.idx`.

If your console already ran Garlic LLM / DarkGarlic LLM 1.22 before, the weights are very likely already
there and you don't need to do anything.

If it's a completely fresh console, download the weight files from the
[Releases page](https://github.com/botopy-dev/vampyre/releases) and run `Install-Weights.ps1` from that
download on a PC with GoldHEN FTP access to the console. The 27B's weights (`bonsai-2.5-27b-t1.bin.*.part`)
are in the latest release; the 9B and speech weights, which have not changed since, are in
[v1.2.0](https://github.com/botopy-dev/vampyre/releases/tag/v1.2.0) — put all the files in one folder:

```powershell
.\Install-Weights.ps1              # the 9B + speech weights (qwen3.5-9b-*, parakeet, nemotron, chatterbox-*)
.\Install-Weights.ps1 -Only 27b     # just the 27B weight (bonsai-2.5-27b-t1.bin)
.\Install-Weights.ps1 -Only all     # everything
```

Some of these files are bigger than GitHub's 2 GiB-per-asset release limit, so they ship split into
numbered `.NNN.part` chunks; the script reassembles them, checks the result against `checksums.sha256`,
and uploads each one to its correct `/data/` path over FTP automatically. We couldn't embed the weights
directly inside the `.pkg` itself (`build_chat.py --full`) — that build hits a confirmed upstream bug in
the OpenOrbis toolchain's `PkgTool.Core` ([LibOrbisPkg#56](https://github.com/maxton/LibOrbisPkg/issues/56),
[#64](https://github.com/maxton/LibOrbisPkg/issues/64)) that crashes packaging anything with several
gigabytes of embedded content — hence separate weight assets instead.

### Optional: setting up the PC bridge

The PC bridge lets you chat with your PS4's model from a phone or laptop browser, with an optional coding
agent that can work on files on that PC. It's entirely optional — the PS4 app works standalone.

1. Install [Tailscale](https://tailscale.com/download) on the PC you want to run the bridge from, sign in,
   and confirm Funnel is enabled for your tailnet (`Tailscale admin console → DNS → HTTPS Certificates`,
   and `Access Controls` if Funnel is gated on your plan).
2. Download this repo (or just the `pc-bridge/` folder from a release asset) onto that PC.
3. Open PowerShell in the `pc-bridge/` folder and run:
   ```powershell
   .\Start-Home-Bridge-Tray.ps1
   ```
   The first run creates a virtual environment, installs dependencies, and asks you to set a web console
   password (14+ characters). It then launches the server as a system tray icon (check "Show hidden
   icons" in your taskbar) and publishes it over your tailnet's HTTPS Funnel.
4. On your phone or another computer, open the HTTPS address the tray icon's tooltip shows you
   (`https://<your-device>.<your-tailnet>.ts.net/`), sign in with the password you set, and start chatting.

To set it up to start automatically at logon, add a Windows **Scheduled Task** (Trigger: *At log on*,
Action: `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File
"<path>\Start-Home-Bridge-Tray.ps1"`) — see [`pc-bridge/README.md`](pc-bridge/README.md) for full details.

## Running it

- **On the PS4:** launch vampyre, press **L3** to turn its local API on if you plan to use the PC bridge,
  and start chatting with the controller — voice input, dictation, Python mode and think mode all work
  exactly as in upstream Garlic LLM (see [`docs/UPSTREAM-README.md`](docs/UPSTREAM-README.md) for
  controls).
- **The PC bridge:** once started, right-click its tray icon any time to **Restart server** or
  **Close server**, or double-click it to open the workspace in your browser.

## What you can do with it

- **Chat fully offline**, controller-in-hand, with no internet connection at all — the whole point of the
  original Garlic LLM project.
- **Keep chatting from your phone** while away from the TV, through the PC bridge's web console, picking
  up the same conversation history.
- **Ask the agent to work on your PC's files** — e.g. *"search my project for every TODO comment and list
  them"*, *"add a dark-mode toggle to this HTML file"*, *"run the test suite and fix whatever fails"* — it
  proposes each file write, command or install for you to approve first, and keeps a live checklist of
  multi-step plans so you can follow along.
- **Ask it about the world** — current weather, traffic, or anything else requiring a live web search —
  through its `web_search`/`web_fetch`/`geocode` tools, with sources cited.
- **Customise the on-console look** — pick a background theme or a custom two-colour gradient from the
  in-app settings screen.

## License

[GPLv3](LICENSE), inherited from Garlic LLM and DarkGarlic LLM. See [`CREDITS.md`](CREDITS.md) for the
licenses of the third-party models bundled with this project (Qwen3.5, Ternary Bonsai 2.5, Chatterbox,
Parakeet TDT, Nemotron 3.5 ASR).

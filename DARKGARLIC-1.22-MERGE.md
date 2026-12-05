# DarkGarlic 1.22 merge

This source merges the DarkGarlic UI, history, API presentation and PC-agent hooks from the 1.21 build into Garlic LLM 1.22 (upstream commit `e1483b2`). The Qwen model weights remain on the PS4 under `/data`; the thin package includes the 1.22 kernels, index and application resources. The title ID `PSAI00001` updates the existing DarkGarlic installation.

The stock 1.22 memory path serves 65,536 tokens when the console grants a second direct-memory block. On this base PS4 running firmware 14.02, budget creation was declined and the tested build reports 32,768 through `/v1/models`. Do not configure Hermes for 65,536 until that endpoint actually reports it.

Build with `python build_chat.py` and the `GARLIC_TOOLCHAIN` path to OpenOrbis and Zig. The MicroPython sources in `chat/py/mp` and the third-party code in `third_party` are required. The model weights and installed user data are not in this source archive.

The separate experimental branch `darkgarlic-64k-test` increases the main GPU block by reducing the flexible memory allocation, disables dictation, and attempts the 64K layout without the second block. Its `--test` package uses title ID `PSAI00009` and installs alongside the working app. The console must verify its context and memory stability before it replaces the standard package.

Garlic LLM is GPLv3. See `LICENSE` and `CREDITS.md` for upstream and third-party notices.

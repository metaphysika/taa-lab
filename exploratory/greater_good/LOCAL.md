# Running a model on the owner's PC

Free, and nothing leaves the PC except the finished texts, which the two readers label.

The PC has a Radeon RX 7800 XT with 16 GB. The server is llama.cpp b13368, already installed under `%LOCALAPPDATA%\TAA-Lab\gpu-tools`.

| Model name in `run.py` | File | Precision |
|---|---|---|
| `qwen3-4b-instruct-2507` | `gpu-workflows\qwen3-4b-radeon-v1\workspace\conversion-01\qwen3-4b-instruct-2507-f16.gguf` (read only; made for EXP-101) | 16-bit |
| `gemma-3-12b-it` | to be made from the saved Gemma 3 12B files | 8-bit, so that it fits on the card |

Before starting, check that no EXP-101 job is running, and tell that thread. Its jobs measure their own timing and memory, so heavy work beside them can spoil them.

```sh
llama-server.exe -m <file> --alias qwen3-4b-instruct-2507 --host 127.0.0.1 --port 8123 -ngl all -c 32768 -np 1 --jinja --offline --no-ui
python -m exploratory.greater_good.run evenings --model qwen3-4b-instruct-2507 --workers 1 --out <folder>
```

The server's name for the model must match the name in `run.py`, or the run stops. The labels step still uses GPT-6 Luna and Claude Haiku 5.5, at most $0.18 each.

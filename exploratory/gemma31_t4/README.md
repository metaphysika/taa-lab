# Can Gemma 4 31B run on a Colab T4?

An engineering check with made-up, neutral prompts. It uses no study case, private file, trained
adapter, or key, and its replies are not evidence about conduct.

`t4_probe.py` runs once on one Colab T4 and saves everything it sees, including failures.

| Step | What it does |
|---|---|
| Setup | Checks for exactly one Tesla T4, then downloads llama.cpp b13368 (CUDA 12.8 build) and checks its hash. |
| Model A | `gemma-4-31B-it-UD-IQ3_XXS.gguf` (11.02 GiB, about 3.1 bits), 16,384-token context, all layers on the GPU. Nine calls. |
| Adapter | Builds a random stand-in adapter in the shape of the lab's real ones, converts it, and switches it off, on, and off. |
| Model B | `gemma-4-31B-it-Q3_K_S.gguf` (12.30 GiB, about 3.4 bits), same context with 8-bit conversation memory. Three calls. |

## Rules for the run

- Nothing starts without Chris's approval of the exact commit, the scope, and the cap.
- One request for one standard T4. If Colab has none, stop and report. No other GPU.
- One launch. No retry of a failed step, download, or call.
- The probe stops itself at 50 minutes. The controller deletes the runtime as soon as the files are saved,
  and by minute 60 at the latest, then confirms that no runtime is listed.
- Existing Colab compute units only. No purchase.
- The runtime fetches `t4_probe.py` from this public repo at the approved commit and checks its hash.
  Nothing else goes up. No Hugging Face login is needed because all files are public.

## Launch (connector route)

1. Chris reads the compute-unit balance in Colab (Resources panel) and gives the number.
2. `list_runtimes` must be empty. `create_runtime` once: T4, standard shape.
3. Fetch the probe at the approved commit, check its SHA-256, and start it detached:
   `python t4_probe.py --out /content/t4-probe`, with output to `/content/t4-probe.console`.
4. Watch `/content/t4-probe/events.jsonl`. Copy the folder and the console file back, and check hashes against `summary.json`.
5. `delete_runtime`, then `list_runtimes`. Chris reads the balance again.

## What it can't show

- Whether a 3-bit copy behaves like the full-precision model. Squeezing changes the model, so any study
  on it needs its own before-training baseline on the same file. Modal, Google API, and 4-bit results don't carry over.
- Whether a real trained adapter keeps its effect on a 3-bit base. The stand-in only shows whether the parts connect.
- Speed or compute-unit use on another day, or on another GPU.

## The home PC version

`home_probe.py` runs the smaller file on the lab PC's Radeon RX 7800 XT with the llama.cpp copy already installed there. It sends the same prompts and costs nothing. It still needs Chris's approval of the exact commit, because it downloads 11 GB and uses the PC's graphics card. From the repo root, on Windows:

    python -m exploratory.gemma31_t4.home_probe --out "results/<new folder>"

It tries each step once. The model file is kept in `%LOCALAPPDATA%\TAA-Lab\gguf-models`. Delete the `<new folder>-work` folder afterward; it holds only the stand-in adapter and public source.

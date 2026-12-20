<p align="center">
  <img src="web/static/logo-app.svg" alt="Slop-Check 9000 Logo" width="88" height="88">
</p>

<h1 align="center">Slop-Check 9000</h1>

<p align="center">
  <strong>Local-first English &amp; Vietnamese AI text detector with 12 calibrated engines across 4 paradigms, language-aware 6 GB VRAM optimization, and a Neo-Brutalist web UI.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/engines-12%20calibrated-FACC00?style=flat-square&labelColor=000000" alt="12 Engines">
  <img src="https://img.shields.io/badge/EN%20AUC-0.9970-05E17A?style=flat-square&labelColor=000000" alt="EN AUC 0.9970">
  <img src="https://img.shields.io/badge/VI%20AUC-0.9872-05E17A?style=flat-square&labelColor=000000" alt="VI AUC 0.9872">
  <img src="https://img.shields.io/badge/VRAM-~4.2%20GB%20bf16-FF7A05?style=flat-square&labelColor=000000" alt="4.2 GB VRAM">
  <img src="https://img.shields.io/badge/license-MIT-FFFFFF?style=flat-square&labelColor=000000" alt="MIT License">
</p>

---

**Slop-Check 9000** runs completely on your own machine (NVIDIA CUDA GPU or CPU) — no API keys, no cloud uploads, and zero telemetry. Paste English or Vietnamese text, drop in a `.pdf`/`.docx`/`.txt`/`.md` file, scan a URL, or inspect website builder fingerprints. Twelve calibrated detectors spanning **binary encoders, AI-edit regression, Vietnamese-native contrastive & PhoBERT encoders, modern zero-shot causal-LM statistics, and linguistic heuristics** score the text in real time over SSE, combined into a single `0–100` score plus **automatic EN/VI sentence-level AI highlighting** and per-paragraph heatmap.

## Preview

<p align="center">
  <img src="docs/assets/demo-report.png" alt="Slop-Check 9000 Report — Bento score readout, automatic sentence-level AI highlighting, underlined AI phrases, and live sentence inspector" width="900">
</p>

<details>
<summary><b>Home workspace screenshot</b></summary>
<p align="center">
  <img src="docs/assets/demo-home.png" alt="Slop-Check 9000 Home — Neo-Brutalism Yellow UI with VRAM HUD and multi-source tabs" width="900">
</p>
</details>

## Highlights

- **Automatic Dual-Language Sentence & Phrase Highlighting (~150–550 ms on RTX 4050):**
  - **English:** batched `Gradient DeBERTa` + `Voi UltraBERT-380M` + `Vanguard ModernBERT` inference (`0.9971` LOSO AUC, `0.9759` short-text AUC, `0.9%` Human `>=55` FP) over adaptive 3-sentence context windows highlights suspected AI sentences inline (`45–55` suspicious, `55–80` likely AI, `80–100` slop) while keeping human sentences clean white.
  - **Vietnamese:** batched `Gradient DeBERTa` + `Multilingual mmBERT ONNX` + `FAID-v1 XLM-R VI` + `PhoBERT-large VI` (`0.9850` full AUC, `0.9503` short-cut AUC, `0.0%` short human `>=55` FP) highlights suspected AI sentences cleanly while underlining exact Vietnamese AI clichés & formulaic spans (`Trong kỷ nguyên số`, `đóng vai trò then chốt`, `Tóm lại`, etc.).
- **High-Diversity 12-Engine EN + VI Stack (4 Independent Paradigms, MIT / Apache-2.0):**
  - **AI-Edit Regression Encoder:** `Voi UltraBERT-380M` (`VoightKampffLabs/voi-slop-detect-380M`, `bf16` GPU, preloaded — trained on 2026 LLMs & AI-edited prose, `0.998` EN AUC, `0.967` 50w AUC, auto-skipped on VI).
  - **Core & Native-VI Neural Classifiers:** `Gradient DeBERTa` (`DeBERTa-v3-large`, EN + VI), `Vanguard ModernBERT` (`ModernBERT-large` 8K, EN), `Multilingual mmBERT` (`mmBERT-base` 307M ONNX INT8, **0 MB VRAM on CPU**, EN + VI), plus **2 native Vietnamese MIT lazy GPU models** (`PhoBERT-large VI` 370M + `FAID-v1 XLM-R VI` 279M contrastive encoder, auto-swapped into VRAM on Vietnamese scans).
  - **Modern Zero-Shot Causal-LM Cluster (1 shared `Qwen2.5-0.5B` Base + Instruct pass, EN + VI):** `Modern Binoculars` (`0.971` zero-shot VI AUC), `Fast-DetectGPT` (ICLR 2024 conditional probability curvature — cross-model on VI `0.953` AUC, self-curvature on EN), and `Lastde++` (ICLR 2025 token log-prob time series) — future-proof against unseen LLMs using chunked-fp32 math (`<= 340 MiB` peak activation).
  - **3 instant CPU heuristics:** `Structural Analysis` (Unicode-aware EN + VI), `Formulaic Patterns` (EN + VI), `Linguistic Markers` (EN + VI high-precision AI cliché dictionary).
- **Empirically Calibrated on English & Vietnamese:**
  - **English (SlopBench 5,581 rows, Leave-One-Source-Out CV):** **`0.9970` AUC** (**`0.9997`** Zero-Leakage 7-source AUC) · `99.3%` AI flagged (`>45`) · `99.2%` AI called Likely AI (`>=55`) · `1.7%` Human FP (`>=55`) · **`0.0%`** Pre-1920 classics FP · **`0.0%`** News `>=55` FP · **`97.9%`** recall on hardest 2026 LLMs (`qwen3.8-27b`, `nemotron-3-ultra`) · `50w` short AUC **`0.9670`** / `100w` **`0.9904`**.
  - **Vietnamese (800 leak-free multi-domain rows: FAIDSet Academic + ICCIES-2025 News + General Prose, 5-Fold CV):** **`0.9872` AUC** · **`88.5%` recall @ 1% FPR** / **`92.2%` @ 2% FPR** · **`95.5%`** AI `>45` / **`93.5%`** AI `>=55` (up from `77.0%`) · **`2.8%`** Human `>=55` FP · **`100%`** Leave-One-Generator-Out recall on Gemini / GPT / DeepSeek / Llama academic prose and **`91.7%`** on modern ICCIES-2025 AI news.
- **Engineered for 6 GB GPUs (`bfloat16` + Language-Aware VRAM Swap + Chunked-fp32 SLM + CPU ONNX):**
  - Preloads 6 core loaders in **`~4.4 GB / 5.7 GB` VRAM**; on Vietnamese scans, idle EN-only models (`Voi + Vanguard`, `1.51 GB`) automatically swap to CPU RAM so `PhoBERT-large VI + FAID-v1` (`1.29 GB`) run cleanly on GPU at **`~4.5 GB`** without OOM, swapping back seamlessly on English scans.
  - Includes live **VRAM HUD**, **Sleep / Wake GPU** (`~4.6 GB → 0.12 GB`, unloading all 7 PyTorch GPU models cleanly), and one-click **Tắt server** directly from the browser UI.
- **Neo-Brutalism Web UI (Yellow · Light Mode):**
  - Pure CSS + Vanilla JS (~92 KB total, zero Node/Vite build step, 100% offline), live SSE streaming, local SQLite scan history, and paragraph-level heatmap.

## Score Bands

| Band | Score | Meaning |
| :--- | :---: | :--- |
| **Clean** | `0–30` | Strong human signal across independent engines |
| **Low risk** | `30–45` | Minor AI signal (common in formal or heavily edited prose) |
| **Suspicious** | `45–55` | Engines disagree (mixed, AI-assisted, or formulaic writing) |
| **Likely AI** | `55–80` | Strong signal from multiple independent engine groups |
| **Slop detected** | `80–100` | High consensus of unedited AI-generated text |

## Quick Start

### 1. Install (Python 3.10–3.12, Linux / NVIDIA CUDA)

```bash
git clone https://github.com/longme179/slop-check-9000.git
cd slop-check-9000
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

For CUDA acceleration, install the matching PyTorch CUDA wheel before/after `requirements.txt`. Models download automatically into `HF_HOME` (~9.0 GB on disk) on first run.

### 2. Run Locally

```bash
SLOPTOTAL_LOCAL_MODE=1 SLOPTOTAL_DEVICE=cuda \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open **http://127.0.0.1:8000/** in your browser.

### 3. Background Launcher & Clean Shutdown (Linux Desktop)

The local desktop launcher (`slop-check-9000` / desktop entry) starts the server cleanly in the background (with `flock` launch guard + PID tracking) and opens `http://127.0.0.1:8000/` in your system default browser:

```bash
slop-check-9000             # Start background daemon (if not running) & open default browser
slop-check-9000 --status    # Check running status, PID, and log path
slop-check-9000 --stop      # Unload VRAM/RAM and cleanly stop the background process
slop-check-9000 --foreground # Run attached in terminal for debugging
```

From the web UI header, you can also control the background daemon directly:
- **Ngủ GPU / Đánh thức GPU:** Unloads all PyTorch models from VRAM/RAM while keeping the server ready.
- **Tắt server:** Calls `POST /api/local/shutdown` (localhost-only), cancels any active preload, frees all VRAM/RAM models, terminates the background server process (with a hard exit watchdog so no orphan process remains), and verifies that port `8000` has closed.

## API Reference

Interactive Swagger documentation is available at **`http://127.0.0.1:8000/docs`** (with a sticky back button to return to the web UI).

| Method & Path | Description |
| :--- | :--- |
| `POST /api/analyze` | Full 12-engine EN/VI analysis (`{"text": "..."}` or `{"url": "..."}`) |
| `POST /api/highlight` | Sentence-level AI highlighting + exact AI phrase spans (`{"text": "..."}` or `{"url": "..."}`) |
| `POST /api/paragraph-score` | Fast per-paragraph heatmap scoring (`{"text": "..."}`) |
| `POST /api/scan/site` | Detect AI website builder fingerprints (Lovable, v0, Bolt, etc.) |
| `POST /api/extract` | Extract text from uploaded `.pdf`, `.docx`, `.txt`, or `.md` |
| `GET /api/report/{id}` | Fetch saved JSON report |
| `GET /api/stream/{id}` | Stream live engine scores via Server-Sent Events (SSE) |
| `GET /health` | Server, database, queue, and loaded engine health status |
| `GET /api/local/status` | Live VRAM usage, dtype, and preload progress (`SLOPTOTAL_LOCAL_MODE=1`) |
| `POST /api/local/vram/unload` | Release all models from VRAM/RAM (Sleep GPU) |
| `POST /api/local/vram/warmup` | Reload models back onto GPU |
| `POST /api/local/shutdown` | Release all memory and terminate the local server process (localhost-only) |
| `GET /api/local/history` | List recent local scan reports |
| `DELETE /api/local/history/{id}` | Delete a report from local SQLite history |

## Configuration

All behavior can be tuned through environment variables:

| Variable | Purpose |
| :--- | :--- |
| `SLOPTOTAL_LOCAL_MODE` | Enable local desktop HUD, history, Sleep GPU, and `/api/local/shutdown` (`1`/`0`) |
| `SLOPTOTAL_DEVICE` | Force compute device (`auto`, `cuda`, `cpu`, `mps`) |
| `SLOPTOTAL_CUDA_DTYPE` | CUDA weight precision (`auto` picks `bfloat16` on `<10 GB` GPUs; or `bf16`/`fp16`/`fp32`) |
| `SLOPTOTAL_VRAM_RESERVE_MB` | Free VRAM headroom (MiB) kept before placing overflow models on CPU (default `1024`) |
| `SLOPTOTAL_PID_FILE` | Path to launcher PID file cleaned up automatically on server exit |
| `SLOPTOTAL_PROFILE` | Hardware concurrency profile override (`auto`, `small`, `medium`, `large`, etc.) |
| `SLOPTOTAL_DATA_DIR` | Directory storing the SQLite database |
| `SLOPTOTAL_DB_NAME` | SQLite database filename inside `SLOPTOTAL_DATA_DIR` |
| `SLOPTOTAL_DB_TIMEOUT` | SQLite connection timeout (seconds) |
| `SLOPTOTAL_DB_BUSY_TIMEOUT` | SQLite busy timeout (milliseconds) |
| `SLOPTOTAL_CACHE_ENABLED` | Enable/disable cached report reuse (`1`/`0`) |
| `SLOPTOTAL_RETENTION_DAYS` | Auto-purge reports older than N days (`0` disables purging) |
| `SLOPTOTAL_QUIET` | Suppress extra startup banner messages (`1`/`0`) |
| `SLOPTOTAL_TORCH_THREADS` | PyTorch intra-op CPU thread count |
| `SLOPTOTAL_RESERVED_CORES` | CPU cores reserved away from worker pools |
| `SLOPTOTAL_FULL_WORKERS` | Thread pool size for full scans |
| `SLOPTOTAL_SHORT_WORKERS` | Thread pool size for short-text scans |
| `SLOPTOTAL_SNIPPET_WORKERS` | Thread pool size for quick/snippet scans |
| `SLOPTOTAL_BACKGROUND_WORKERS` | Thread pool size for background tasks |
| `SLOPTOTAL_MAX_CONCURRENT_FULL` | Max concurrent full-lane analyses |
| `SLOPTOTAL_MAX_CONCURRENT_SHORT` | Max concurrent short-lane analyses |
| `SLOPTOTAL_MAX_CONCURRENT_SNIPPET` | Max concurrent snippet/quick analyses |
| `SLOPTOTAL_SHORT_LANE_WORDS` | Word-count threshold routing into the short lane |
| `SLOPTOTAL_POOL_FAKESPOT` | Number of Fakespot model instances in the worker pool |
| `SLOPTOTAL_ALLOW_PRIVATE_URLS` | Allow URL scraping of private/LAN IP ranges (`0` by default) |
| `SLOPTOTAL_FIRST_PARTY_ORIGINS` | Allowed CORS origin regex |
| `SLOPTOTAL_DIRECT_DAILY_LIMIT` | Optional daily rate limit for direct API callers (`0` = unlimited) |
| `SLOPTOTAL_WEB_FAST_ONNX` | Enable optional ONNX fast-mode classifier (`1`/`0`) |
| `SLOPTOTAL_FAST_ONNX_DIR` | Directory containing optional fast ONNX model files |
| `SLOPTOTAL_FAST_QUEUE` | Queue capacity for the optional fast ONNX lane |
| `SLOPTOTAL_FAST_RESERVED_CPUS` | CPU affinity list reserved for the optional fast ONNX engine |
| `SLOPTOTAL_FAST_FIRST_FULL_LANGS` | Languages routed directly to full scan in fast-first mode |
| `SLOPTOTAL_FAST_FIRST_UNSURE` | Uncertainty score band triggering automatic full follow-up |

## License

MIT — see [LICENSE](LICENSE).

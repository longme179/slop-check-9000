<p align="center">
  <img src="web/static/logo-app.svg" alt="Slop-Check 9000 Logo" width="88" height="88">
</p>

<h1 align="center">Slop-Check 9000</h1>

<p align="center">
  <strong>English</strong> · <a href="README.vi.md">Tiếng Việt</a>
</p>

<p align="center">
  <strong>Local-first English &amp; Vietnamese AI text detector powered by 12 calibrated engines across 4 paradigms, language-aware 6 GB VRAM swapping, and an offline Neo-Brutalist web UI.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/engines-12%20calibrated-FACC00?style=flat-square&labelColor=000000" alt="12 Engines">
  <img src="https://img.shields.io/badge/EN%20AUC-0.9970-05E17A?style=flat-square&labelColor=000000" alt="EN AUC 0.9970">
  <img src="https://img.shields.io/badge/VI%20AUC-0.9872-05E17A?style=flat-square&labelColor=000000" alt="VI AUC 0.9872">
  <img src="https://img.shields.io/badge/VRAM-~4.2--4.5%20GB%20bf16-FF7A05?style=flat-square&labelColor=000000" alt="4.2-4.5 GB VRAM">
  <img src="https://img.shields.io/badge/license-MIT-FFFFFF?style=flat-square&labelColor=000000" alt="MIT License">
</p>

---

**Slop-Check 9000** runs entirely on your own machine (NVIDIA CUDA GPU or CPU) — no API keys, no cloud uploads, and zero telemetry. Paste English or Vietnamese text, drop in `.pdf`/`.docx`/`.txt`/`.md` files, scan a web URL, or check website builder fingerprints. Twelve empirically calibrated engines stream live verdicts over Server-Sent Events (SSE) into a single `0–100` score, paired with **automatic sentence-level AI highlighting** and a per-paragraph heatmap.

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

## 12-Engine Architecture (4 Independent Paradigms)

All model weights are pinned to exact Hugging Face commit SHAs in [app/config.py](app/config.py) (~9.0 GB on disk, 100% MIT / Apache-2.0, zero `trust_remote_code`).

| # | Engine | Code | Paradigm | Runtime &amp; VRAM | Languages | License |
| :-: | :--- | :-: | :--- | :--- | :---: | :---: |
| 1 | **Voi UltraBERT-380M** | `VO` | AI-Edit Regression Encoder | GPU `bf16` (~0.72 GB, EN swap group) | EN | Apache-2.0 |
| 2 | **Gradient DeBERTa** | `GR` | Binary Neural Classifier (`DeBERTa-v3-large`) | GPU `bf16` (~0.87 GB, resident) | EN + VI | MIT |
| 3 | **Vanguard ModernBERT** | `VG` | Long-Context Classifier (`ModernBERT-large` 8K) | GPU `bf16` (~0.79 GB, EN swap group) | EN | MIT |
| 4 | **Multilingual mmBERT** | `MM` | Multilingual ONNX Classifier (`mmBERT-base` 307M) | **CPU ONNX INT8 (0 MB VRAM)** | EN + VI + Multi | MIT |
| 5 | **PhoBERT-large VI** | `PB` | Native Vietnamese Encoder (`PhoBERT-large` 370M) | Lazy GPU `bf16` (~0.74 GB, VI swap group) | VI | MIT |
| 6 | **FAID-v1 XLM-R VI** | `FA` | Contrastive Encoder (`XLM-RoBERTa` + linear head) | Lazy GPU `bf16` (~0.55 GB, VI swap group) | VI | MIT |
| 7 | **Modern Binoculars** | `MB` | Zero-Shot PPL/X-PPL (`Qwen2.5-0.5B` Base + Instruct) | Shared GPU `bf16` (~1.88 GB, chunked `fp32`) | EN + VI | Apache-2.0 |
| 8 | **Fast-DetectGPT** | `FD` | Zero-Shot Conditional Curvature (ICLR 2024) | Shared `Qwen2.5-0.5B` pass (+0 MB VRAM; cross on VI, self on EN) | EN + VI | Apache-2.0 |
| 9 | **Lastde++** | `LD` | Zero-Shot Token Log-Prob Time Series (ICLR 2025) | Shared `Qwen2.5-0.5B` pass (+0 MB VRAM) | EN + VI | Apache-2.0 |
| 10 | **Structural Analysis** | `SA` | Structural Heuristics (EN + Vietnamese Unicode) | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |
| 11 | **Formulaic Patterns** | `FP` | Cliché Openers, Closers &amp; Fillers | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |
| 12 | **Linguistic Markers** | `LM` | High-Precision AI Cliché Dictionary | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |

## Highlights

- **Empirically Calibrated Accuracy:**
  - **English** *(5,581 multi-domain &amp; short-text rows, Leave-One-Source-Out CV)*: **`0.9970` ROC-AUC** (**`0.9997`** Zero-Leakage 7-source AUC) · **`99.3%`** AI flagged (`>45`) / **`99.2%`** AI called Likely AI (`>=55`) · **`1.7%`** Human `>=55` FP (`0.0%` Pre-1920 classics, `0.0%` News `>=55`) · **`97.9%`** recall on hardest 2026 LLMs (`qwen3.8-27b`, `nemotron-3-ultra`) · `50w` short AUC **`0.9670`** / `100w` **`0.9904`**.
  - **Vietnamese** *(800 leak-free, markdown-stripped multi-domain rows: FAIDSet Academic + ICCIES-2025 News + General Prose, 5-Fold CV)*: **`0.9872` ROC-AUC** · **`88.5%`** recall @ 1% FPR / **`92.2%`** @ 2% FPR · **`95.5%`** AI `>45` / **`93.5%`** AI `>=55` · **`2.8%`** Human `>=55` FP · **`100%`** Leave-One-Generator-Out recall on Gemini / GPT / DeepSeek / Llama academic prose and **`91.7%`** on modern ICCIES-2025 news.
  - *Honest limitation:* Heavily disguised colloquial/slang AI text (e.g. intentionally lowercase forum-style reviews with slang and abbreviations) overlaps strongly with casual human prose across all low-FPR detectors and can score below the flagging band.
- **Automatic Dual-Language Sentence &amp; Phrase Highlighting (~150–600 ms on RTX 4050):**
  - **English:** batched `Gradient DeBERTa + Voi UltraBERT-380M + Vanguard ModernBERT` (`0.9971` full AUC, `0.9759` short AUC, `0.9%` human `>=55` FP) highlights AI sentences inline (`45–55` suspicious, `55–80` likely AI, `80–100` slop) while keeping human sentences clean white.
  - **Vietnamese:** batched `Gradient DeBERTa + mmBERT ONNX + FAID-v1 + PhoBERT-large VI` (`0.9850` full AUC, `0.9503` short-cut AUC, `0.0%` short human `>=55` FP) with exact Vietnamese AI cliché phrase underlining.
- **Built for 6 GB GPUs (`bfloat16` + Language-Aware VRAM Swap + Chunked `fp32`):**
  - Preloads 6 core loaders in **`~4.4 GB / 5.7 GB` VRAM**. On Vietnamese scans, idle English-only models (`Voi + Vanguard`, `1.51 GB`) swap automatically to CPU RAM so `PhoBERT-large VI + FAID-v1` (`1.29 GB`) run cleanly on GPU at **`~4.5 GB`** with zero OOM, swapping back seamlessly on English scans.
  - Live **VRAM HUD**, **Sleep / Wake GPU** (`~4.6 GB → 0.12 GB`, releasing all 7 PyTorch models), and one-click **Shutdown** straight from the browser UI.
- **Offline Neo-Brutalism Web UI:**
  - Pure CSS + Vanilla JS (zero Node/Vite build step, 100% offline), live SSE streaming, local SQLite scan history, and paragraph-level heatmap.

## Score Bands

| Band | Score | Meaning |
| :--- | :---: | :--- |
| **Clean** | `0–30` | Strong human signal across independent engines |
| **Low risk** | `30–45` | Minor AI signal (common in formal or heavily edited prose) |
| **Suspicious** | `45–55` | Engines disagree (mixed, AI-assisted, or formulaic writing) |
| **Likely AI** | `55–80` | Strong signal from multiple independent engine groups |
| **Slop detected** | `80–100` | High consensus of unedited AI-generated text |

## Quick Start

### 1. Install (Python 3.10–3.12, Linux / Windows / macOS)

```bash
git clone https://github.com/longme179/slop-check-9000.git
cd slop-check-9000
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

For NVIDIA CUDA acceleration, install the matching CUDA PyTorch wheel before or after `requirements.txt`. Models download automatically into `HF_HOME` (~9.0 GB) on first run.

### 2. Run Locally

```bash
SLOPCHECK_LOCAL_MODE=1 SLOPCHECK_DEVICE=cuda \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Or use the helper scripts (`./scripts/start.sh` on Linux/macOS, `scripts\start.bat` on Windows), then open **http://127.0.0.1:8000/** in your browser.

### 3. Background Desktop Launcher (Linux)

```bash
slop-check-9000              # Start background daemon (if not running) & open default browser
slop-check-9000 --status     # Check running status, PID, and log path
slop-check-9000 --stop       # Release VRAM/RAM and stop the background daemon
slop-check-9000 --foreground # Run attached in terminal for debugging
```

From the web UI header you can also trigger **Sleep / Wake GPU** (unloads all 7 PyTorch models from VRAM/RAM while keeping the server ready) or **Shutdown Server** (`POST /api/local/shutdown`, localhost-only, releases all memory and terminates the background process cleanly).

### 4. Docker (CPU)

```bash
docker compose -f docker/docker-compose.yml up --build
```

## API Reference

Interactive Swagger UI is served at **`http://127.0.0.1:8000/docs`** (with a sticky back button to return to the web app).

| Method &amp; Path | Description |
| :--- | :--- |
| `POST /api/analyze` | Full 12-engine EN/VI analysis (`{"text": "..."}` or `{"url": "..."}`) |
| `POST /api/highlight` | Sentence-level AI highlighting + exact AI phrase spans |
| `POST /api/paragraph-score` | Fast per-paragraph heatmap scoring |
| `POST /api/scan/site` | Detect AI website builder fingerprints (Lovable, v0, Bolt, etc.) |
| `POST /api/extract` | Extract text from uploaded `.pdf`, `.docx`, `.txt`, or `.md` |
| `GET /api/report/{id}` | Fetch a saved JSON report |
| `GET /api/stream/{id}` | Stream live engine results via Server-Sent Events (SSE) |
| `GET /health` | Server, database, queue, and engine health status |
| `GET /api/local/status` | Live VRAM usage, dtype, and preload progress (`SLOPCHECK_LOCAL_MODE=1`) |
| `POST /api/local/vram/unload` | Release all PyTorch models from VRAM/RAM (Sleep GPU) |
| `POST /api/local/vram/warmup` | Reload core models back onto GPU |
| `POST /api/local/shutdown` | Release all memory and stop the local server (localhost-only) |
| `GET /api/local/history` | List recent local scan reports |
| `DELETE /api/local/history/{id}` | Delete a report from local SQLite history |

## Project Layout

```text
slop-check-9000/
├── app/
│   ├── engines/         # 12 calibrated EN + VI detectors & shared Qwen2.5 SLM cache
│   ├── routes/          # Web, REST API, SSE streaming, queue, and local HUD endpoints
│   ├── calibration.py   # Calibrated EN / VI / Multilingual scoring & quick_score
│   ├── calibration.json # Fitted weights, logit bounds, and band knots
│   ├── device_manager.py# bf16 placement, EN ↔ VI VRAM swap, Sleep/Wake GPU
│   └── highlighter.py   # Batched dual-language sentence & phrase highlighting
├── web/                 # Offline Neo-Brutalism HTML/CSS/JS frontend & SVG logos
├── scripts/             # Local launchers (start.sh/bat) & HF pin drift checker
├── docker/              # Optional CPU container setup
└── tests/               # Unit & regression test suite
```

## Configuration

| Variable | Purpose |
| :--- | :--- |
| `SLOPCHECK_LOCAL_MODE` | Enable local desktop HUD, history, Sleep GPU, and `/api/local/shutdown` (`1`/`0`) |
| `SLOPCHECK_DEVICE` | Compute device (`auto`, `cuda`, `cpu`, `mps`) |
| `SLOPCHECK_CUDA_DTYPE` | CUDA weight precision (`auto` picks `bfloat16` on `<10 GB` GPUs; or `bf16`/`fp16`/`fp32`) |
| `SLOPCHECK_VRAM_RESERVE_MB` | Free VRAM headroom (MiB) kept before CPU spillover (default `1024`; `768` recommended on 6 GB GPUs) |
| `SLOPCHECK_PID_FILE` | Path to launcher PID file cleaned up automatically on server exit |
| `SLOPCHECK_PROFILE` | Hardware concurrency profile override (`auto`, `small`, `medium`, `large`, etc.) |
| `SLOPCHECK_DATA_DIR` | Directory storing the SQLite database |
| `SLOPCHECK_DB_NAME` | SQLite database filename inside `SLOPCHECK_DATA_DIR` |
| `SLOPCHECK_DB_TIMEOUT` | SQLite connection timeout (seconds) |
| `SLOPCHECK_DB_BUSY_TIMEOUT` | SQLite busy timeout (milliseconds) |
| `SLOPCHECK_CACHE_ENABLED` | Enable/disable cached report reuse (`1`/`0`) |
| `SLOPCHECK_RETENTION_DAYS` | Auto-purge reports older than N days (`0` disables purging) |
| `SLOPCHECK_TORCH_THREADS` | PyTorch intra-op CPU thread count |
| `SLOPCHECK_RESERVED_CORES` | CPU cores reserved away from worker pools |
| `SLOPCHECK_FULL_WORKERS` | Thread pool size for full scans |
| `SLOPCHECK_SHORT_WORKERS` | Thread pool size for short-text scans |
| `SLOPCHECK_SNIPPET_WORKERS` | Thread pool size for quick/snippet scans |
| `SLOPCHECK_BACKGROUND_WORKERS` | Thread pool size for background tasks |
| `SLOPCHECK_MAX_CONCURRENT_FULL` | Max concurrent full-lane analyses |
| `SLOPCHECK_MAX_CONCURRENT_SHORT` | Max concurrent short-lane analyses |
| `SLOPCHECK_MAX_CONCURRENT_SNIPPET` | Max concurrent snippet/quick analyses |
| `SLOPCHECK_SHORT_LANE_WORDS` | Word-count threshold routing into the short lane |
| `SLOPCHECK_POOL_FAKESPOT` | Optional worker pool size override |
| `SLOPCHECK_ALLOW_PRIVATE_URLS` | Allow URL scraping of private/LAN IP ranges (`0` by default) |
| `SLOPCHECK_FIRST_PARTY_ORIGINS` | Allowed CORS origin regex |
| `SLOPCHECK_DIRECT_DAILY_LIMIT` | Optional daily rate limit for direct API callers (`0` = unlimited) |
| `SLOPCHECK_WEB_FAST_ONNX` | Enable optional ONNX fast-mode classifier (`1`/`0`) |
| `SLOPCHECK_FAST_ONNX_DIR` | Directory containing optional fast ONNX model files |
| `SLOPCHECK_FAST_QUEUE` | Queue capacity for the optional fast ONNX lane |
| `SLOPCHECK_FAST_RESERVED_CPUS` | CPU affinity list reserved for the optional fast ONNX engine |
| `SLOPCHECK_FAST_FIRST_FULL_LANGS` | Languages routed directly to full scan in fast-first mode |
| `SLOPCHECK_FAST_FIRST_UNSURE` | Uncertainty score band triggering automatic full follow-up |

## License

MIT — see [LICENSE](LICENSE).

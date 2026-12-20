<p align="center">
  <img src="web/static/logo-app.svg" alt="Logo Slop-Check 9000" width="88" height="88">
</p>

<h1 align="center">Slop-Check 9000</h1>

<p align="center">
  <a href="README.md">English</a> · <strong>Tiếng Việt</strong>
</p>

<p align="center">
  <strong>Trình phát hiện văn bản AI Tiếng Anh &amp; Tiếng Việt chạy hoàn toàn cục bộ với 12 engine hiệu chuẩn thuộc 4 hệ tư duy, tối ưu hoán đổi VRAM cho GPU 6 GB và giao diện web Neo-Brutalism ngoại tuyến.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/engines-12%20calibrated-FACC00?style=flat-square&labelColor=000000" alt="12 Engines">
  <img src="https://img.shields.io/badge/EN%20AUC-0.9970-05E17A?style=flat-square&labelColor=000000" alt="EN AUC 0.9970">
  <img src="https://img.shields.io/badge/VI%20AUC-0.9872-05E17A?style=flat-square&labelColor=000000" alt="VI AUC 0.9872">
  <img src="https://img.shields.io/badge/VRAM-~4.2--4.5%20GB%20bf16-FF7A05?style=flat-square&labelColor=000000" alt="4.2-4.5 GB VRAM">
  <img src="https://img.shields.io/badge/license-MIT-FFFFFF?style=flat-square&labelColor=000000" alt="MIT License">
</p>

---

**Slop-Check 9000** chạy 100% cục bộ trên máy của bạn (GPU NVIDIA CUDA hoặc CPU) — không cần API key, không gửi văn bản lên máy chủ bên ngoài và không thu thập dữ liệu. Hỗ trợ dán văn bản Tiếng Anh/Tiếng Việt, tải tệp `.pdf`/`.docx`/`.txt`/`.md`, quét đường dẫn web hoặc kiểm tra dấu vết trang web tạo bằng AI builder. Mười hai bộ kiểm tra đã hiệu chuẩn phát trực tiếp kết quả qua SSE thành 1 điểm tổng `0–100`, kèm **tự động tô màu từng câu nghi AI** và heatmap từng đoạn.

## Hình ảnh Minh họa

<p align="center">
  <img src="docs/assets/demo-report.png" alt="Báo cáo Slop-Check 9000 — Điểm tổng hiệu chuẩn, tự động highlight câu nghi AI, gạch chân cụm từ sáo rỗng và bảng soi từng câu" width="900">
</p>

<details>
<summary><b>Ảnh màn hình chính</b></summary>
<p align="center">
  <img src="docs/assets/demo-home.png" alt="Trang chủ Slop-Check 9000 — Giao diện Neo-Brutalism vàng với HUD VRAM và đa tab nguồn dữ liệu" width="900">
</p>
</details>

## Kiến trúc 12 Engine (4 Hệ tư duy Độc lập)

Toàn bộ trọng số mô hình được khóa cứng theo commit SHA trong [app/config.py](app/config.py) (~9.0 GB trên đĩa, 100% giấy phép MIT / Apache-2.0, không dùng `trust_remote_code`).

| # | Engine | Mã | Hệ tư duy | Runtime &amp; VRAM | Ngôn ngữ | Giấy phép |
| :-: | :--- | :-: | :--- | :--- | :---: | :---: |
| 1 | **Voi UltraBERT-380M** | `VO` | Hồi quy tỷ lệ biên tập AI (`UltraBERT-380M`) | GPU `bf16` (~0.72 GB, nhóm swap EN) | EN | Apache-2.0 |
| 2 | **Gradient DeBERTa** | `GR` | Phân loại nhị phân (`DeBERTa-v3-large`) | GPU `bf16` (~0.87 GB, thường trực) | EN + VI | MIT |
| 3 | **Vanguard ModernBERT** | `VG` | Phân loại ngữ cảnh dài (`ModernBERT-large` 8K) | GPU `bf16` (~0.79 GB, nhóm swap EN) | EN | MIT |
| 4 | **Multilingual mmBERT** | `MM` | Phân loại đa ngôn ngữ (`mmBERT-base` 307M) | **CPU ONNX INT8 (0 MB VRAM)** | EN + VI + Đa ngữ | MIT |
| 5 | **PhoBERT-large VI** | `PB` | Mô hình bản địa Tiếng Việt (`PhoBERT-large` 370M) | Lazy GPU `bf16` (~0.74 GB, nhóm swap VI) | VI | MIT |
| 6 | **FAID-v1 XLM-R VI** | `FA` | Học đối sánh (`XLM-RoBERTa` + đầu tuyến tính) | Lazy GPU `bf16` (~0.55 GB, nhóm swap VI) | VI | MIT |
| 7 | **Modern Binoculars** | `MB` | Zero-Shot PPL/X-PPL (`Qwen2.5-0.5B` Base + Instruct) | GPU `bf16` dùng chung (~1.88 GB, `fp32` theo lát) | EN + VI | Apache-2.0 |
| 8 | **Fast-DetectGPT** | `FD` | Độ cong xác suất có điều kiện (ICLR 2024) | Dùng chung pass `Qwen2.5-0.5B` (+0 MB VRAM; `cross` trên VI, `self` trên EN) | EN + VI | Apache-2.0 |
| 9 | **Lastde++** | `LD` | Chuỗi thời gian log-prob token (ICLR 2025) | Dùng chung pass `Qwen2.5-0.5B` (+0 MB VRAM) | EN + VI | Apache-2.0 |
| 10 | **Structural Analysis** | `SA` | Cấu trúc câu/đoạn &amp; dấu câu (hỗ trợ Unicode VI) | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |
| 11 | **Formulaic Patterns** | `FP` | Mẫu mở đầu, kết luận &amp; cấu trúc công thức AI | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |
| 12 | **Linguistic Markers** | `LM` | Từ điển cụm từ sáo rỗng AI độ chính xác cao | CPU (`<1 ms`, 0 MB VRAM) | EN + VI | MIT |

## Điểm nổi bật

- **Độ chính xác Hiệu chuẩn Thực nghiệm:**
  - **Tiếng Anh** *(5.581 mẫu đa miền &amp; đoạn ngắn, Leave-One-Source-Out CV)*: **`0.9970` ROC-AUC** (**`0.9997`** Zero-Leakage 7 nguồn) · **`99.3%`** bắt AI (`>45`) / **`99.2%`** AI chắc chắn (`>=55`) · **`1.7%`** báo nhầm `>=55` (`0.0%` văn cổ điển trước 1920, `0.0%` báo chí `>=55`) · **`97.9%`** trên các LLM 2026 khó nhất (`qwen3.8-27b`, `nemotron-3-ultra`) · đoạn ngắn `50` từ **`0.9670`** / `100` từ **`0.9904`**.
  - **Tiếng Việt** *(800 mẫu sạch bỏ markdown thuộc 3 miền: học thuật FAIDSet + báo chí ICCIES-2025 + văn xuôi tổng quát, 5-Fold CV)*: **`0.9872` ROC-AUC** · **`88.5%`** recall @ 1% FPR / **`92.2%`** @ 2% FPR · **`95.5%`** AI `>45` / **`93.5%`** AI `>=55` · **`2.8%`** báo nhầm `>=55` · **`100%`** recall Leave-One-Generator-Out trên văn học thuật Gemini / GPT / DeepSeek / Llama và **`91.7%`** trên báo chí AI ICCIES-2025.
  - *Giới hạn trung thực:* Văn bản AI được cố tình hóa trang cực đoan thành văn nói bình dân (viết thường toàn bộ, viết tắt, tiếng lóng đời thường) có phân phối gần trùng với người viết thật ở mọi detector giữ tỷ lệ báo nhầm thấp nên vẫn có thể lọt ngưỡng.
- **Tự động Highlight từng câu &amp; Cụm từ AI cho cả 2 Ngôn ngữ (~150–600 ms trên RTX 4050):**
  - **Tiếng Anh:** bộ ba `Gradient DeBERTa + Voi UltraBERT-380M + Vanguard ModernBERT` (`0.9971` AUC bài dài, `0.9759` đoạn ngắn, `0.9%` báo nhầm `>=55`) tô màu câu nghi AI (`45–55` vàng, `55–80` cam, `80–100` đỏ) và giữ câu sạch nền trắng.
  - **Tiếng Việt:** bộ bốn `Gradient DeBERTa + mmBERT ONNX + FAID-v1 + PhoBERT-large VI` (`0.9850` AUC bài dài, `0.9503` đoạn ngắn, `0.0%` báo nhầm `>=55` trên câu ngắn người Việt) kèm gạch chân chính xác các cụm từ sáo rỗng AI Tiếng Việt.
- **Tối ưu Chuyên sâu cho GPU 6 GB (`bfloat16` + Hoán đổi VRAM `EN ↔ VI` + `fp32` theo lát):**
  - Nạp sẵn 6 loader nền trong **`~4.4 / 5.7 GB` VRAM**. Khi quét Tiếng Việt, 2 model chỉ-Tiếng-Anh đang nhàn rỗi (`Voi + Vanguard`, `1.51 GB`) tự động chuyển sang RAM để nhường VRAM cho `PhoBERT-large VI + FAID-v1` (`1.29 GB`) ở mức **`~4.5 GB`** (0 OOM), và tự hoán đổi lại mượt mà khi quét Tiếng Anh.
  - Tích hợp **VRAM HUD** trực tiếp, nút **Ngủ GPU / Đánh thức GPU** (`~4.6 GB → 0.12 GB`, giải phóng đủ 7 model PyTorch) và nút **Tắt server** giải phóng bộ nhớ, kết thúc sạch tiến trình ngầm ngay trên trình duyệt.
- **Giao diện Web Neo-Brutalism Ngoại tuyến:**
  - Thuần CSS + Vanilla JS (không cần Node/Vite, chạy ngoại tuyến 100%), stream SSE theo thời gian thực, lịch sử quét SQLite cục bộ và heatmap từng đoạn.

## Thang điểm 5 Mức

| Mức | Khoảng điểm | Ý nghĩa |
| :--- | :---: | :--- |
| **Sạch (Clean)** | `0–30` | Tín hiệu người viết rõ rệt qua các engine độc lập |
| **Rủi ro thấp** | `30–45` | Có ít dấu hiệu AI (thường gặp ở văn trang trọng hoặc đã biên tập kỹ) |
| **Đáng nghi** | `45–55` | Các engine chưa đồng thuận (văn trộn, có AI hỗ trợ hoặc viết khuôn mẫu) |
| **Nhiều khả năng AI** | `55–80` | Nhiều nhóm engine độc lập cùng báo tín hiệu AI mạnh |
| **Phát hiện AI rõ rệt** | `80–100` | Đồng thuận rất cao là văn bản AI chưa qua chỉnh sửa |

## Cài đặt &amp; Chạy nhanh

### 1. Cài đặt (Python 3.10–3.12, Linux / Windows / macOS)

```bash
git clone https://github.com/longme179/slop-check-9000.git
cd slop-check-9000
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Để tăng tốc bằng NVIDIA CUDA, hãy cài đặt bản PyTorch CUDA tương ứng với GPU của bạn. Các mô hình (~9.0 GB) sẽ tự động tải vào thư mục `HF_HOME` ở lần chạy đầu tiên.

### 2. Khởi chạy Cục bộ

```bash
SLOPCHECK_LOCAL_MODE=1 SLOPCHECK_DEVICE=cuda \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Hoặc dùng script đi kèm (`./scripts/start.sh` trên Linux/macOS, `scripts\start.bat` trên Windows), sau đó mở **http://127.0.0.1:8000/** trên trình duyệt.

### 3. Trình khởi chạy Nền trên Desktop (Linux)

```bash
slop-check-9000              # Tự chạy server nền (nếu chưa mở) & mở trình duyệt mặc định
slop-check-9000 --status     # Xem trạng thái, PID và file log
slop-check-9000 --stop       # Giải phóng VRAM/RAM và tắt gọn tiến trình nền
slop-check-9000 --foreground # Chạy trực tiếp trên terminal để debug
```

Trên thanh tiêu đề giao diện web cũng có sẵn nút **Ngủ GPU / Đánh thức GPU** và **Tắt server** (`POST /api/local/shutdown`, chỉ chấp nhận localhost) giúp giải phóng toàn bộ bộ nhớ và tắt tiến trình nền an toàn không sót tiến trình mồ côi.

### 4. Docker (CPU)

```bash
docker compose -f docker/docker-compose.yml up --build
```

## Tài liệu API

Giao diện Swagger tương tác nằm tại **`http://127.0.0.1:8000/docs`** (có sẵn nút quay lại trang chính).

| Endpoint | Mô tả |
| :--- | :--- |
| `POST /api/analyze` | Phân tích đầy đủ 12 engine EN/VI (`{"text": "..."}` hoặc `{"url": "..."}`) |
| `POST /api/highlight` | Highlight câu nghi AI &amp; vị trí chính xác các cụm từ AI |
| `POST /api/paragraph-score` | Chấm heatmap nhanh từng đoạn văn |
| `POST /api/scan/site` | Kiểm tra dấu vết AI website builder (Lovable, v0, Bolt, ...) |
| `POST /api/extract` | Trích xuất văn bản từ tệp `.pdf`, `.docx`, `.txt`, `.md` |
| `GET /api/report/{id}` | Lấy lại báo cáo JSON đã lưu |
| `GET /api/stream/{id}` | Stream kết quả từng engine theo thời gian thực qua SSE |
| `GET /health` | Trạng thái server, cơ sở dữ liệu, hàng đợi và các engine |
| `GET /api/local/status` | Thông số VRAM, dtype và tiến độ nạp model (`SLOPCHECK_LOCAL_MODE=1`) |
| `POST /api/local/vram/unload` | Giải phóng toàn bộ model PyTorch khỏi VRAM/RAM (Ngủ GPU) |
| `POST /api/local/vram/warmup` | Nạp lại các model nền lên GPU |
| `POST /api/local/shutdown` | Giải phóng bộ nhớ và tắt tiến trình server cục bộ (chỉ localhost) |
| `GET /api/local/history` | Danh sách lịch sử quét cục bộ |
| `DELETE /api/local/history/{id}` | Xóa một báo cáo khỏi SQLite |

## Cấu hình Biến môi trường

Xem bảng biến môi trường đầy đủ (`SLOPCHECK_*`) trong [README.md](README.md#configuration) hoặc tệp mẫu [.env.example](.env.example).

## Giấy phép

MIT — xem [LICENSE](LICENSE).

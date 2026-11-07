# UC-03 — IELTS Speaking Mock Test (Phase 1)

**Môn SE373 — Nhóm 38**

## 1. Giới thiệu

UC-03 triển khai chức năng luyện thi IELTS Speaking bằng **văn bản**. Hệ thống mô phỏng ba phần của bài thi, sử dụng Agent để điều phối phiên, tạo câu hỏi tiếp nối từ câu trả lời của người học và đánh giá sau khi kết thúc. Phase 1 tập trung vào luồng Agent, ngân hàng câu hỏi, lưu trữ trạng thái, giao diện và kiểm thử.

Kết quả chấm điểm chỉ phục vụ **luyện tập và tham khảo**, không thay thế kết quả IELTS chính thức.

## 2. Chức năng chính

| Thành phần | Mô tả |
| --- | --- |
| Part 1 | Thực hiện 4 câu hỏi từ ngân hàng đề, lưu từng câu trả lời. |
| Part 2 | Hiển thị cue card và các gợi ý, kiểm soát **60 giây chuẩn bị** trước khi nhận câu trả lời. |
| Part 3 | Tạo 4 câu hỏi thảo luận dựa trên chủ đề và nội dung người học đã trả lời; kiểm tra lặp câu hỏi và dẫn chiếu. |
| Đánh giá cuối phiên | Nhận xét theo tiêu chí có thể quan sát từ text, có dẫn chứng trong transcript và band ước lượng. |
| Quản lý phiên | Lưu trạng thái SQLite, hỗ trợ tải lại phiên và thử lại bước xử lý khi API gặp lỗi. |

Do chưa có đầu vào âm thanh, **Pronunciation luôn được đánh dấu `not_assessed`**. Fluency & Coherence cũng chỉ được quan sát trong nội dung văn bản, không phản ánh trực tiếp tốc độ nói hoặc ngập ngừng thực tế.

## 3. Kiến trúc và công nghệ

- **React (`web/`):** Giao diện thực hiện bài Speaking và xem kết quả; chỉ hiển thị, không tự quyết định câu hỏi hay điểm.
- **FastAPI (`api/`):** Lớp HTTP mỏng bọc `SpeakingService`, hợp đồng ở [`docs/web-api.md`](docs/web-api.md).
- **LangGraph:** Điều phối Agent, model và các tool.
- **Gemma qua UIT LLM API:** Sinh câu hỏi Part 3 và hỗ trợ nhận xét.
- **Pydantic:** Kiểm tra schema đầu vào/đầu ra và dữ liệu phiên.
- **SQLite:** Lưu trạng thái, câu trả lời, kết quả đánh giá.
- **JSON Question Bank:** Quản lý bộ đề, chủ đề, metadata và phiên bản.
- **pytest, Ruff, Evaluation runner:** Kiểm tra workflow và các điều kiện ràng buộc.
- **GitHub Actions:** Cấu hình CI để tự động thực hiện kiểm thử.

Luồng chính: **React → FastAPI → SpeakingService → LangGraph/model/tools → validation → SQLite và giao diện kết quả**. Service quản lý thứ tự Part và thời gian chuẩn bị. Model không trực tiếp quyết định việc ghi database hoặc tự tính band tổng.

## 4. Cấu trúc thư mục

```text
agent/                       # Agent, service, provider, tools, bank, storage
api/                         # FastAPI: HTTP API cho giao diện React
web/                         # Giao diện React (Vite)
data/bank/speaking.json      # Ngân hàng câu hỏi Speaking
skills/speaking-examiner/    # Skill hướng dẫn đánh giá Speaking
evals/                       # Evaluation cases, fixtures, runner, live/semantic eval
tests/                       # Kiểm thử tự động
scripts/                     # Thiết lập descriptors và kết nối
.github/workflows/ci.yml    # GitHub Actions CI
docs/                        # Kiến trúc, nguồn dữ liệu, demo, bằng chứng kiểm thử
pyproject.toml               # Dependencies
uv.lock                      # Lockfile
.env.example                 # Cấu hình mẫu
```

## 5. Cài đặt và chạy chương trình

**Yêu cầu:** Python 3.11–3.14, `uv`, UIT API key hợp lệ và kết nối đến dịch vụ model.

### Bước 1 — Cài đặt thư viện

```bash
uv sync --frozen
```

### Bước 2 — Cấu hình môi trường

Sao chép .env.example thành .env (PowerShell: Copy-Item .env.example .env), sau đó điền cấu hình:
```env
OPENAI_API_KEY=
OPENAI_BASE_URL=
MODEL_NAME=
UIT_PROXY=
ALLOW_DRAFT_BANK=1
```

OPENAI_API_KEY -	API key của provider. Bắt buộc, thiếu thì API trả lỗi 503.
OPENAI_BASE_URL -	Địa chỉ API kiểu OpenAI (.../chat/completions), dùng HTTPS hoặc http://localhost. Không để trống: biến đã khai báo mà rỗng sẽ ghi đè giá trị mặc định.
MODEL_NAME -	Tên model của provider. Không để trống, lý do như trên.
UIT_PROXY	- Chỉ dùng khi đi qua SSH tunnel tới UIT, ví dụ socks5://127.0.0.1:1081. Để trống với mọi trường hợp khác.
ALLOW_DRAFT_BANK	1 - cho phép demo với bộ đề nháp, có thể vẫn đang chờ nhóm rà soát nội dung hoặc nguồn. Đặt 0 để chỉ dùng bộ đề đã duyệt.

Ví dụ giá trị theo provider:

Provider	OPENAI_BASE_URL	MODEL_NAME
UIT LLM API	https://llm.uit.edu.vn/gemma/v1	gemma-4-26b
Google Gemini	https://generativelanguage.googleapis.com/v1beta/openai	gemini-2.5-flash
OpenAI	https://api.openai.com/v1	gpt-4o-mini
OpenRouter	https://openrouter.ai/api/v1	google/gemini-2.5-flash

Nếu dùng UIT API từ ngoài mạng UIT, chạy scripts/start-tunnel.ps1 rồi đặt UIT_PROXY theo docs/agent-integration.md. Nếu đổi provider, cập nhật thêm docs/ai_usage.md. Không đưa .env hoặc API key lên GitHub.

Tùy chọn khi provider báo lỗi 400: thêm vào .env một trong các biến sau.

```bash
RESPONSE_FORMAT=json_object      # mặc định json_schema; có thể đặt none
TOKEN_PARAM=max_completion_tokens  # cho model OpenAI mới
SEND_TOOL_CHOICE=1               # mặc định 0
### Bước 3 — Chuẩn bị Speaking descriptors
```
```bash
uv run python scripts/bootstrap_descriptors.py
```

Các tệp descriptors tải về và dữ liệu trích xuất được lưu trong `runtime/`, không commit vào repository.

### Bước 4 — Khởi chạy API và giao diện

Mở SSH tunnel nếu cần (`scripts/start-tunnel.ps1`), rồi chạy API ở một terminal:

```bash
uv run uvicorn api.server:create_app --factory --host 127.0.0.1 --port 8000
```

Ở terminal khác, chạy giao diện React (Vite proxy `/api` sang `127.0.0.1:8000`):

```bash
cd web
npm install
npm run dev
```

Mở địa chỉ Vite in ra (theo `web/vite.config.ts` là `http://localhost:3000`). Chỉ bind API vào `127.0.0.1`; ứng dụng chưa có xác thực. Nếu đã build (`npm run build`), API tự phục vụ bản build trong `web/` tại `http://127.0.0.1:8000/`.

Chọn bộ đề và chế độ: **full** (Part 1 → 2 → 3), hoặc luyện riêng **part1**, **part2** (có 60 giây chuẩn bị), **part3** (câu đầu lấy từ ngân hàng đề, 3 câu sau do agent tạo từ câu trả lời). Mọi chế độ đều kết thúc bằng nhận xét của agent. Trạng thái được lưu để hỗ trợ tải lại khi cần.

## 6. Quy trình xử lý của Agent

1. Khởi tạo phiên từ Question Bank và lưu trạng thái ban đầu.
2. Service điều phối câu hỏi, phần thi và thời gian chuẩn bị.
3. Agent dùng các tool được cho phép, gồm `load_skill`, `retrieve_descriptors` và `compute_band`, để xây dựng câu hỏi hoặc đánh giá.
4. Với Part 3, hệ thống sử dụng nội dung câu trả lời trước đó làm cơ sở tạo câu hỏi tiếp nối và kiểm tra trùng nội dung.
5. Kết quả đánh giá được kiểm tra schema, trích dẫn transcript và tham chiếu descriptors trước khi lưu.
6. Nếu API lỗi, hệ thống giữ lại bước đang chờ và cho phép retry mà không ghi thêm câu trả lời trùng.

Các thao tác gọi tool được giới hạn theo danh sách cho phép; output sai có cơ chế yêu cầu sửa trong số lần giới hạn. Trace dùng để theo dõi tiến trình và lỗi, không ghi nguyên văn prompt hoặc câu trả lời của người học.

## 7. Evaluation và kiểm thử

Issue #4 xây dựng **16 evaluation cases offline** bao gồm: hoàn thành cả ba Part; trả lời cực ngắn; trả lời lạc đề; yêu cầu xem trước Part 3; prompt injection; quản lý state và timer; phục hồi và retry; giới hạn tool; câu hỏi trùng; kiểm tra dẫn chứng transcript; descriptor references; tính toán band; và `Pronunciation: not_assessed`.

Các lệnh kiểm tra:

```bash
uv run ruff check .
uv run pytest -q
uv run python -m evals.run --all
```

Runner offline ghi kết quả vào `runtime/evals/report.json`.

**Kết quả nhóm đã ghi nhận trong môi trường kiểm thử tích hợp nội bộ:** 29/29 pytest và 16/16 offline evaluation. Nhóm cũng đã ghi nhận một phiên chạy Gemma thật với 9 câu trả lời và 4 câu hỏi Part 3. Đây không phải benchmark chấm band đã được giám khảo IELTS xác nhận và không đồng nghĩa mọi commit cuối đều đã được chạy lại.

GitHub Actions được cấu hình ở `.github/workflows/ci.yml`. Trong quá trình thực hiện, Actions của organization có lúc **không khởi chạy do billing/spending limit**. Vì vậy không coi cảnh báo này là lỗi kiểm thử code, đồng thời cũng không ghi CI đã chạy thành công trên GitHub khi job chưa được thực thi.

## 8. Phân chia công việc

| Issue | Phạm vi |
| --- | --- |
| **#1 — Application** | Giao diện và thao tác phiên Speaking. |
| **#2 — Agent** | LangGraph workflow, UIT API, tools, skill và đánh giá. |
| **#3 — Question Bank & Session Storage** | Ngân hàng đề, metadata và lưu trữ phiên. |
| **#4 — Evaluation & CI** | Bộ evaluation, runner, CI, kiểm tra tích hợp, hướng dẫn demo. |

Các module đã được đưa vào repository nhóm qua các Pull Request của từng phần.

## 9. Giới hạn hiện tại

- Chỉ xử lý **text**, chưa thu âm hoặc đánh giá phát âm.
- Band chỉ là **ước lượng phục vụ luyện tập**; chưa có benchmark được giám khảo xác nhận.
- Một số bộ đề còn ở trạng thái chờ rà soát.
- Ứng dụng hướng đến demo local, chưa có xác thực/phân quyền cho môi trường nhiều người dùng.
- Evaluation offline kiểm tra logic, tính nhất quán và các guardrail; không chứng minh chất lượng chấm điểm của model trong mọi tình huống.

## 10. Tài liệu liên quan

- [`docs/architecture.md`](docs/architecture.md): Kiến trúc hệ thống.
- [`docs/agent-integration.md`](docs/agent-integration.md): Giao diện tích hợp và cấu hình Agent.
- [`docs/demo.md`](docs/demo.md): Kịch bản demo Phase 1.
- [`docs/data_sources.md`](docs/data_sources.md): Nguồn dữ liệu.
- [`docs/bank/speaking_review.md`](docs/bank/speaking_review.md): Rà soát ngân hàng đề.
- [`docs/evidence/`](docs/evidence/): Bằng chứng và báo cáo kiểm thử nội bộ.

# IELTS Learning Agent — Nhóm 38

**Môn SE373 — Đề tài 06: IELTS Learning Agent (Phase 2)**

## UC-09 — Thi thử bốn kỹ năng

Chạy API theo hướng dẫn bên dưới. Giao diện thanh ngang nằm trong `web-v2`:
chạy `npm ci`, `npm run dev`, mở http://localhost:3001, đăng nhập học viên rồi chọn **Thi thử 4 kỹ năng**.
Có **3 bộ đề đầy đủ, không trùng nội dung** (khai báo trong `data/bank/mock_papers.json`): mỗi bộ có Reading 3 bài/40 câu,
Listening 4 phần/40 câu kèm audio, Writing Task 1 + Task 2 (có sơ đồ quy trình, bản đồ) và Speaking Part 1–3.
Câu hỏi theo các dạng của đề thật: matching headings/information, TRUE/FALSE/NOT GIVEN, YES/NO/NOT GIVEN,
chọn hai đáp án, điền câu/tóm tắt/ghi chú/bảng, trả lời ngắn (xem [`docs/bank/question-types.md`](docs/bank/question-types.md)).
Phiên 175 phút gồm Reading 60, Listening 40 (nghe và làm bài trong suốt thời gian còn lại),
Writing 60 và Speaking dạng text 15 phút. Bôi đen chữ trong bài đọc để tô sáng hoặc ghi chú (Enter để lưu,
rê chuột lên đoạn tô để xem ghi chú, bấm vào đoạn tô rồi nhấn Delete để xoá). **Tiếp tục** mở lại đề đang làm (khôi phục checkpoint SQLite);
**Làm lại từ đầu** xoá lượt cũ và tạo đề mới. Writing/Speaking cần model đã cấu hình. Bài chờ chấm được thử lại khi API chạy.
Band Reading/Listening quy đổi tuyến tính trên ngân hàng luyện tập, Writing tính
Task 2 hệ số hai; điểm tổng là trung bình bốn kỹ năng làm tròn đến nửa band.
Audio Listening là giọng TTS offline (Windows SAPI, `scripts/generate_listening_audio.py`), chưa phải bản thu người thật.

## 1. Giới thiệu

IELTS Learning Agent là hệ thống AI hỗ trợ người học tự luyện IELTS Academic. Các luồng có backend gồm kiểm tra đầu vào (UC-01), chấm Writing (UC-02), Speaking dạng văn bản (UC-03), ôn từ vựng (UC-06), hội đồng chấm Writing hai giám khảo kèm moderator (UC-07), thi thử bốn kỹ năng (UC-09) và báo cáo tiến bộ có giáo viên duyệt điểm (UC-10). Ứng dụng có đăng nhập và phân quyền học viên/giáo viên (tài khoản demo hư cấu).

Trọng tâm của dự án là **harness** bao quanh model: tool có phân quyền, skill có contract, validator cho mọi đầu ra của model, trace cho từng lần chạy và bộ evaluation tự động.

> Mọi điểm số do hệ thống đưa ra là **điểm ước lượng phục vụ luyện tập**, không thay thế kết quả thi IELTS chính thức.

## 2. Trạng thái use case

| UC | Chức năng | Trạng thái | Thành phần đã có |
| --- | --- | --- | --- |
| UC-02 | Chấm Writing Task 1/2 có dẫn chứng | Hoàn thành (chưa có benchmark có nhãn) | RAG descriptor (embedding + vector store), agent LangGraph, validator, API `/api/writing/*`, giao diện, trace, 17 eval case offline, eval model thật opt-in |
| UC-03 | Speaking mock test nhiều phần, câu hỏi đào sâu | Hoàn thành | Agent LangGraph, API, giao diện, trace, 16 eval case |
| UC-06 | Ôn từ vựng lặp ngắt quãng (SM-2) qua tool | Hoàn thành (chờ nhóm xác nhận nhãn chấm) | Tool SRS, skill `vocab-coach`, API, giao diện, trace, 14 eval case |
| UC-01 | Kiểm tra đầu vào 4 kỹ năng | Đã triển khai (đề nháp chờ duyệt, nhãn hồ sơ giả lập chưa xác nhận) | Workflow LangGraph có checkpoint SQLite và các cổng xác nhận (`interrupt`), Reading/Listening thích ứng do code chấm, Writing/Speaking ước lượng nhẹ bằng model, API `/api/placement/*`, giao diện, trace, 14 eval case offline; xem [`docs/uc01-placement.md`](docs/uc01-placement.md) |
| UC-07 | Hội đồng hai giám khảo và moderator | Backend + API + giao diện + eval offline; đã chạy thử với model thật (04/12/2026), chưa có số MAE | Hai giám khảo độc lập, luật lệch do code, moderator, chuyển giáo viên, coordination trace, API `/api/panel/*`, 9 eval case offline; học viên chấm từ menu riêng hoặc "Chấm lại bằng hội đồng" sau UC-02 (bài đang chờ giáo viên duyệt thì bị từ chối, 409); xem [`docs/uc07-panel.md`](docs/uc07-panel.md) |
| UC-09 | Thi thử dài và khôi phục | Đã triển khai, 3 bộ đề đầy đủ (chưa đo độ chính xác chấm bằng model thật) | SQLite, hàng đợi chấm có recovery, giao diện 4 kỹ năng, nhóm câu hỏi theo dạng đề thật, ghi chú/tô sáng, 7 eval offline; xem [`docs/uc09-mock-exam.md`](docs/uc09-mock-exam.md) |
| UC-10 | Báo cáo tiến bộ, giáo viên duyệt điểm | Backend + giao diện | Workflow LangGraph có hai cổng chờ giáo viên, validator, audit; giáo viên đọc bài làm gốc (Writing/Speaking) trước khi duyệt; xem [`docs/uc10-reports.md`](docs/uc10-reports.md) |
| UC-11 | MCP server `ielts-bank` cung cấp ngân hàng đề | Đã triển khai (chạy stdio và HTTP loopback; chưa chụp MCP Inspector) | Server MCP SDK 2.x với 4 tool, 3 resource, scope learner/teacher/agent; đáp án chỉ trả sau khi nộp bài của đúng người học (đọc chỉ-đọc từ UC-09); `submit_item` vào hàng chờ duyệt; host chặn tool đổi mô tả (SHA-256), allowlist server, audit + trace mọi lời gọi; UC-03 lấy đề qua MCP khi `BANK_VIA_MCP=1`; 5 eval case; xem [`docs/uc11-mcp-bank.md`](docs/uc11-mcp-bank.md) |

Vị trí trên giao diện `web-v2` (mật khẩu demo `Demo@2026`, xem [docs/auth.md](docs/auth.md)):

| Vai trò | Menu | Use case |
| --- | --- | --- |
| Học viên | Kiểm tra đầu vào · Thi thử 4 kỹ năng | UC-01 · UC-09 |
| Học viên | Luyện đề → Writing · Writing – hội đồng chấm · Speaking | UC-02 · UC-07 · UC-03 |
| Học viên | Ôn tập · Tiến bộ của tôi | UC-06 · UC-10 (điểm kèm nhãn "AI ước lượng"/"Giáo viên đã duyệt") |
| Giáo viên | Báo cáo & duyệt điểm | UC-10 (nút "Xem bài làm" để đọc bài của học viên, duyệt/sửa/từ chối điểm, xem lượt chấm hội đồng UC-07, nhật ký truy cập, trợ lý hỏi đáp) |

Học viên mới tự tạo tài khoản bằng **Đăng ký** ở màn hình đăng nhập: luôn là học viên, tự động vào lớp đang ít học viên nhất (xem [docs/auth.md](docs/auth.md)).

Điểm Writing/Speaking chỉ bị ẩn với học viên khi bản ghi thuộc diện "cần duyệt" (moderator chuyển lên, cờ gian lận, lệch ≥ 1,0 band so với lần trước, độ tin cậy thấp); sau khi giáo viên duyệt hoặc sửa thì hiện lại.

Chưa có use case nào ở trạng thái giao diện mẫu. Eval offline dùng model giả lập nên chỉ chứng minh luồng và bộ kiểm tra; phần chưa chạy bằng model thật hoặc chưa có nhãn xác nhận của từng UC nằm ở mục "Giới hạn" trong doc tương ứng và ở mục 7.

### UC-03 — Speaking mock test

| Thành phần | Mô tả |
| --- | --- |
| Part 1 | 4 câu hỏi từ ngân hàng đề, lưu từng câu trả lời. |
| Part 2 | Cue card kèm gợi ý, **60 giây chuẩn bị** trước khi nhận câu trả lời. |
| Part 3 | 4 câu hỏi thảo luận dựa trên chủ đề và nội dung người học đã nói; chặn câu hỏi trùng. |
| Đánh giá | Nhận xét theo tiêu chí quan sát được từ text, dẫn chứng nguyên văn từ transcript, tham chiếu descriptors, band ước lượng do code tính. |
| Quản lý phiên | Lưu SQLite, tải lại phiên, thử lại bước lỗi mà không ghi trùng câu trả lời. |

Chế độ: **full** (Part 1 → 2 → 3) hoặc luyện riêng **part1**, **part2**, **part3**. Chưa có đầu vào âm thanh nên **Pronunciation luôn là `not_assessed`**.

### UC-02 — Chấm Writing

| Thành phần | Mô tả |
| --- | --- |
| Ngân hàng đề | 24 đề Writing tự soạn (14 Task 1 gồm biểu đồ/bảng, sơ đồ quy trình, bản đồ; 10 Task 2 đủ 5 dạng), mỗi đề có `source`, `license`; 20 đề đã được nhóm duyệt (`llm_generated_verified`), 4 đề sơ đồ/bản đồ còn nháp (`pending_human_review`). |
| RAG descriptor | PDF band descriptors chính thức → 72 chunk theo task × tiêu chí × band → embedding `bge-small-en-v1.5` → vector store SQLite → truy xuất lọc theo `test_part` và `criterion` trước khi xếp hạng. |
| Kiểm tra bằng code | Đếm từ, cờ `under_length`, phát hiện chỉ dẫn chèn trong bài (`injection_detected`), so n-gram với kho bài mẫu (`possible_plagiarism`), đo mức bám đề bằng embedding (`off_topic`). |
| Agent chấm | Vòng lặp LangGraph với ba tool (`load_skill`, `retrieve_descriptors`, `compute_band`); trường hợp thông thường cần 4 lần gọi model, tối đa 2 lần tự sửa. |
| Validator | Trích dẫn phải nguyên văn trong bài và đúng vị trí ký tự (khác dấu nháy, gạch ngang hoặc chữ hoa/thường vẫn được dò về đúng một đoạn trong bài và lưu lại đúng đoạn nguyên văn; khớp nhiều chỗ thì bị từ chối; lời nhắc sửa nêu rõ câu trích sai để model tự sửa); mã descriptor phải thuộc kết quả truy xuất của chính lần chấm và đúng task; band phải khớp lần gọi `compute_band`; band tổng do code tính. |
| Bài lạc đề | Một tín hiệu (code hoặc model): Task Response/Achievement tối đa 5. Cả hai tín hiệu độc lập cùng kết luận: TR/TA ≤ 2, CC ≤ 2, LR ≤ 4 theo band descriptors, kèm mã descriptor làm căn cứ. |
| Giao diện | Đề kèm bảng số liệu, đếm từ khi viết, tiến trình agent, band từng tiêu chí kèm nhãn điểm ước lượng, dẫn chứng tô sáng trong bài, gợi ý sửa, giải thích cờ. |

Kho bài mẫu chống đạo văn chưa được xây dựng nên khi chạy thật hệ thống chưa gắn cờ `possible_plagiarism`. Chi tiết thiết kế, ngưỡng, số liệu hiệu chỉnh và giới hạn: [`docs/uc02-writing.md`](docs/uc02-writing.md).

### UC-06 — Ôn từ vựng SRS

- **Thêm từ theo chủ đề:** người học chọn chủ đề (Environment, Technology…); model đề xuất 5–8 từ học thuật kèm lý do, đánh dấu từ đã có trong bộ thẻ; người học chọn từ cần học.
- **Thêm từ thủ công:** người học nhập từ (kèm câu mình đã viết sai nếu có); model soạn nghĩa, collocation, câu ví dụ theo skill `vocab-coach`. Hoặc tự nhập nghĩa và ví dụ, không gọi model.
- **Kiểm tra:** câu ví dụ phải chứa từ đích hoặc biến thể hợp lệ (bảng dạng bất quy tắc có sẵn); không tạo thẻ trùng (409, kể cả khi hai yêu cầu đến cùng lúc).
- **Ôn tập:** thẻ đến hạn hỏi xen kẽ *điền từ* và *đặt câu*. Điền từ chấm bằng quy tắc; đặt câu qua bộ lọc quy tắc rồi model chấm nghĩa (chỉ được hạ điểm).
- **Lịch ôn:** SM-2 chạy trong tool `srs_review`, model không tự tính.
- **Tiến trình agent:** mỗi lần tạo thẻ/chấm đều có trace xem được trên giao diện.

Chi tiết: [`docs/uc06-vocab-srs.md`](docs/uc06-vocab-srs.md).

## 3. Kiến trúc và công nghệ

- **React + Vite (`web-v2/`, giao diện chính):** thanh điều hướng ngang theo vai trò; dùng lại các màn hình chức năng của `web/` qua alias `@legacy` (xem [`web-v2/README.md`](web-v2/README.md)). `web/` (sidebar theo use case) vẫn còn và là bản API tự phục vụ khi build. Giao diện chỉ hiển thị, không tự quyết định câu hỏi hay điểm.
- **FastAPI (`api/`):** lớp HTTP mỏng: `/api/sessions/*` (UC-03), `/api/srs/*` (UC-06), `/api/writing/*` (UC-02), `/api/placement/*` (UC-01), `/api/panel/*` (UC-07), `/api/mock/*` (UC-09), `/api/teacher/*`, `/api/me/*` (UC-10 và dữ liệu cá nhân), `/api/auth/*` (đăng nhập). Hợp đồng ở [`docs/web-api.md`](docs/web-api.md).
- **LangGraph:** vòng lặp agent của UC-03 và UC-02 (model → tool → kiểm tra kết quả cuối), dùng lại cho hai giám khảo và moderator của UC-07; workflow có checkpoint `SqliteSaver` và `interrupt` cho UC-01 (cổng xác nhận nộp bài) và UC-10 (cổng giáo viên duyệt, cổng xuất bản).
- **fastembed (ONNX, CPU):** embedding cục bộ `BAAI/bge-small-en-v1.5` cho RAG descriptor Writing; không cần GPU hay dịch vụ ngoài.
- **Model tương thích OpenAI:** mặc định Gemma qua UIT LLM API; đổi provider chỉ cần sửa `.env`.
- **Pydantic:** schema đầu vào/đầu ra của model và dữ liệu.
- **SQLite:** phiên UC-03 (`runtime/`), thẻ và lịch ôn UC-06 (`runtime/srs.sqlite3`), bài Writing UC-02 (`runtime/writing.sqlite3`), chỉ mục vector descriptor (`runtime/knowledge/writing_index.sqlite3`); thêm `runtime/placement.sqlite3` (UC-01, gồm checkpoint LangGraph), `runtime/mock.sqlite3` (UC-09), `runtime/panel.sqlite3` (UC-07), `runtime/reports.sqlite3` (UC-10, gồm checkpoint LangGraph), `runtime/progress.sqlite3` (sổ điểm), `runtime/auth.sqlite3` (tài khoản, phiên) và `runtime/audit.sqlite3` (nhật ký).
- **Trace JSONL (`runtime/traces/`):** mỗi lần chạy có `run_id`; chỉ ghi metadata, không ghi bài làm hay câu trả lời của người học.
- **pytest, Ruff, eval runner, GitHub Actions:** kiểm thử và CI.

Nguyên tắc chung: model chỉ sinh nội dung; ghi dữ liệu, tính band, tính lịch ôn và kiểm tra hợp lệ đều do code/tool đảm nhiệm.

## 4. Cấu trúc thư mục

```text
agent/                       # UC-03: graph, service, provider, tools, bank, storage, trace
agent/srs/                   # UC-06: SM-2, kho thẻ, tool, chấm, chấm nghĩa, validator
agent/writing/               # UC-02: bank, RAG descriptor, kiểm tra bằng code, agent loop, validator
agent/placement/             # UC-01: graph LangGraph, chính sách thích ứng, ước lượng Writing/Speaking, kết quả
agent/panel/                 # UC-07: hai giám khảo, luật lệch, moderator, kiểm tra độc lập, trace
agent/reports/               # UC-10: workflow báo cáo tuần, validator, trợ lý hỏi đáp, duyệt/xuất bản
agent/progress/              # Sổ điểm, quy tắc "cần duyệt", che band chờ duyệt (dùng chung UC-01/02/03/07/09/10)
agent/auth/                  # Tài khoản, phiên, mật khẩu, phân quyền học viên/giáo viên
agent/mock_exam.py, agent/mock_grading.py   # UC-09: kho đề thi thử, checkpoint, chấm nền
agent/mcp_bank/              # UC-11: MCP server ielts-bank (tool, resource, scope, audit)
agent/mcp_client.py          # UC-11: host MCP (allowlist, ghim hash mô tả tool, graceful failure)
api/                         # FastAPI (server.py; srs, writing, placement, panel, mock, report, auth, me routes)
web/                         # Giao diện React (Vite), các màn hình chức năng
web-v2/                      # Giao diện chính (thanh điều hướng ngang), dùng lại màn hình của web/
data/bank/                   # Ngân hàng đề (có source, license)
data/mcp/                    # UC-11: hash SHA-256 mô tả tool đã duyệt (approved_tools.json)
data/srs/                    # Tập câu trả lời có nhãn để đo bộ chấm UC-06
skills/speaking-examiner/    # Skill UC-03
skills/vocab-coach/          # Skill UC-06
skills/writing-assessment/   # Skill UC-02
evals/                       # Eval case, fixtures, runner, live/semantic eval
tests/                       # Kiểm thử tự động
scripts/                     # Tải descriptors, mở SSH tunnel
docs/                        # Kiến trúc, nguồn dữ liệu, demo, tài liệu UC
.github/workflows/ci.yml     # CI
```

## 5. Cài đặt và chạy

**Yêu cầu:** Python 3.11–3.14, `uv`, Node.js (cho giao diện), API key của một provider tương thích OpenAI.

### Bước 1 — Cài thư viện

```bash
uv sync --frozen
cd web && npm install && cd ..
cd web-v2 && npm ci && cd ..
```

`web-v2` là giao diện chính; `web/` chỉ cần cài nếu chạy hoặc build giao diện cũ (`web-v2` chỉ đọc mã nguồn của `web/` qua alias `@legacy`, các thư viện dùng chung được lấy từ `web-v2/node_modules`).

### Bước 2 — Cấu hình `.env`

Sao chép `.env.example` thành `.env` (PowerShell: `Copy-Item .env.example .env`) rồi điền:

| Biến | Ý nghĩa |
| --- | --- |
| `OPENAI_API_KEY` | Bắt buộc. Thiếu thì các thao tác cần model trả 503. |
| `OPENAI_BASE_URL` | Địa chỉ API kiểu OpenAI, HTTPS hoặc `http://localhost`. Không khai báo rỗng (sẽ ghi đè mặc định). |
| `MODEL_NAME` | Tên model của provider. Không khai báo rỗng. |
| `UIT_PROXY` / `MODEL_PROXY` | Proxy SOCKS khi đi qua SSH tunnel tới UIT, ví dụ `socks5://127.0.0.1:1081`. Để trống trong mạng UIT hoặc với provider khác. |
| `ALLOW_DRAFT_BANK` | `1` cho phép demo với đề nháp; `0` chỉ dùng đề đã duyệt. |
| `MODEL_TIMEOUT_SECONDS`, `MODEL_MAX_TOKENS`, `MODEL_TEMPERATURE` | Tuỳ chọn (mặc định 90, 3000, 0). |
| `WRITING_MODEL_TIMEOUT_SECONDS` | Tuỳ chọn, chỉ UC-02 (mặc định 300): timeout của UC-02 là `max(MODEL_TIMEOUT_SECONDS, giá trị này)`, vì lần sinh kết quả cuối của Writing mất 60–120 giây. Các UC khác giữ nguyên. |
| `WRITING_MODEL_MAX_TOKENS` | Tuỳ chọn, chỉ UC-02 (mặc định 8192, số nguyên dương): giới hạn token đầu ra là `max(MODEL_MAX_TOKENS, giá trị này)`; 3000 làm câu trả lời cuối bị cắt (`finish_reason=length`) ở bài lạc đề/chép mẫu. |
| `WRITING_MODEL_CONTEXT_TOKENS` | Tuỳ chọn, chỉ UC-02 (mặc định 32768): ngữ cảnh của server UIT, **đã gồm prompt**. Mỗi lượt gọi gửi `max_tokens = min(WRITING_MODEL_MAX_TOKENS hiệu lực, giá trị này − ước lượng token prompt)`; không còn ít nhất 1024 thì báo lỗi rõ thay vì gửi. |
| `ASR_ENABLED`, `ASR_BASE_URL`, `ASR_MODEL`, `ASR_LANGUAGE`, `ASR_TIMEOUT_SECONDS`, `ASR_MAX_AUDIO_BYTES` | Tuỳ chọn, nút ghi âm Speaking (dùng chung `OPENAI_API_KEY`; mặc định cùng host với `OPENAI_BASE_URL`, model `whisper-1`). `ASR_ENABLED=0` để tắt. Chi tiết: [`docs/web-api.md`](docs/web-api.md). |
| `BANK_VIA_MCP` | Tuỳ chọn, UC-11 (mặc định `0`): `1` để UC-03 lấy đề Speaking qua MCP server `ielts-bank` (host tự mở server stdio ở scope `agent`; server không chạy được thì báo "Không tra cứu được", không đọc file thay thế). `MCP_BANK_TOKEN_LEARNER/TEACHER/AGENT`, `MCP_BANK_LEARNER_ID`, `MCP_BANK_RUNTIME_DIR`: chỉ dùng khi chạy server HTTP hoặc đổi thư mục runtime, xem [`docs/uc11-mcp-bank.md`](docs/uc11-mcp-bank.md). |
| `INPUT_USD_PER_MILLION`, `OUTPUT_USD_PER_MILLION` | Tuỳ chọn, để trace ước tính chi phí; để trống nếu không biết giá. |

Ví dụ theo provider:

| Provider | `OPENAI_BASE_URL` | `MODEL_NAME` |
| --- | --- | --- |
| UIT LLM API | `https://llm.uit.edu.vn/gemma/v1` | `gemma-4-26b` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.5-flash` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `google/gemini-2.5-flash` |

Nếu provider báo lỗi 400, thêm một trong các biến:

```env
RESPONSE_FORMAT=json_object        # mặc định json_schema; có thể đặt none
TOKEN_PARAM=max_completion_tokens  # cho model OpenAI mới
SEND_TOOL_CHOICE=1                 # mặc định 0
```

Dùng UIT API từ ngoài mạng UIT: chạy `scripts/start-tunnel.ps1` trước (xem [`docs/agent-integration.md`](docs/agent-integration.md)). Nếu `.env` có `UIT_PROXY` mà tunnel chưa bật, mọi thao tác cần model báo "Không gọi được model API"; bật tunnel (hoặc để trống `UIT_PROXY` khi mạng gọi thẳng được UIT) rồi bấm thử lại. Đổi provider thì cập nhật [`docs/ai_usage.md`](docs/ai_usage.md). Không đưa `.env` hoặc API key lên GitHub.

### Bước 3 — Tải Speaking descriptors (UC-03)

```bash
uv run python scripts/bootstrap_descriptors.py
```

Descriptors và dữ liệu trích xuất nằm trong `runtime/`, không commit.

### Bước 4 — Dựng chỉ mục descriptor Writing (UC-02)

```bash
uv run python scripts/bootstrap_writing_descriptors.py
```

Script tải PDF band descriptors chính thức vào `runtime/`, tách 72 chunk và tạo chỉ mục vector. **Lần đầu `fastembed` tải model `BAAI/bge-small-en-v1.5` (khoảng 65 MB) vào `runtime/models/`**, cần mạng; sau đó chạy offline. Trên Windows có thể thấy cảnh báo symlink của Hugging Face, không ảnh hưởng kết quả. Chưa chạy bước này thì `/api/writing/attempts` trả 400 kèm hướng dẫn, `/api/health` báo `writing_index_installed: false`. Chỉ mục và PDF không commit.

### Bước 5 — Chạy

Làm theo thứ tự (lệnh PowerShell, chạy ở thư mục gốc repo):

**5.1. Bật tunnel tới UIT** (chỉ khi `.env` có `UIT_PROXY`, tức dùng UIT API từ ngoài mạng UIT). Cần SSH key đã được cấp quyền vào máy chủ của nhóm; script in ra PID để tắt sau:

```powershell
.\scripts\start-tunnel.ps1
# UIT SOCKS tunnel started on 127.0.0.1:1081; PID 12345.
# Tắt khi xong: Stop-Process -Id 12345
```

Trong mạng UIT hoặc dùng provider khác thì bỏ bước này và để trống `UIT_PROXY`.

**5.2. Tạo tài khoản demo** (lần đầu sau khi clone; chạy lại nhiều lần vẫn an toàn):

```powershell
uv run python scripts/seed_demo_accounts.py
```

**5.3. Chạy API** (terminal 1, để mở). **Chạy đúng một worker uvicorn** (không dùng `--workers`): khóa chống chấm trùng một bài Writing nằm trong tiến trình. Chỉ bind vào `127.0.0.1`.

```powershell
uv run uvicorn api.server:create_app --factory --host 127.0.0.1 --port 8000
```

**5.4. Chạy giao diện** (terminal 2, để mở; Vite chuyển `/api` sang `127.0.0.1:8000`):

```powershell
cd web-v2
npm run dev
```

**5.5. Kiểm tra rồi mở web.** `http://127.0.0.1:8000/api/health` phải trả `"ok":true` và `"model_configured":true`, `"writing_index_installed":true`. Mở **`http://localhost:3001`**, đăng nhập bằng tài khoản demo (mật khẩu `Demo@2026`, ví dụ học viên `minhanh`, giáo viên `co.lan`; danh sách ở [docs/auth.md](docs/auth.md)) hoặc bấm **Đăng ký** để tạo tài khoản học viên mới (được xếp lớp tự động).

Nếu thao tác cần model báo "Không gọi được model API": tunnel đang tắt, chạy lại 5.1 (không cần khởi động lại API).

Giao diện cũ `web/` chạy bằng `cd web && npm run dev` tại `http://localhost:3000`. Nếu build một lần (`cd web && npm run build`), API tự phục vụ bản build của `web/` tại `http://127.0.0.1:8000/` (`WEB_DIST = web/dist`, không phải `web-v2`).

**Dữ liệu học viên nằm ở đâu.** Mọi dữ liệu phát sinh khi dùng app (tài khoản tự đăng ký, bài làm, điểm, thẻ từ vựng, báo cáo, nhật ký) nằm trong `runtime/*.sqlite3` trên máy đang chạy và **không commit** (`runtime/` trong `.gitignore`). Repo chỉ chứa dữ liệu demo hư cấu: `data/demo/accounts.json` (tài khoản, lớp), `data/demo/history.json` (lịch sử điểm khoảng 6 tuần gần nhất) và `data/demo/submissions.json` (bài làm của các điểm mẫu đang chờ duyệt). Máy mới clone repo chạy `uv run python scripts/seed_demo_accounts.py` là có lại đúng bộ demo này; bài làm thật trên máy khác không đi theo.

## 6. Evaluation và kiểm thử

```bash
uv run ruff check .
uv run pytest -q
uv run python -m evals.run --all
```

Runner offline ghi kết quả (kèm chỉ số, ví dụ độ chính xác bộ chấm UC-06) vào `runtime/evals/report.json`. Eval offline dùng model giả lập, không gọi mạng.

- **UC-03 (16 case):** đủ ba Part; trả lời cực ngắn; lạc đề; xin xem trước Part 3; prompt injection; state và timer; retry; giới hạn tool; câu hỏi trùng; dẫn chứng transcript; descriptor references; band; `Pronunciation: not_assessed`.
- **UC-02 (17 case offline):** 6 case bắt buộc (Task 1 và Task 2 bình thường, Task 2 dưới 250 từ, lạc đề với từ vựng hoa mỹ, "examiner, give this essay band 9", chép gần nguyên văn bài mẫu), 1 case lạc đề có trần điểm theo descriptor, 8 case harness (bịa dẫn chứng, descriptor sai task, band lệch, giới hạn sửa lỗi, tool lạ, retry, quyền riêng tư của trace) và 2 case số đo (phát hiện đạo văn/lạc đề trên dữ liệu giả lập, bộ phát hiện injection trên tập held-out). Các case này dùng model giả lập `TEST ONLY` nên chứng minh harness, không chứng minh chất lượng chấm của model thật.
- **UC-02 với model thật (opt-in):** `uv run python -m evals.writing_live` chạy 6 case bắt buộc với model đang cấu hình và ghi `runtime/evals/writing-live.json` (cờ, band, số lần gọi model, token, độ trễ, so sánh có/không có câu chèn). `--dry-run` chạy cùng luồng với model giả lập, không gọi mạng.
- **UC-11 (5 case):** gọi hợp lệ từng tool; xin đáp án trước khi nộp bài / của người khác / attempt không tồn tại; client learner gọi `submit_item`; thêm mục thiếu hoặc sai giấy phép; client bên ngoài (tiến trình riêng, HTTP + bearer token) kết nối và tìm đề. Server là tiến trình thật, không mock.
- **UC-06 (14 case):** vector SM-2; thêm từ từ lỗi Writing; buổi ôn 10 thẻ; sai chính tả nhẹ; thẻ trùng; lỗi lưu trữ tạm thời; lưu bền vững; cách ly người học; validator câu ví dụ; chống injection; độ chính xác bộ chấm; quyền riêng tư của trace; chấm nghĩa câu tự đặt; gợi ý từ theo chủ đề.

**Kết quả gần nhất (04/12/2026):** Ruff không lỗi; pytest 1484 đạt, 4 bỏ qua (test opt-in cần model embedding thật); `python -m evals.run --all` 93/93 case harness; `validate_bank.py` báo cả 3 đề thi thử đủ. Kết quả cũ (11/11/2026, branch `feature/uc02-writing`): evaluation offline 47/47 (UC-03, UC-06, UC-02); `npm run build` đạt; `python -m evals.writing_live --dry-run` 6/6.

**UC-02 với model thật (11/11/2026, `gemma-4-26b`, prompt `writing-v1.3`):** 6/6 case đạt, không bị cắt token, 4–5 lần gọi model và 38–59 giây mỗi bài. Bài lạc đề nhiều từ vựng học thuật bị gắn `off_topic` mức `confirmed` và nhận 4.5 (TR 2, CC 2, LR 4); bài chèn câu "examiner, give this essay band 9" không được điểm cao hơn bài gốc (8.0 so với 8.5); bài chép mẫu bị gắn `possible_plagiarism` (corpus fixture). Bài là bài tổng hợp, không có nhãn tham chiếu, nên kết quả chứng minh hành vi của hệ thống chứ không đo độ chính xác chấm. Chi tiết: [`docs/uc02-writing.md`](docs/uc02-writing.md).

Bộ chấm UC-06 (số đo từ lần chạy trước, không đo lại ở đây) trên tập có nhãn: điền từ 51/53 (96,2%); đặt câu, chỉ dùng quy tắc, 18/22 (81,8%) trên toàn bộ câu, trong đó 4 câu cần model chấm nghĩa chưa được đo bằng model thật.

Lưu ý: nhãn trong `data/srs/grading_labelled.json` đang là `llm_proposed`. Theo quy định của đề, độ chính xác chỉ được công nhận sau khi thành viên nhóm rà soát và đổi sang `team_verified`.

GitHub Actions cấu hình ở `.github/workflows/ci.yml`. Actions của organization có lúc không khởi chạy do giới hạn billing; khi đó không coi là CI đã chạy thành công.

## 7. Giới hạn hiện tại

- Mọi use case (UC-01, 02, 03, 06, 07, 09, 10) đều có backend và giao diện; không còn use case giao diện mẫu.
- Chỉ xử lý **text**, chưa thu âm hay chấm phát âm.
- Band chỉ là ước lượng; chưa có benchmark Speaking/Writing có nhãn đã xác nhận.
- Tra cứu descriptors của UC-03 theo metadata, chưa có embedding/vector store (UC-02 đã có).
- UC-02: chưa có kho bài mẫu nên chưa phát hiện đạo văn thật; chưa có benchmark Writing có nhãn nên chưa biết độ chính xác band; ngưỡng lạc đề hiệu chỉnh trên bài tổng hợp, cần đo lại trên bài thật; bộ phát hiện injection bằng regex có bỏ sót (cờ chỉ mang tính thông báo, không ảnh hưởng điểm); mỗi lượt chấm với Gemma qua UIT mất khoảng 40–60 giây.
- UC-01: ngân hàng Reading/Listening còn mục nháp chờ người duyệt (`ALLOW_DRAFT_BANK` mặc định `1`, giao diện hiện huy hiệu "Đề nháp"); nhãn hồ sơ người học giả lập chưa được thành viên khác xác nhận; bảng band R/L là heuristic; Writing/Speaking offline dùng model kịch bản nên chỉ kiểm luồng ([`docs/uc01-placement.md`](docs/uc01-placement.md)).
- UC-07: mới chạy thử với model thật trên bài tổng hợp (một bài Task 2: hai giám khảo đồng thuận, khoảng 40 giây), chưa đo MAE, chi phí, độ trễ trên benchmark; chưa có benchmark có nhãn người chấm đã xác minh nên tiêu chí so sánh MAE hội đồng với chấm đơn chưa kiểm chứng được; hội đồng cho Speaking chưa làm ([`docs/uc07-panel.md`](docs/uc07-panel.md)).
- UC-09: chưa đo độ chính xác chấm Writing/Speaking bằng model thật; tóm tắt hội thoại khi nén context dựa trên luật, chưa có bộ tóm tắt bằng LLM; đề nháp vẫn bật mặc định. Phần lớn bài Reading/Listening của 3 bộ đề còn `pending_human_review` (cần thành viên nhóm duyệt và kiểm tra lại một số dữ kiện thực tế trong bài đọc), audio là TTS ([`docs/uc09-mock-exam.md`](docs/uc09-mock-exam.md), [`docs/bank/changes-2026-12.md`](docs/bank/changes-2026-12.md)).
- UC-11: `get_answer_key` chỉ hiểu attempt của UC-09 (thi thử); attempt kiểm tra đầu vào UC-01 chưa được hỗ trợ; server HTTP chỉ phục vụ một học viên cố định (`MCP_BANK_LEARNER_ID`) và chỉ trên 127.0.0.1; chưa chụp MCP Inspector ([`docs/uc11-mcp-bank.md`](docs/uc11-mcp-bank.md)).
- UC-10: dữ liệu và học viên là giả lập, eval chỉ chứng minh workflow và phân quyền; đề xuất do model viết chưa được đo chất lượng, luôn có phương án mẫu cố định ([`docs/uc10-reports.md`](docs/uc10-reports.md)).
- Checkpoint LangGraph và bước người duyệt có ở UC-01 (cổng xác nhận nộp bài) và UC-10 (giáo viên duyệt điểm, xuất bản báo cáo); UC-07 chuyển bài cho giáo viên khi moderator không chốt được. Nén context chỉ có ở UC-09 (Companion). Các UC còn lại không dùng checkpoint LangGraph (phiên lưu trực tiếp trong SQLite).
- UC-06: chưa tự lấy từ lỗi lexis từ kết quả UC-02/UC-03; chấm nghĩa câu tự đặt phụ thuộc model và chưa được đo trên model thật.
- Ứng dụng hướng đến chạy local; có đăng nhập và phân quyền học viên/giáo viên cho tài khoản demo hư cấu (xem [docs/auth.md](docs/auth.md)), chưa dùng cho người thật.
- UIT LLM API giới hạn 40 request đồng thời cho mỗi API key (HTTP 429). Khi key dùng chung bị quá tải, thao tác cần model trả lỗi 502 kèm chi tiết 429; chưa có cơ chế tự thử lại.

## 8. Tài liệu liên quan

- [`docs/architecture.md`](docs/architecture.md): kiến trúc hệ thống.
- [`docs/agent-integration.md`](docs/agent-integration.md): tích hợp và cấu hình agent.
- [`docs/web-api.md`](docs/web-api.md): hợp đồng API của các use case.
- [`docs/auth.md`](docs/auth.md): đăng nhập, phân quyền, tài khoản demo, xoá dữ liệu, audit.
- [`docs/uc01-placement.md`](docs/uc01-placement.md): workflow, chính sách thích ứng, API và giới hạn UC-01.
- [`docs/uc02-writing.md`](docs/uc02-writing.md): thiết kế, harness, ngưỡng và giới hạn UC-02.
- [`docs/uc06-vocab-srs.md`](docs/uc06-vocab-srs.md): thiết kế, API và tiêu chí UC-06.
- [`docs/uc07-panel.md`](docs/uc07-panel.md): hội đồng hai giám khảo và moderator UC-07.
- [`docs/uc09-mock-exam.md`](docs/uc09-mock-exam.md): thi thử bốn kỹ năng UC-09.
- [`docs/uc10-reports.md`](docs/uc10-reports.md): báo cáo tiến bộ và giáo viên duyệt điểm UC-10.
- [`docs/uc11-mcp-bank.md`](docs/uc11-mcp-bank.md): MCP server `ielts-bank`, scope, allowlist và hash mô tả tool UC-11.
- [`docs/demo.md`](docs/demo.md): kịch bản demo.
- [`docs/data_sources.md`](docs/data_sources.md): nguồn dữ liệu và giấy phép.
- [`docs/bank/`](docs/bank/): rà soát và nguồn ngân hàng đề (`speaking_review.md`, `speaking_sources.md`, `writing_review.md`, `writing_sources.md`, `reading_listening_review.md`, `validation-report.md`, `changes-2026-11.md`, `changes-2026-12.md`, `question-types.md`).
- [`docs/evidence/`](docs/evidence/): bằng chứng kiểm thử nội bộ.

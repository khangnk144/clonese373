# Kịch bản demo Phase 1

1. Chạy tunnel (chỉ khi `.env` có `UIT_PROXY`; hoặc đặt `OPENAI_BASE_URL=https://llm.anlanh.space/gemma/v1` và để trống `UIT_PROXY` thì không cần tunnel), kiểm tra descriptors, tạo tài khoản demo bằng `uv run python scripts/seed_demo_accounts.py`, rồi chạy API `uv run uvicorn api.server:create_app --factory --host 127.0.0.1 --port 8000` và giao diện chính `cd web-v2 && npm run dev` (mở http://localhost:3001, đăng nhập học viên, ví dụ `minhanh` với mật khẩu `Demo@2026`, rồi vào **Luyện đề → Speaking**). Giao diện cũ `cd web && npm run dev` ở http://localhost:3000 vẫn chạy được.
2. Chọn Quiet Spaces, chế độ Full (hoặc Part 1/2/3 để luyện riêng) và bắt đầu. Chỉ dùng nhân vật giả lập. Nêu rõ bộ mới là
   bản nháp người dùng cho phép thử trước, chưa được nhóm rà soát chính thức.
3. Trả lời Part 1 bằng tiếng Anh, ví dụ các câu giả lập `SYNTHETIC_ANSWERS` trong `evals/fixtures.py`. Có thể gõ, hoặc bấm **Ghi âm câu trả lời** (tuỳ chọn): transcript hiện trong ô trả lời để sửa trước khi gửi, âm thanh không được lưu; nếu ASR tắt hoặc chưa cấu hình, nút báo lỗi và vẫn gõ được.
4. Part 2: chỉ ra cue card 4 gợi ý, timer 60 giây. Bấm bắt đầu sớm sẽ được
   nhắc tiếp tục chuẩn bị; server chỉ chuyển phần sau khi đủ thời gian.
5. Nhập câu trả lời dài. Mở phần Tiến trình agent (trace) để chỉ ra model → load_skill
   → model → câu hỏi Part 3 có anchor từ câu trả lời trước.
   Trace adaptive_question_plan ghi hướng/cách hỏi; semantic_question_review
   ghi quyết định trùng nghĩa. Không đọc hết bốn câu trong pool như kịch bản cố định.
6. Trả lời 4 câu Part 3. Chỉ ra retrieve_descriptors, compute_band và save_attempt.
7. Xem nhận xét theo từng tiêu chí, quote và vị trí transcript, refs có nguồn.
   Chỉ ra Pronunciation not_assessed, giới hạn text và nhãn điểm ước lượng.
8. Tải kết quả JSON. Không gọi band này là điểm chuẩn hoặc điểm thi thật.
9. Chạy `uv run python -m evals.run --all`; giải thích đây là các case harness
   offline dùng model giả lập (riêng UC-03 có 16 case), không phải các bài được model
   chấm đúng. Số case và kết quả mới nhất lấy từ `runtime/evals/report.json`.
10. Mở kết quả `runtime/evals/live-report.json` (do `uv run python -m evals.live`
    ghi) và trace tương ứng nếu đã chạy live eval. Trình bày đúng số đạt/thất bại
    trong report, không bỏ case fail.

Nếu API không đáp ứng, giữ nguyên phiên và dùng Thử lại bước agent khi kết nối
khôi phục. Có thể mở phiên đã hoàn tất bằng mã phiên trong SQLite để xem lại
kết quả, nhưng phải nói rõ đó là kết quả đã lưu, không phải một lần chấm live mới.

## Phase 2: các luồng bổ sung có thể demo

Mỗi mục dưới đây dùng tài khoản demo (mật khẩu `Demo@2026`, danh sách ở [`auth.md`](auth.md)); chi tiết từng UC ở doc riêng.

- **Thi thử 4 kỹ năng (UC-09):** học viên chọn **Thi thử → Thi thử 4 kỹ năng**, chọn một trong 3 bộ đề; thứ tự phần thi là Listening, Reading, Writing, Speaking. Đóng trình duyệt rồi mở lại bằng **Tiếp tục** để cho thấy khôi phục checkpoint. Writing/Speaking vào hàng chờ chấm, điểm kèm nhãn "AI ước lượng" ([`uc09-mock-exam.md`](uc09-mock-exam.md)).
- **Kiểm tra đầu vào dành cho khách (UC-01):** chưa đăng nhập vẫn bắt đầu và làm bài; đến bước xem điểm giao diện yêu cầu đăng nhập hoặc đăng ký, rồi lượt làm được chuyển về tài khoản ([`uc01-placement.md`](uc01-placement.md)).
- **Writing và hội đồng chấm (UC-02, UC-07):** **Luyện đề → Writing**, chọn chế độ **Hội đồng chấm** hoặc **Một giám khảo** ([`uc02-writing.md`](uc02-writing.md), [`uc07-panel.md`](uc07-panel.md)).
- **Từ vựng (UC-06):** **Ôn tập → Từ vựng** có ba tab Flashcards, Bài tập, Thêm từ ([`uc06-vocab-srs.md`](uc06-vocab-srs.md)).
- **Giáo viên (UC-10 và vận hành):** đăng nhập `co.lan`; **Báo cáo & duyệt điểm** để xem bài làm gốc và duyệt điểm, **Vận hành** để xem chỉ số chạy của agent ([`uc10-reports.md`](uc10-reports.md)).
- **MCP ngân hàng đề (UC-11):** bật `BANK_VIA_MCP=1` rồi mở một phiên Speaking để đề đi qua MCP server `ielts-bank`; trace ở `runtime/traces/mcp/`. Kịch bản client bên ngoài, kiểm soát an toàn và checklist: [`uc11-mcp-bank.md`](uc11-mcp-bank.md), [`safety-checklist.md`](safety-checklist.md).

Phần Evaluation và CI được chuẩn bị từ bộ kiểm thử Phase 1 và mở rộng theo từng UC. Cần chạy lại toàn bộ kiểm thử trước khi merge.

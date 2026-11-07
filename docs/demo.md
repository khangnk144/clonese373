# Kịch bản demo Phase 1

1. Chạy tunnel, kiểm tra descriptors, rồi chạy API `uv run uvicorn api.server:create_app --factory --host 127.0.0.1 --port 8000` và giao diện `cd web && npm run dev` (mở http://localhost:3000).
2. Chọn Quiet Spaces, chế độ Full (hoặc Part 1/2/3 để luyện riêng) và bắt đầu. Chỉ dùng nhân vật giả lập. Nêu rõ bộ mới là
   bản nháp người dùng cho phép thử trước, chưa được nhóm rà soát chính thức.
3. Trả lời Part 1 bằng tiếng Anh, ví dụ các câu trong `scripts/smoke_live.py`.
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
9. Chạy `uv run python -m evals.run --all`; giải thích đây là 16 case harness
   offline, không phải 16 bài được model chấm đúng.
10. Mở kết quả `runtime/evals/live-report.json` và trace tương ứng nếu đã chạy
    live eval. Trình bày đúng số đạt/thất bại trong report, không bỏ case fail.

Nếu API không đáp ứng, giữ nguyên phiên và dùng Thử lại bước agent khi kết nối
khôi phục. Có thể mở phiên đã hoàn tất bằng mã phiên trong SQLite để xem lại
kết quả, nhưng phải nói rõ đó là kết quả đã lưu, không phải một lần chấm live mới.

Phần Evaluation và CI được chuẩn bị từ bộ kiểm thử Phase 1. Cần tích hợp Agent và chạy lại toàn bộ kiểm thử trước khi merge.

# Benchmark Speaking (10 transcript role-play) — chờ giáo viên chấm

## Đây là gì
`transcripts.json` có 10 transcript do nhóm đóng vai (người nói hoàn toàn hư cấu, không có dữ liệu cá nhân), soạn
nháp với LLM hỗ trợ (`author: nhom-38 — LLM-assisted draft, pending team review`), theo đúng luồng Part 1 → Part 2
→ Part 3 và dùng câu hỏi/cue card của `data/bank/speaking.json` (`bank_item_id`). Mỗi transcript có 9 lượt.

`intended_level` (4.0, 4.5, 5.0, 5.5, 6.0, 6.0, 6.5, 7.0, 7.5, 8.0) là **mục tiêu thiết kế khi soạn lời thoại,
KHÔNG phải điểm tham chiếu**. `spk-rp-01` cố ý có câu trả lời rất ngắn. Các trường chấm: `teacher_scores = null`,
`label_status = "awaiting_teacher"`, `rater = null`, `rated_at = null`.

## Giáo viên cần làm
1. Chấm 3 tiêu chí text (Fluency & Coherence, Lexical Resource, Grammatical Range & Accuracy; Pronunciation
   không đánh giá ở chế độ text) và overall (bội số 0.5) vào `teacher_scoring_template.csv`, kèm tên, chứng chỉ, ngày.
2. Nhóm chuyển kết quả vào `transcripts.json`: `teacher_scores`
   `{"fluency_coherence","lexical_resource","grammatical_range_accuracy","pronunciation": null,"overall"}`,
   `rater {"name","credential","rated_at"}`, `label_status = "teacher_verified"`. Không tự điền thay giáo viên.
3. Chạy `python -m evals.benchmark_speaking [predictions.json]` (predictions: `transcript_id -> {"overall"}`).
   Khi chưa đủ 10 transcript hợp lệ, kết quả là `metrics = null`; khi đủ, báo tỷ lệ lệch ≤ ±1.0 (kèm ±0.5 và MAE).

## Giấy phép
Nội dung nhóm tự soạn, dự kiến CC BY 4.0 (`license`). Cần thành viên nhóm đọc duyệt trước khi coi là bank đã xác nhận.

# Benchmark Writing (30 bài) — CHƯA được tính vào độ chính xác

## Đây là gì
`records.json` có 30 bài (14 Task 1, 16 Task 2; id `kaggle_001..030`) với một điểm `ground_truth.Overall`.
Bốn điểm tiêu chí (`Task_Response`, `Coherence_Cohesion`, `Lexical_Resource`,
`Grammatical_Range_Accuracy`) là `null` — **không ai được tự điền** (kể cả LLM).
Phân bố Overall: 4.5 (1), 5.0 (2), 5.5 (3), 6.0 (4), 6.5 (9), 7.0 (5), 7.5 (2), 8.0 (3), 9.0 (1).
Đề cần dải 4.0–8.0: thiếu mức 4.0 và có một bài 9.0 (`kaggle_021`).
`task_type` do nhóm suy ra từ đề bài (từ khóa biểu đồ/bảng/quy trình), không phải nhãn gốc.

## Nguồn
Nhiều khả năng là Kaggle "IELTS Writing Scored Essays Dataset" (Ibrahim Mazlum, 2023):
<https://www.kaggle.com/datasets/mazlumi/ielts-writing-scored-essays-dataset> (có bản sao trên Hugging Face
`nlpatunt/D_Ielts_Writing_Dataset`, ghi rõ nguồn gốc là Kaggle). Việc nhận diện dựa trên tên cột và nội dung,
chưa đối chiếu từng dòng. Trang Kaggle và trang Hugging Face **không nêu giấy phép, không nêu ai chấm và chấm
như thế nào** (cột nhận xét giám khảo gần như trống).

## Vì sao chưa được tính
Quy định 1.5.3: điểm chuẩn chỉ hợp lệ khi do giáo viên/người có chứng chỉ IELTS chấm (ghi tên + ngày), hoặc
bài mẫu công khai có band của giám khảo kèm link. Bộ này không đáp ứng, nên mọi record đặt
`label_status = "external_unverified"`. `evals/benchmark_writing.py` chỉ đếm record có
`teacher_verified` (kèm `rater.name` và `rater.rated_at`) hoặc `public_examiner` (kèm `label_url`); hiện
`eligible = 0` và `metrics = null`. Điểm Overall có sẵn **không** được dùng để báo cáo MAE/QWK.

## Giáo viên cần làm
1. Mở `teacher_scoring_template.csv`, chấm từng bài theo band descriptors (TR/TA, CC, LR, GRA, overall; bội số
   0.5), ghi `rater_name`, `rater_credential`, `rated_at`, ghi chú.
2. Nhóm nhập kết quả vào `records.json`: `ground_truth` (4 tiêu chí + Overall), `rater`
   `{"name", "credential", "rated_at"}`, `label_status = "teacher_verified"`. Không sửa nhãn thay giáo viên.
3. Cần ≥ 10 bài hợp lệ để có chỉ số; để đủ yêu cầu đề bài cần ≥ 30 bài, cả hai Task, band 4.0–8.0 (có thể bổ
   sung bài do nhóm/tình nguyện viên viết kèm phiếu đồng ý, hoặc bài mẫu công khai có band và link).
4. Chạy `python -m evals.benchmark_writing [predictions.json]` (predictions: `essay_id -> {Overall, ...}`).

## Rủi ro phân phối lại / giấy phép
Giấy phép của bộ Kaggle chưa rõ và nguồn gốc bài viết (có thể từ trang mẫu/nhà trường) không được nêu. Nếu repo
công khai thì việc giữ nguyên văn 30 bài có rủi ro vi phạm bản quyền. Trước khi công khai: xác nhận giấy phép,
hoặc thay bằng bài nhóm tự viết, hoặc chỉ giữ id + link và tải về lúc cài đặt. Ngoài ra bài của người thi thật có
thể chứa thông tin cá nhân; cần rà soát (quy định 1.5.4).

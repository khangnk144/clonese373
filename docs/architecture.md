# Kiến trúc Phase 1

```mermaid
flowchart TD
    UI[React web/] --> API[FastAPI api/] --> S[SpeakingService]
    S --> DB[(SQLite session state)]
    S --> G[LangGraph model node]
    G --> V{Validate JSON action}
    V -->|tool_call| T[Allowlisted tool node]
    T -->|observation| G
    V -->|final| F[Validate evidence and references]
    F -->|invalid, at most 2 repairs| G
    F -->|valid| S
    G --> P[UIT Gemma HTTP adapter]
    P --> SSH[Optional SSH SOCKS]
    SSH --> UIT[llm.uit.edu.vn]
    T --> K[Speaking descriptor chunks]
    T --> SK[Speaking examiner skill]
    S --> LOG[Metadata JSONL trace]
    G --> LOG
    T --> LOG
```

Ứng dụng không coi model là nguồn tin cậy về state hay số học. Service kiểm
soát thứ tự Part 1/2/3, đủ 60 giây chuẩn bị, 9 câu trả lời và kết thúc. Model
chịu trách nhiệm chọn tool khi tạo câu hỏi/chấm bài, nội dung câu hỏi Part 3 và
nhận xét theo tiêu chí. Tool tính tổng bằng Decimal, làm tròn đến 0,5 gần nhất.

State `Session`: part, asked_questions, candidate_points (exact spans có turn_id),
elapsed_seconds, answers, preparation_started_at, pending_action, assessment,
flags, run_ids. Lưu state trước mọi network call. Retry chỉ thực hiện bước còn
thiếu, không ghi thêm câu trả lời. Đây là phục hồi phiên Speaking local, không
phải triển khai UC09 full mock test.

Bản v2 bắt buộc có bank_item snapshot và bank_version/hash; chỉ dùng bộ đề mới.
Mỗi lượt Part 3 lấy một discussion focus
và câu tham khảo của bank; response_support chọn cách gợi mở theo số từ (<=5,
6–34, >=35), không gán band sau từng lượt. Candidate points là các đoạn câu nguyên
văn có giới hạn, không phải bản tóm tắt ngữ nghĩa đã được xác minh.
Nhánh short_answer buộc câu hỏi không quá 28 từ gồm cả anchor.

Agent loop có tên node, giới hạn model calls và repair. Tool name và arguments
được kiểm tra bằng Pydantic. Model chỉ được đọc skill/descriptor và tính band,
không được tự ghi DB, chọn đường dẫn hay gọi shell. Service ghi DB sau validation.

Final assessment được kiểm tra ba tiêu chí không trùng, evidence có trong đúng
turn của người học, refs đã truy xuất và thuộc đúng tiêu chí Speaking, đã tính
band bằng tool. Code tạo vị trí ký tự trong transcript, band tổng, disclaimer và
Pronunciation `not_assessed`. Không lưu chain-of-thought của model.
Toàn bộ kết quả cuối được kiểm tra bằng SpeakingAssessment trước khi lưu/xuất.

## Giới hạn cần biết

- Đã có đăng nhập, vai trò learner/teacher và kiểm tra chủ sở hữu bài làm (xem `docs/auth.md`); tài khoản
  chỉ là demo hư cấu, chưa dùng cho người thật.
- Kiểm tra quote chứng minh nguồn trích, không tự chứng minh nhận xét/band đúng.
- Kiểm tra lặp dùng chuẩn hoá, SequenceMatcher, độ trùng token, rồi một model
  invocation riêng so sánh mục đích câu hỏi. Model reviewer có thể sai; không
  được suy ra đảm bảo 0 trùng nghĩa trên mọi đầu vào. Lượt reviewer cũng tính
  trong giới hạn 10 model calls/tác vụ.
- Regex injection là lớp phát hiện sơ bộ; system prompt và hạn chế tool là lớp
  bổ sung. Text pronunciation được khóa bởi code dù model bị tác động.
- Phiên có thể retry hữu hạn từng tác vụ; không tự retry vô hạn khi API lỗi.
- Không có band reference được con người xác nhận; chưa thể đánh giá grading accuracy.

## UC-02 Writing (thêm sau Phase 1)

```mermaid
flowchart TD
    UI[React web/] --> API[api/writing_routes.py] --> W[WritingService]
    W --> C[Kiểm tra bằng code: đếm từ, đạo văn, lạc đề, injection]
    W --> DB[(runtime/writing.sqlite3)]
    W --> G[LangGraph: model, tool, validate_final]
    G --> T[load_skill, retrieve_descriptors, compute_band]
    T --> VS[(SQLite vector store: 72 descriptor chunk)]
    VS --- E[fastembed bge-small, chạy cục bộ]
    G --> M[Model tương thích OpenAI]
    G --> F[assemble + WritingAssessment: offset, band, cờ]
    F --> W
    W --> LOG[Trace metadata JSONL]
```

Cùng nguyên tắc với Speaking: model chỉ viết nhận xét, chọn band nguyên và trích dẫn chứng; code đếm từ, gắn cờ, giới hạn band khi lạc đề (hai mức, có dẫn chứng descriptor), tính offset và band tổng, rồi kiểm tra toàn bộ bằng `WritingAssessment`. Bài làm là dữ liệu không tin cậy (đặt giữa marker `<<<CANDIDATE_ESSAY_START/END>>>`). Khác Speaking: descriptor được truy xuất bằng embedding cục bộ (RAG thật, lọc metadata rồi cosine), và mỗi bài có claim riêng trong tiến trình (chạy một worker). Chi tiết, ngưỡng và giới hạn: [`uc02-writing.md`](uc02-writing.md).

## UC-03: số đo theo phiên (mục 6.2)

`evals/speaking_metrics.py` (thuần code, không cần model) đo trên một tập phiên Speaking đã hoàn tất:

| Số đo | Cách tính | Mục tiêu |
| --- | --- | --- |
| `part3_anchor_rate` (AC2) | tỉ lệ phiên có ≥ 2 câu hỏi Part 3 do agent sinh mà `anchor_quote` nằm trong `candidate_points` của đúng lượt đó và nguyên văn trong câu trả lời | ≥ 0,80 |
| `duplicate_questions` (AC3) | số câu hỏi lặp một câu hỏi trước đó (`agent/duplicates.py`, cùng hàm graph dùng) | 0 |
| `evidence_valid_rate` | tỉ lệ trích dẫn bằng chứng mà offset tái tạo đúng nguyên văn trong transcript | 1,0 |
| `refs_valid_rate` (6.2) | tỉ lệ `descriptor_refs` là chunk Speaking đúng tiêu chí và (khi có trace) đã được truy xuất trong chính lượt chấm đó | 1,0 |

`evaluate_sessions(sessions, events_by_session=None)` dùng được cho phiên thật (đưa trace vào để kiểm tra truy xuất). Eval `uc03_session_metrics_offline` chạy 8 phiên với model giả lập (bài trả lời đủ, ngắn, lạc đề) và đưa các số đo vào `metrics` của báo cáo `runtime/evals/report.json`; vì model giả lập nên chỉ chứng minh dây nối và bộ kiểm tra, không phải chất lượng sinh câu hỏi của model thật (chạy `evaluate_sessions` trên phiên của lần chạy thật để có số đo thật).

**RAG descriptor của Speaking: giữ lọc metadata (tiêu chí ± 1 band, không embedding).** Lý do: đặc tả UC-03 cho phép RAG dựa trên metadata/quy tắc, chỉ có 36 chunk và mỗi lần truy xuất đã khóa theo `test_part = speaking`, tiêu chí và band cần xét, nên truy vấn ngữ nghĩa không thêm thông tin mà thêm phụ thuộc (fastembed + tải model). Nếu cần nâng cấp: dùng lại `agent/writing/vector_store.py` và `embedder.py` với bộ lọc metadata đó và giữ đường metadata làm dự phòng khi thiếu chỉ mục; chưa làm.

## Sổ điểm, che band và hook (UC-02/03/07)

Khi bài hoàn tất, route ghi một bản ghi vào `ProgressStore` (`agent/progress/hooks.py`): UC-02 `skill=writing, uc=uc02, task=task1|task2`; UC-03 `skill=speaking, uc=uc03, task=<mode>` (pronunciation `null`); UC-07 qua `PanelService(on_result=...)` với `uc=uc07`, `escalated=True` khi chuyển giáo viên (điểm tham khảo là trung bình tạm thời của hai giám khảo). Chủ lượt chấm lấy từ người gọi (`panel_request` + `owner_hook`). Lỗi ghi không làm hỏng request: ghi log và sự kiện trace `score_record_failed`. Không có đăng nhập và không truyền `progress_store` thì không ghi gì.

Người học **không bao giờ** nhận band của bản ghi `pending`/`rejected` qua các endpoint UC-02/03/07 (phản hồi, export, trace, events): `agent/progress/view_masking.py` thay band bằng `null` và thêm `band_review {band, band_source, label, band_hidden}` (nhãn: "Đang chờ giáo viên duyệt", ...). Giáo viên của lớp xem UC-07 không che. Chi tiết: [`auth.md`](auth.md), [`uc07-panel.md`](uc07-panel.md).

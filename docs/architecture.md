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

- Đây là app local không có tài khoản; mã phiên là khả năng truy cập dữ liệu demo.
  Không dùng cho người thật/multi-user trước khi bổ sung authentication và scope.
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


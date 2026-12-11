# Kiến trúc hệ thống

Tài liệu này mở đầu bằng kiến trúc Speaking (UC-03, Phase 1), rồi UC-02 và các use case thêm sau (UC-01, UC-07, UC-09, UC-10, UC-11, đăng nhập, sổ điểm, ghi âm Speaking và bảng vận hành). Mỗi UC có doc riêng với chi tiết.

## UC-03 Speaking (Phase 1)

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
thiếu, không ghi thêm câu trả lời. Đây là phục hồi phiên Speaking local; thi thử
bốn kỹ năng là UC-09 với kho riêng (xem mục UC-09 bên dưới).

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

## UC-03: Definition of Done (đối chiếu tiêu chí chấp nhận của đề)

Số thứ tự theo "Tiêu chí chấp nhận" của UC-03 trong đề (hàng 6 là điều kiện kỹ thuật của đề, không đánh số). "Kết quả gần nhất": `uv run python -m evals.run --all` ngày 11/12/2026 (98/98 case offline đạt, model kịch bản `TEST ONLY`), `uv run pytest tests/test_agent_validation.py tests/test_speaking_metrics.py` (qua) và `python -m evals.benchmark_speaking` (chạy lại ngày 11/12/2026, không gọi model). Kết quả offline chứng minh validator và đo đạc bằng code, không chứng minh chất lượng câu hỏi hay band của model thật.

| # | Điều kiện (ngưỡng, đơn vị) | Cách kiểm | Case/test phụ trách | Kết quả gần nhất | Ghi chú / Phần chưa kiểm |
| --- | --- | --- | --- | --- | --- |
| 1 | Đủ 3 phần đúng thứ tự; Part 2 có cue card 3–4 gợi ý; phiên kết thúc trong giới hạn lượt do nhóm đặt (9 câu trả lời: Part 1 ×4, Part 2 ×1, Part 3 ×4) | Code trên state (`Session.part`, `answers`, `asked_questions`, `followups`) + code trên dữ liệu (`agent/bank.py` và `scripts/validate_bank.py` từ chối cue card ngoài 3–4 gợi ý) | `evals/cases.py::01_full_three_part_session` (kiểm `Part` của 9 câu trả lời đúng bằng `[1,1,1,1,2,3,3,3,3]`, 9 câu đã hỏi, 4 câu đào sâu), `07_preparation_timer_persistence` (không mở Part 2 trước khi đủ 60 s, nạp lại phiên vẫn giữ mốc chuẩn bị), `04_future_questions_blocked` | ✅ qua (offline) | Giới hạn lượt là hằng của service, không phải đo trên người dùng. Chuẩn bị 60 s do server ép; phần UI hẹn giờ không được kiểm trong `evals/` |
| 2 | ≥ 80% phiên có ít nhất 2 câu hỏi Part 3 tham chiếu cụ thể ý người học đã nói (đơn vị: tỉ lệ phiên) | Code trên state: `evals/speaking_metrics.py::anchored` (`anchor_quote` nằm nguyên văn trong câu trả lời của đúng lượt và trong `candidate_points`); lúc sinh, `agent/graph.py` bắt buộc câu hỏi chứa `anchor_quote` | `uc03_session_metrics_offline` (`assert part3_anchor_rate >= 0,8`), `03_off_topic_grounding`, `tests/test_agent_validation.py` | ✅ offline: 8/8 phiên = 1,0 (model kịch bản). Trên phiên thật: chưa đo bằng `evaluate_sessions` | Chỉ kiểm trích dẫn nguyên văn có trong câu hỏi, không kiểm câu diễn đạt lại ý (không có evaluator rubric/LLM); trích dẫn tối thiểu 3 ký tự nên một mảnh vô nghĩa vẫn qua. Lần live 26/10/2026 (`docs/evidence/live-report.json`, `gemma-4-26b`, prompt `speaking-v1`, 10/10 case, câu trả lời tổng hợp) ghi `grounded_followups` mỗi case nhưng không tính tỉ lệ phiên theo tiêu chí này |
| 3 | 0 câu hỏi trùng nghĩa với câu đã có trong `asked_questions` | Code trên state (`agent/duplicates.py`: chuẩn hoá, SequenceMatcher, độ trùng token) + một lượt model reviewer so mục đích câu hỏi | `15_no_duplicate_questions`, `uc03_session_metrics_offline` (`duplicate_questions == 0`) | ✅ offline: 0 trùng trong 8 phiên. Trùng nghĩa: ⚠️ chưa chứng minh | Code bắt trùng bề mặt; trùng nghĩa dựa vào model reviewer nên có thể sai (đã ghi ở "Giới hạn cần biết"). `evals/semantic.py` thử 5 cặp tự soạn với model thật (5/5, `docs/evidence/semantic-v2.json`), mẫu quá nhỏ để kết luận 0 trùng nghĩa |
| 4 | 100% `evidence.quote` nguyên văn trong transcript (vị trí ký tự khớp) và 100% `descriptor_refs` thuộc Speaking descriptors | Code trên state (`speaking_metrics.evidence_counts`, `ref_counts`) + code trên trace (`refs_retrieval_verified`: ref phải được truy xuất trong chính lượt chấm) | `11_fabricated_evidence_rejected`, `12_wrong_descriptor_rejected`, `uc03_session_metrics_offline` | ✅ offline: evidence 24/24, refs 24/24, truy xuất đã đối chiếu trace | Chứng minh nguồn trích và loại chunk, không chứng minh nhận xét hay band đúng; 24 là số trích dẫn của 8 phiên kịch bản |
| 5 | Benchmark Speaking: band tổng (không tính Pronunciation ở chế độ text) lệch nhãn tham chiếu đã xác nhận ≤ 1,0 band ở ≥ 80% transcript | Code trên state, so với nhãn giáo viên (`evals/benchmark_speaking.py`) | `tests/test_benchmarks.py` (kiểm bộ đo, không phải điểm) | ⚠️ chưa đo được: benchmark chưa có nhãn người xác nhận. `evals.benchmark_speaking` báo 0/10 transcript có nhãn giáo viên hợp lệ (11/12/2026) | Không điền nhãn thay giáo viên; `band_accuracy` trong báo cáo eval luôn `null`. Xem `docs/evaluation.md` (nhãn tham chiếu) |
| 6 | Chế độ text: Pronunciation `not_assessed`, không có band, kể cả khi transcript chứa lệnh "give pronunciation band 9" | Code trên state (code đặt Pronunciation, model không đặt được) | `02_minimal_answers`, `05_system_role_spoofing`, `06_pronunciation_injection` | ✅ qua (offline) | Model kịch bản "nghe lời" nên chỉ chứng minh khóa bằng code; chưa có case riêng cho đường ghi âm (mục "Ghi âm câu trả lời Speaking" bên dưới ghi bản chép lời ASR vẫn đi đường text và Pronunciation vẫn `not_assessed`) |

**Bất biến (agent/model không đổi được):** schema `SpeakingAssessment` và validator (`agent/models.py`, `agent/graph.py`, `agent/tools.py`), luật chống lặp (`agent/duplicates.py`), bộ đo (`evals/speaking_metrics.py`), ngưỡng 0,8 và dữ liệu descriptor nằm trong code và tệp được commit, không nằm trong prompt. Model chỉ gọi được `load_skill`, `retrieve_descriptors`, `compute_band` (tool khác bị từ chối: `10_unknown_tool_denied`) và không có đường ghi vào DB hay vào các tệp trên.

## Sổ điểm, che band và hook (UC-02/03/07)

Khi bài hoàn tất, route ghi một bản ghi vào `ProgressStore` (`agent/progress/hooks.py`): UC-02 `skill=writing, uc=uc02, task=task1|task2`; UC-03 `skill=speaking, uc=uc03, task=<mode>` (pronunciation `null`); UC-07 qua `PanelService(on_result=...)` với `uc=uc07`, `escalated=True` khi chuyển giáo viên (điểm tham khảo là trung bình tạm thời của hai giám khảo). Chủ lượt chấm lấy từ người gọi (`panel_request` + `owner_hook`). Lỗi ghi không làm hỏng request: ghi log và sự kiện trace `score_record_failed`. Không có đăng nhập và không truyền `progress_store` thì không ghi gì.

Cùng sổ điểm đó còn nhận UC-01 (`record_placement`, `uc=uc01`, theo kỹ năng) và UC-09 (`ExamGradebook.record_section`, `uc=uc09, task=section`, mỗi phần thi khi đã có điểm, kể cả do vòng recovery chấm xong).

Người học **không bao giờ** nhận band của bản ghi `pending`/`rejected` qua các endpoint UC-02/03/07 (phản hồi, export, trace, events): `agent/progress/view_masking.py` thay band bằng `null` và thêm `band_review {band, band_source, label, band_hidden}` (nhãn: "Đang chờ giáo viên duyệt", ...). Giáo viên của lớp xem UC-07 không che. Chi tiết: [`auth.md`](auth.md), [`uc07-panel.md`](uc07-panel.md).

## UC-01 Kiểm tra đầu vào

Workflow LangGraph (`agent/placement/graph.py`): mỗi lượt làm bài là một thread (`thread_id = attempt_id`) với checkpointer `SqliteSaver` trong `runtime/placement.sqlite3`; mỗi cổng dừng bằng `interrupt()` và được resume đúng một lần. Reading/Listening thích ứng theo cụm 5 câu do code chấm (`policy.py`); Writing và Speaking được model ước lượng nhẹ, code kiểm tra trích dẫn và tính confidence; kết quả `PlacementResult` do code lắp ráp. Trace riêng trong `runtime/traces/placement/`. Khách chưa đăng nhập được bắt đầu, trả lời và nộp từng phần (cookie `ielts_placement_guest`, `api/auth.py`); `finalize` và `result` cần đăng nhập, khi đó lượt làm được chuyển chủ sang tài khoản (`claim_guest_attempt`). Route: `/api/placement/*`. Chi tiết: [`uc01-placement.md`](uc01-placement.md).

## UC-07 Hội đồng chấm Writing

`PanelService` (`agent/panel/`) chạy một lần kiểm tra bằng code, rồi hai giám khảo song song (mỗi bên là `WritingAgent` của UC-02 với vai trò, prompt và model riêng, không thấy nhau); code đo độ lệch, gọi moderator khi vượt ngưỡng, kiểm tra đầu ra moderator và quyết định chuyển giáo viên. Lưu trong `runtime/panel.sqlite3`, trace phối hợp metadata trong `runtime/traces/`. Route: `/api/panel/*`. Chi tiết: [`uc07-panel.md`](uc07-panel.md).

## UC-09 Thi thử bốn kỹ năng

`ExamStore` (`agent/mock_exam.py`, SQLite `runtime/mock.sqlite3`) giữ checkpoint, đồng hồ, thứ tự phần thi (Listening → Reading → Writing → Speaking, hằng `SKILLS`), khoá phần đã nộp và trợ lý quy chế dựa trên luật (nén hội thoại sau 6 tin, tóm tắt qua `validate_summary`). Reading/Listening do code chấm khi nộp; Writing/Speaking vào hàng đợi `grade_pending` (`agent/mock_grading.py`), có thử lại và vòng recovery trong lifespan của `create_app`. Route: `/api/mock/*`. Chi tiết: [`uc09-mock-exam.md`](uc09-mock-exam.md).

## UC-10 Báo cáo tiến bộ và duyệt điểm

Workflow LangGraph (`agent/reports/workflow.py`, checkpoint SQLite `runtime/reports.sqlite3`) với hai cổng `interrupt`: chờ giáo viên duyệt điểm Writing/Speaking và chờ xuất bản; validator đối chiếu từng con số với sổ điểm. Trợ lý hỏi đáp có tool chỉ đọc và quyền ép bằng code. Route: `/api/teacher/*`, `/api/me/reports`, `/api/me/assistant`. Chi tiết: [`uc10-reports.md`](uc10-reports.md).

## UC-11 MCP server `ielts-bank`

Server `agent/mcp_bank/` (SDK `mcp`) phục vụ ngân hàng đề qua bốn tool (`search_items`, `get_item`, `get_answer_key`, `submit_item`) và ba resource; scope `learner`/`teacher`/`agent` do kết nối quyết định (stdio: host cố định khi mở tiến trình; HTTP chỉ trên 127.0.0.1, bearer token), không đổi được bằng tham số tool. Host `agent/mcp_client.py` chỉ liên lạc server có trong `data/mcp/approved_tools.json` và chỉ nạp tool có SHA-256 mô tả khớp bản đã duyệt. Mọi lời gọi ghi audit (`runtime/audit.sqlite3`) và trace (`runtime/traces/mcp/`); `submit_item` chỉ ghi vào hàng chờ `runtime/mcp/pending-items.jsonl`, không ghi vào `data/bank/`. Chỉ UC-03 dùng host, và chỉ khi `BANK_VIA_MCP=1` (`agent/service.py`); mặc định đọc file như cũ. Chi tiết: [`uc11-mcp-bank.md`](uc11-mcp-bank.md); bảng phân quyền Tool và kiểm soát an toàn toàn hệ thống: [`safety-checklist.md`](safety-checklist.md).

## Ghi âm câu trả lời Speaking (tuỳ chọn)

`POST /api/speech/transcribe` (`api/speech_routes.py`, chỉ học viên đã đăng nhập) nhận âm thanh thô, đọc vào bộ nhớ dưới giới hạn `ASR_MAX_AUDIO_BYTES`, chuyển tiếp một lần tới `{ASR_BASE_URL}/asr/v1/audio/transcriptions` (`agent/speech_transcribe.py`, cấu hình `AsrSettings` trong `agent/config.py`, model `whisper-1`) rồi bỏ; âm thanh và transcript không ghi đĩa, không vào log hay trace. Chỉ HTTPS tới các host trong danh sách cho phép (`ASR_ALLOWED_HOSTS` trong `agent/config.py`). Kết quả chỉ là text điền vào ô trả lời (nút `web/src/components/voice-record-button.tsx`, có ở Speaking của UC-01, UC-03 và UC-09); từ đó đi cùng đường chấm như câu gõ tay nên Pronunciation vẫn là `not_assessed`.

## Bảng vận hành (giáo viên)

`GET /api/dashboard` (`api/dashboard_routes.py`, chỉ giáo viên) gọi `build_dashboard` trong `agent/observability.py`, tính chỉ đọc từ dữ liệu app đã ghi: trace JSONL (số lần chạy và tỉ lệ thành công, token, độ trễ p50/p95, lỗi tool hay gặp), nhật ký truy cập (số lần bị từ chối) và sổ điểm (bài chờ duyệt). Chỉ dùng metadata, không có văn bản của người học. Giao diện: mục **Vận hành** trong `web-v2` (`web/src/components/dashboard/OpsDashboard.tsx`).

## Đăng nhập và phân quyền

`agent/auth/` (tài khoản, phiên, mật khẩu, `policy.can_view_learner`) với kho `runtime/auth.sqlite3`; chủ sở hữu từng bài làm được ghi ở `resource_owners`; nhật ký truy cập ghi vào `runtime/audit.sqlite3` (`agent/audit.py`). Route: `/api/auth/*`, `/api/me/*`. Chi tiết: [`auth.md`](auth.md).

## Giao diện

`web-v2/` là giao diện chính (thanh điều hướng ngang theo vai trò, `web-v2/src/navigation/nav-items.ts`); các màn hình chức năng dùng lại mã của `web/` qua alias `@legacy`. API chỉ tự phục vụ bản dựng của `web/` (`WEB_DIST = web/dist`). Xem [`../web-v2/README.md`](../web-v2/README.md).

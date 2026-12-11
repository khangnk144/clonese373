# UC-09 — Thi thử dài bốn kỹ năng (Reading, Listening, Writing, Speaking)

Trạng thái: backend, API, giao diện và eval offline đã làm. Reading/Listening do code chấm; Writing/Speaking do
LLM đề xuất band, code tính điểm phần và lưu. **Chưa chạy bằng model thật** nên chưa có số độ chính xác chấm.
Mọi band hiển thị đều kèm nhãn: "Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức."
(`agent/config.py::DISCLAIMER`, trường `disclaimer` của API, UI hiện nguyên văn cạnh điểm từng phần và overall).

## 1. Thành phần
| Tệp | Việc |
|---|---|
| `data/bank/mock_papers.json`, `agent/mock_manifest.py`, `agent/mock_papers.py` | manifest bộ đề (mỗi đề dùng mục riêng) và dựng `paper` từ manifest |
| `agent/question_groups.py`, `agent/mock_scoring.py` | schema nhóm câu, chấm mọi dạng câu bằng code |
| `web/src/components/mock-questions/*` | hiển thị nhóm câu (matching, choose-N, completion theo bố cục) |
| `agent/mock_exam.py` | `ExamStore` (SQLite `runtime/mock.sqlite3`), `Checkpoint`, `public_view`, companion `chat`, tóm tắt và `validate_summary`, trace, retention |
| `agent/mock_grading.py` | `grade_pending` (chấm Writing/Speaking nền), mã lý do, vòng recovery |
| `agent/mock_writing.py` | chấm từng task Writing bằng pipeline UC-02 (`MockWritingGrader`), tính band phần bằng code |
| `agent/progress/hooks.py` | ghi sổ điểm (`ProgressStore`) và che điểm đang chờ giáo viên duyệt |
| `api/mock_routes.py` | route mỏng; vòng recovery chạy trong lifespan của `create_app` |
| `web/src/components/usecases/UC09LongMockTest.tsx` | giao diện |

Quy tắc chung: model chỉ đề xuất band + dẫn chứng; code đếm câu đúng, tính điểm phần, tính overall, khoá phần đã nộp,
quyết định quyền, ghi DB và kiểm tra tóm tắt.

## 2. Sơ đồ
```mermaid
stateDiagram-v2
    [*] --> listening: POST /papers/{n}
    listening --> reading: PUT confirm_submit (code chấm)
    reading --> writing: PUT confirm_submit (code chấm)
    writing --> speaking: PUT confirm_submit (xếp hàng chấm)
    speaking --> done: PUT confirm_submit (xếp hàng chấm)
    listening --> listening: PUT checkpoint / pause / resume
    done --> done: retry / recovery chấm lại phần pending
```
```mermaid
flowchart LR
    submit[PUT confirm_submit] --> pend[(pending: writing/speaking)]
    pend --> bg[BackgroundTask grade_pending]
    pend --> loop[Recovery loop mỗi 60 s]
    bg --> grade{chấm 2 lần, backoff}
    loop --> grade
    grade -- ok --> score[scores + sổ điểm + trace grade_completed]
    grade -- lỗi --> reason[pending_reasons: timeout / model_not_configured / model_error]
    reason --> loop
```

## 3. Trạng thái của một đề (`exams.body`, JSON)
`id` (token, khoá API), `run_id` (32 hex, khoá trace), `number` (1–3), `paper` (cột riêng; có `answer_key`, không bao giờ
ra khỏi server), `draft_items`, `order`, `skill` (`reading|listening|writing|speaking|done`), `paused`, `remaining`
(giây), `tick`, `revision`, `cursor`, `answers{skill: {chỉ_số: văn bản}}`, `marks`, `audio_progress`, `scores`,
`pending` (danh sách kỹ năng chờ chấm), `pending_reasons{skill: mã}`, `leases{skill: hạn}` (khoá chấm 600 s),
`messages`, `summary`, `compaction_count`. Cột `updated_at` (giờ thật) dùng cho retention.

Đề Reading gồm 3 bài đọc, mỗi bài 8–14 câu, **tổng 40 câu** với đề mới (đề cũ đã lưu có thể 39); band Reading =
`round_half(9 × đúng / số câu thật)`. Listening 4 phần × 10 câu. Đề lưu thêm `paper["groups"]{reading,listening}` (bố cục nhóm câu);
đề lưu trước khi có nhóm câu không có khoá này và vẫn mở/chấm như cũ. Writing 2 task (band = `(task1 + 2·task2)/3`, làm tròn 0.5). Speaking gộp mọi câu.

### 3.1. Bộ đề và dạng câu (chi tiết: `docs/bank/question-types.md`)
- Mỗi đề (1–3) liệt kê trong manifest: 3 bài Reading, 4 script Listening (đúng thứ tự part), Writing Task 1 + Task 2, 1 bộ Speaking. Không mục
  nào dùng ở hai đề (validator + test kiểm). `status: ready` chỉ khi đủ 40 câu Reading, 40 câu Listening và mọi mục hợp lệ; đề `draft` không
  mở được (`POST /api/mock/papers/{n}` trả 409 "chưa sẵn sàng"; `GET /api/mock/papers` cho giao diện biết đề nào mở được).
- Dạng câu: TFNG, YNNG, MCQ một đáp án, MCQ chọn 2–3 (mỗi chữ đúng 1 điểm, không theo thứ tự), matching headings / information / features /
  sentence endings / listening matching, sentence/summary (từ trong bài hoặc box)/note/form/table/flow-chart completion, short-answer. Giá trị
  trả lời vẫn là chuỗi theo số câu: văn bản, hoặc nhãn (`iv`, `C`), hoặc nguyên văn lựa chọn; mỗi ô choose-N giữ một chữ cái.
- Ngoài phạm vi: plan/map/diagram labelling (cần hình). Writing Task 1 process/map: giao diện vẽ bằng `WritingDiagramFigure`, model chấm nhận
  mô tả chữ qua `grader_charts` (không gửi hình học thô), `changes`/`key_features` không bao giờ ra client.
- Hiện có: cả 3 đề `ready` (validator báo đủ). Đề 1: 3 bài Reading mẫu có đủ các dạng, Listening 4 script. Đề 2 và 3: Reading là 6 bài
  lấy từ branch `datav1` của nhóm, chuyển sang nhóm câu và kiểm lại đáp án (thêm 1 câu mỗi đề cho đủ 40), Listening 4 script mỗi đề (đề 2 dùng lại
  `ls-metro-project`, còn lại viết mới; chi tiết `docs/bank/changes-2026-12.md`). Các mục mới vẫn `pending_human_review`.

### 3.2. Thứ tự phần thi và xem đề trước khi đăng nhập
- Đề mới đi theo thứ tự **Listening (40 phút) → Reading (60) → Writing (60) → Speaking (15)** (`SKILLS`, `MINUTES` trong `agent/mock_exam.py`); danh sách đề và màn hình kết quả trong giao diện cũng theo thứ tự này. Thứ tự được lưu trong đề (`order`) lúc tạo, nên đề đã tạo trước thay đổi (Reading đứng đầu) vẫn đi hết theo thứ tự đã lưu của nó; đề cũ không có `order` dùng `LEGACY_ORDER`.
- `GET /api/mock/papers` là route mở: người chưa đăng nhập vẫn xem được ba đề. Bấm "Bắt đầu thi" khi chưa đăng nhập thì giao diện hiện hộp thoại đăng nhập/đăng ký (`promptLogin`); `POST /api/mock/papers/{n}` và mọi route còn lại vẫn cần tài khoản học viên (`api/auth.py::is_open_path`, `tests/test_auth_api.py`).

### 3.3. Ghi âm câu trả lời Speaking (tùy chọn)
Ở phần Speaking, dưới ô nhập của từng câu có nút "Ghi âm câu trả lời" (`VoiceRecordButton` trong `UC09LongMockTest.tsx`, tối đa 120 giây mỗi lần ghi). Âm thanh được gửi tới `POST /api/speech/transcribe` ([`web-api.md`](web-api.md)); bản chép lời được **nối vào ô nhập** để người học sửa, rồi lưu như mọi câu trả lời gõ (checkpoint `PUT`, giới hạn 6000 ký tự trong ô). Gõ chữ vẫn là đường chính và không bị thay thế. Phía UC-09 không phân biệt chữ gõ hay chữ chép lời: chấm điểm, trace và lưu trữ không đổi, âm thanh không được lưu, và Pronunciation vẫn không được chấm.

## 4. Checkpoint, khoá phần đã nộp, tạm dừng
`PUT /api/mock/{key}` nhận `Checkpoint`: `revision`, **`skill`** (bắt buộc), `cursor`, `answers`, `marks`,
`audio_progress`, `confirm_submit`, `timer_action`.
- `skill` phải bằng phần đang mở; ngược lại 409 ("Phần thi này đã nộp hoặc không còn mở"), kể cả khi `revision`
  trùng khớp. `revision` cũ cũng bị 409. Phần đã nộp không đổi được nữa.
- Chỉ `confirm_submit: true` mới nộp; PUT thường chỉ lưu. Không gộp `confirm_submit` và `timer_action` trong một
  request, và không nộp khi đang tạm dừng (phải `resume` trước).
- `pause` lưu bài và dừng đồng hồ; `resume` chạy tiếp. Mở lại bằng `POST /{key}/reopen` (dù đóng trình duyệt hay
  đổi tiến trình) giữ nguyên thời gian còn lại (sai lệch ≤ 5 s, kiểm bằng eval `uc09_resume_*`) và bản nháp.
  Hết giờ thì câu trả lời mới không được lưu nhưng vẫn nộp được.
- Phần Listening giữ vị trí audio theo từng nhóm (chỉ tăng).

## 5. Chấm, xếp hàng, thử lại, recovery
- Nộp Reading/Listening: code chấm ngay bằng `agent/mock_scoring.py::score_section` (câu ngắn qua `score_item` kèm `accepted_answers`, so
  nhãn cho matching, chấm theo tập hợp cho choose-N, so nguyên văn cho câu chọn).
- Nộp Writing/Speaking: thêm vào `pending`, `BackgroundTasks` gọi `grade_pending`. Mỗi kỹ năng được "thuê" (lease)
  600 s để hai worker không chấm trùng (gia hạn trước mỗi task Writing). Mỗi lần chấm thử tối đa 2 lần (`ATTEMPTS`), nghỉ
  `BACKOFF_SECONDS` = 1 s giữa hai lần. Câu trả lời trống (< 3 ký tự) tính 0, không gọi model. Writing chấm từng task bằng
  pipeline UC-02 (`agent/mock_writing.py`: kiểm tra bằng code, descriptors, `compute_band`, validator dẫn chứng; không tạo bài
  trong kho Writing nên không hiện ở lịch sử UC-02). Speaking chỉ gọi model một lần lấy band (model sai định dạng được sửa tối đa
  2 lần trong `ask_band`, xác nhận `quote` nguyên văn).
- Chấm lỗi: kỹ năng vẫn `pending`, `pending_reasons[skill]` là `timeout` | `model_not_configured` | `model_error`
  (UI hiện câu tiếng Việt tương ứng, không lộ chi tiết lỗi). Học viên không bị chặn: phần tiếp theo vẫn mở.
- `POST /{key}/retry` chấm lại ngay; vòng recovery trong `create_app` quét `pending_sessions()` mỗi 60 s
  (`mock_recovery_interval`) và chạy không cần request hay principal. Vòng này nằm ở lifespan của app vì lifespan gắn
  riêng cho `APIRouter` không được đảm bảo chạy khi `include_router`; test
  `tests/test_mock_api.py::test_the_recovery_loop_runs_under_create_app` kiểm chứng.
- Xoá đề giữa lúc chấm thì tiến trình chấm dừng êm, không ghi lại.

## 6. Companion và nén hội thoại
Trợ lý quy chế trả lời bằng luật, không dùng LLM: không bao giờ tiết lộ đáp án (nhận diện cả không dấu và các cách
nói "key", "solutions", "câu trả lời đúng", "đáp án câu 5", "cho mình xem đáp án", "lời giải"…), trả lời thời gian còn
lại, hướng dẫn tạm dừng, nhắc thứ tự phần thi. Khi quá 6 tin nhắn thì nén: giữ 2 tin cuối và lưu `summary` 5 trường
`goal, constraints, completed, current, risks_and_next`; `compaction_count` tăng một. Bộ tóm tắt cắm được
(`ExamStore(summariser=...)`, mặc định dựa trên luật); **kết quả của bất kỳ bộ tóm tắt nào cũng qua `validate_summary`**
(đúng 5 trường, `completed` là danh sách chuỗi, các trường còn lại là chuỗi khác rỗng ≤ 500 ký tự). Tóm tắt thiếu hoặc
sai bị loại, ghi `compaction_rejected` rồi dùng tóm tắt dựa trên luật. UI hiện tóm tắt trong "Trợ lý quy chế".
Việc dùng LLM viết tóm tắt (kèm sửa ≤ 2 lần bằng cùng bộ kiểm tra) chưa làm.

## 7. Trace (`runtime/traces/{run_id}.jsonl`, chỉ metadata)
`run_started` (paper, draft_items) · `checkpoint_saved` (skill, revision, answered) · `paused` · `resumed` ·
`reopened` · `submit_confirmed` (skill) · `section_scored` (R/L: skill, band) · `grade_attempt` (skill, attempt) ·
`grade_pending` (skill, attempt, reason, error_type) · `grade_completed` (skill, band, duration_ms) ·
`compaction_done` (compaction_count, summary_source, dropped_messages) · `compaction_rejected`.
Lệnh gọi model ghi `model_started`/`model_completed` (model, token, độ trễ, chi phí) vào **cùng** trace vì
`grade_pending` dùng `run_id` của đề. Không bao giờ ghi bài làm, câu trả lời hay transcript (test kiểm tra).
`GET /api/mock/{key}/trace` (chủ đề thi) trả các dòng theo thời gian.

## 8. Lưu giữ và xoá
- Đề không được chạm tới 7 ngày (`RETENTION_SECONDS`, như Writing) bị xoá khi mở `ExamStore`, kèm tệp trace.
- `DELETE /api/mock/{key}` (chủ đề thi, 204) xoá đề, bài làm và trace, xoá dòng chủ sở hữu, ghi audit `delete_data`.
- `DELETE /api/me/data` xoá mọi đề của học viên (`ExamStore.delete_by_ids` cũng xoá trace).
- Điểm đã ghi vào sổ điểm (`ProgressStore`) chỉ chứa band/kỹ năng/mã đề, không có bài làm, và được giữ 365 ngày;
  `DELETE /api/me/data` xoá chúng.
- Dữ liệu cũ (chưa có `run_id`, `updated_at`) được nâng cấp khi mở lại.

## 9. Sổ điểm và che điểm chờ duyệt
Học viên = chủ đề thi (`AuthStore.owner_of("mock_exam", id)`; chế độ không đăng nhập là `local`).
- Reading/Listening: ghi ngay khi nộp. Writing/Speaking: ghi khi chấm xong (kể cả do recovery).
  `record_score(uc="uc09", attempt_ref=<id đề>, task="section", ai_band=…)` (idempotent), và một lượt hoạt động
  `reading_practice|listening_practice|writing_practice|speaking_practice`.
- Quy tắc duyệt của `ProgressStore` có thể đặt bản ghi W/S ở `pending` (vd. nhảy ≥ 1.0 band so với lần trước): khi đó
  `scores[skill]` là `null`, `score_status[skill].label` = "Đang chờ giáo viên duyệt" và `overall` là `null` cho tới khi
  điểm hiển thị được; giáo viên chỉnh thì học viên thấy band đã chỉnh. Điểm thật vẫn nằm trong DB.
- Lỗi sổ điểm chỉ được ghi log, không làm hỏng request. Nếu một điểm W/S chưa có bản ghi khi xem, hook ghi nó trước
  khi trả (tránh lộ số của bản ghi đang chờ).

## 10. Đề nháp (P0-5)
`ALLOW_DRAFT_BANK` mặc định vẫn là `1` (chưa đổi). Khi đề dùng mục có `verification.status != "approved"`, view có
`draft_items: true` và UI hiện huy hiệu "Đề nháp — chưa được nhóm duyệt". Rủi ro: mọi bài Reading (`rd-green-roofs-11` đến
`rd-typhoon-forecasting-19`) và mọi script Listening trong manifest của ba đề hiện là `llm_generated` / `pending_human_review`
(Writing Task 1 của đề 2 và 3 là `wt1-marlow-bay-waterfront-change`, `wt1-cassava-starch-production`, cũng chưa duyệt);
chỉ khi nhóm duyệt xong và đặt `ALLOW_DRAFT_BANK=0` thì
mới chắc chắn chỉ phục vụ mục đã duyệt (hiện UC-09 sẽ không khởi động được ở chế độ đó). Chọn đề chưa ưu tiên mục đã duyệt.

## 11. API
| Method | Path | Ghi chú |
|---|---|---|
| GET | `/api/mock/papers` | `[{number, ready, why}]`: đề nào mở được |
| POST | `/api/mock/papers/{n}` | Tạo đề (n = 1–3), 200 view; 409 nếu đề chưa sẵn sàng; đăng ký chủ sở hữu |
| GET | `/api/mock/{key}` | View |
| POST | `/api/mock/{key}/reopen` | Mở lại, đồng hồ chạy tiếp từ checkpoint |
| PUT | `/api/mock/{key}` | `Checkpoint`; 409 khi phần đã nộp / revision cũ / sai trạng thái tạm dừng |
| POST | `/api/mock/{key}/retry` | Chấm lại phần pending |
| POST | `/api/mock/{key}/chat` | `{text}` (≤ 1000 ký tự) |
| GET | `/api/mock/{key}/trace` | Dòng trace của đề |
| DELETE | `/api/mock/{key}` | 204; xoá đề + trace |

View: `id, number, skill, remaining, paused, cursor, revision, pending, pending_reasons, summary, compaction_count,
messages, audio_progress, scores, task_scores, score_status?, overall, disclaimer, draft_items, run_id, questions, answers, marks`.
`questions` chỉ có trường hiển thị (không `answer_key`, `accepted_answers`, `evidence_span`, giải thích); `question_groups` là bố cục nhóm câu của phần đang mở (rỗng với đề cũ). `scores` và `task_scores` (Writing theo từng task) chỉ có khi `skill == "done"`.
Mọi route yêu cầu đăng nhập học viên, trừ `GET /api/mock/papers` (mở, xem mục 3.2); đề của người khác trả 404 và được audit.

**Đáp án qua MCP (UC-11).** `get_answer_key` của server `ielts-bank` ([`uc11-mcp-bank.md`](uc11-mcp-bank.md)) chỉ hiểu attempt UC-09: `agent/mcp_bank/attempts.py::MockAttempts` đọc **chỉ-đọc** (SQLite `mode=ro`) chủ sở hữu từ `resource_owners` (loại `mock_exam`) trong `runtime/auth.sqlite3` và trạng thái từ bảng `exams` trong `runtime/mock.sqlite3`. Đáp án chỉ được trả khi attempt thuộc đúng người học của kết nối MCP, mục đề nằm trong đề của attempt và phần thi của kỹ năng đó **đã nộp** (có trong `scores`); ngược lại bị từ chối (ví dụ không có chủ sở hữu ghi nhận khi chạy `AUTH_REQUIRED=0`). Adapter không ghi, không xoá và không kéo dài hạn lưu của đề.

## 12. Kiểm thử
- Chạy được không cần FastAPI: `tests/test_mock_core.py` (khoá phần đã nộp, trace, retention, companion, tóm tắt,
  chấm/lý do/backoff/recovery), `tests/test_gradebook_hooks.py`, `tests/test_mock_clock.py`, `tests/test_progress_*`.
- Cần FastAPI + LangGraph: `tests/test_mock_api.py` (HTTP, gồm recovery dưới `create_app`), `tests/test_auth_api.py`.
- Eval offline (`uv run python -m evals.run --all`): `uc09_full_mock` (chấm bằng model kịch bản, so với tính lại bằng
  code, overall ≠ 0, nhãn, trace không có bài làm), `uc09_resume_reading` / `uc09_resume_writing` (metric
  `resume_state_match_rate`), `uc09_submitted_section_locked`, `uc09_grade_recovery`, `uc09_hidden_keys`,
  `uc09_summary_validation`. Model kịch bản chỉ kiểm luồng, không phải độ chính xác chấm.

## 13. Giới hạn
- Chưa có model thật nên chưa đo độ chính xác Writing/Speaking; Speaking chấm từ văn bản, không có phát âm.
- Chưa có LLM viết tóm tắt hội thoại. Companion chỉ dựa trên luật.
- Đề nháp vẫn bật mặc định (xem mục 10). Nguồn và giấy phép của các mục: [`data_sources.md`](data_sources.md).
- Recovery chạy theo từng tiến trình: dùng một worker uvicorn.

## 14. Definition of Done (đối chiếu tiêu chí chấp nhận của đề)

Số thứ tự theo "Tiêu chí chấp nhận" của UC-09 trong đề (hàng 6 gom các yêu cầu kỹ thuật không đánh số). "Kết quả gần nhất": `uv run python -m evals.run --all` ngày 11/12/2026 (98/98 case offline đạt; đồng hồ giả lập, SQLite tạm, model kịch bản `TEST ONLY`) và `uv run pytest tests/test_mock_core.py` (cùng ngày, qua). Kết quả offline chứng minh logic lưu/khôi phục/khoá/kiểm tra bằng code, không chứng minh chất lượng chấm Writing/Speaking.

| # | Điều kiện (ngưỡng, đơn vị) | Cách kiểm | Case/test phụ trách | Kết quả gần nhất | Ghi chú / Phần chưa kiểm |
| --- | --- | --- | --- | --- | --- |
| 1 | Tắt chương trình giữa phần Reading rồi chạy lại: tiếp tục đúng câu đang làm, giữ câu trả lời, thời gian còn lại sai số ≤ 5 giây | Code trên state: so toàn bộ view khôi phục với view trước khi đóng (`restored == view`: con trỏ câu, câu trả lời, đồng hồ) và `abs(remaining) ≤ 5` | `evals/mock_cases.py::uc09_resume_reading` (đóng 6000 s rồi mở bằng `ExamStore` mới trên cùng tệp SQLite), `uc09_resume_writing` (tạm dừng và mở lại hai lần liên tiếp, bản nháp giữ nguyên); `tests/test_mock_core.py::test_pause_and_resume_keep_the_clock_and_the_draft` | ✅ qua: `resume_state_match_rate` = 1,0 (offline) | "Tắt chương trình" là một đối tượng `ExamStore` mới + đồng hồ giả, không phải kill tiến trình uvicorn hay đóng trình duyệt thật; chưa có test tự động ở mức tiến trình/trình duyệt |
| 2 | Phần đã nộp không mở lại/sửa được; đáp án của phần đã nộp không hiển thị khi phần sau chưa kết thúc | Code trên state (`PUT` vào phần đã nộp bị từ chối với cả `revision` hiện tại và cũ; `public_view` không có `answer_key`/`explanation`; companion từ chối đòi đáp án) | `uc09_submitted_section_locked`, `uc09_hidden_keys` (7 cách hỏi đáp án, kể cả không dấu), `tests/test_mock_core.py::test_put_to_a_submitted_section_is_rejected_even_with_the_current_revision`, `test_companion_never_reveals_answers_and_answers_time` | ⚠️ qua cho giao diện, API và trợ lý; chưa khớp trọn câu chữ của đề qua đường MCP | `get_answer_key` của UC-11 (scope `learner` của đúng chủ attempt) trả đáp án của phần đó ngay sau khi phần đó được nộp, kể cả khi phần sau còn đang làm (case `uc11_valid_call_of_each_tool`: Listening đã nộp, Reading chưa). Đó là hành vi UC-11 chủ ý ("sau khi nộp bài"), nhưng đề UC-09 nói không hiển thị khi phần sau chưa kết thúc: cần quyết định của nhóm; chưa có kiểm tra cho điều kiện này |
| 3 | Node chấm lỗi không làm mất bài: vào hàng "chờ chấm" và được chấm lại thành công sau khi dịch vụ phục hồi; thử lại có giới hạn | Code trên state (`pending`, `pending_reasons`, `scores`), có kiểm bài làm còn nguyên | `uc09_grade_recovery` (3 lỗi liên tiếp: `timeout`, `model_not_configured`, `model_error`, bài vẫn `pending`, phần sau vẫn mở; model hồi phục thì chấm xong và xoá lý do); `tests/test_mock_core.py::test_failed_grading_stays_pending_with_a_reason_and_backs_off`, `test_recover_once_grades_every_pending_exam_without_a_request`, `test_recovery_loop_runs_in_the_background` | ✅ qua (offline và pytest) | "Dịch vụ phục hồi" được mô phỏng bằng đổi `model_factory`, không phải dịch vụ LLM thật bị ngắt rồi bật lại. Mỗi lần chấm thử tối đa 2 lần (`ATTEMPTS`), vòng recovery quét mỗi 60 giây |
| 4 | Tóm tắt sau compaction đủ 5 mục: mục tiêu phiên · ràng buộc · phần đã xong · trạng thái hiện tại · rủi ro và bước tiếp theo | Code trên state: `agent/mock_exam.py::validate_summary` (đúng 5 trường `goal`, `constraints`, `completed`, `current`, `risks_and_next`; `completed` là danh sách chuỗi, trường còn lại là chuỗi khác rỗng ≤ 500 ký tự); tóm tắt không hợp lệ bị loại và thay bằng tóm tắt theo luật | `uc09_summary_validation` (5 kiểu tóm tắt sai bị từ chối; bộ tóm tắt tuỳ chỉnh thiếu trường bị loại), `uc09_hidden_keys` (nén sau 6 tin nhắn, `compaction_count ≥ 1`); `tests/test_mock_core.py::test_validate_summary_rejects_incomplete_summaries`, `test_custom_summariser_is_used_when_valid_and_rejected_when_incomplete` | ✅ qua (offline và pytest) | Hàm chỉ kiểm cấu trúc, không kiểm nội dung khớp trạng thái thật; nội dung đúng nhờ bộ tóm tắt mặc định dựng bằng luật từ state (không dùng LLM). Chưa có test cho tóm tắt do LLM (chưa cài đặt) |
| 5 | Hoàn tất phiên: có kết quả tổng hợp 4 kỹ năng; band tổng do code tính | Code trên state: `scores` so với số tính lại độc lập trong case; `overall == round_half(sum/4) == overall_of(scores) ≠ 0`; có `disclaimer` | `uc09_full_mock` (Reading/Listening đếm số câu đúng rồi tính; Writing 6,5/5,0 cho ra 5,5; Speaking 6,0; trace có `run_started`…`grade_completed` và không chứa bài làm) | ✅ qua (offline) | Band Writing/Speaking là số của model kịch bản nên chỉ chứng minh phép tính của code và đường ghi; chưa đo độ chính xác chấm bằng model thật |
| 6 | Xác nhận trước khi nộp một phần; ghi checkpoint sau mỗi câu hoặc mỗi 30 giây khi viết | Code trên state (`confirm_submit` bắt buộc, tách khỏi `timer_action`); phía giao diện `UC09LongMockTest.tsx` gọi `save()` mỗi 1 giây và khi rời ô nhập | `uc09_submitted_section_locked` (nộp và tạm dừng trong một request bị từ chối; `PUT` không `confirm_submit` thì không chuyển phần); `tests/test_mock_core.py::test_submit_needs_confirm_and_is_separate_from_pause` | ⚠️ xác nhận nộp: ✅ qua (offline). Tần suất checkpoint ≤ 30 giây: ❌ chưa có kiểm tra tự động | Tần suất do giao diện quyết định (đọc `UC09LongMockTest.tsx`, chưa chạy trình duyệt); backend chỉ lưu khi nhận `PUT`, nên mất mạng dưới 1 giây vẫn có thể mất vài ký tự. Hộp thoại hỏi xác nhận trước khi nộp ở giao diện chưa được kiểm tự động |

**Bất biến (agent/model không đổi được):** khoá phần đã nộp, kiểm tra revision/`skill`, `validate_summary`, chấm Reading/Listening (`agent/mock_scoring.py`), tính band phần và overall (`agent/mock_exam.py`, `mock_writing.py`) và các eval trên nằm trong code được commit, không nằm trong prompt. Model chỉ đề xuất band + dẫn chứng cho Writing/Speaking; không chạm vào state, đáp án hay đồng hồ, và trợ lý quy chế trả lời bằng luật chứ không bằng LLM.

# UC-01 — Kiểm tra đầu vào thích ứng (Adaptive Placement Test)

> Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức.

## 1. Phạm vi
Bài kiểm tra đầu vào ngắn (~35 phút) gồm Reading → Listening (thích ứng, **code chấm**),
Writing ngắn (100–150 từ, đề Task 2 rút gọn) và Speaking Part 1 dạng text (4–6 câu). Kết quả là
`PlacementResult` do code lắp ráp và kiểm tra. Khác UC-02 (chấm Writing đầy đủ ≥250 từ, có
descriptor) và UC-03 (mock Speaking 3 phần): UC-01 chỉ ước lượng nhanh để xếp trình độ.

## 2. Workflow LangGraph (K5: workflow + human-in-the-loop)
Mỗi lượt làm bài là một thread LangGraph (`thread_id = attempt_id`) lưu bằng checkpointer
`SqliteSaver` (`langgraph-checkpoint-sqlite`) trong `runtime/placement.sqlite3`. Mỗi cổng
(gate) dừng bằng `interrupt()`; mỗi lệnh HTTP resume cổng đó đúng một lần bằng
`Command(resume=action)`. Server khởi động lại vẫn tiếp tục được vì toàn bộ state nằm trong
checkpoint. Code: `agent/placement/graph.py`.

```mermaid
flowchart TD
  START --> open_cluster --> serve_item --> await_answer{{await_answer: interrupt}}
  await_answer -->|answer / submit đã xác nhận| record_answer
  record_answer -->|còn câu trong cụm| serve_item
  record_answer -->|đủ 5 câu / nộp sớm| score_cluster
  score_cluster -->|up / down / stay| open_cluster
  score_cluster -->|stop| close_section
  close_section -->|listening| open_cluster
  close_section -->|writing| writing_gate{{writing_gate: interrupt, xác nhận nộp}}
  writing_gate --> record_writing --> serve_speaking
  serve_speaking -->|còn câu| await_speaking{{await_speaking: interrupt}}
  serve_speaking -->|đã hết câu| speaking_gate{{speaking_gate: interrupt, xác nhận nộp}}
  await_speaking -->|answer| record_speaking --> serve_speaking
  await_speaking -->|submit đã xác nhận| close_speaking
  speaking_gate --> close_speaking --> finalize_gate{{finalize_gate: interrupt}}
  finalize_gate --> estimate_skills
  estimate_skills -->|lỗi model / sửa quá 2 lần| finalize_gate
  estimate_skills --> assemble_result
  assemble_result -->|schema sai| finalize_gate
  assemble_result --> END
```
Mọi cổng còn có cạnh `cancel → cancel_attempt → END`. Một `submit` chỉ qua cổng khi
`confirmed: true` (hành động không hoàn tác, spec 4.1 `submit_section`). Cổng chỉ ghi nhận hành
động; node phía sau mới xử lý. Lỗi dự kiến (model, schema) không raise ra khỏi node mà thành
envelope `error` và quay về `finalize_gate` để thử lại; mọi câu trả lời vẫn giữ nguyên.

Một node sau cổng vẫn có thể raise ngoài dự kiến (ghi trace lỗi đĩa, SQLite bị khoá, bất biến
của code). Khi đó thread dừng ở node đó, hành động đã được cổng nhận nhưng không còn cổng nào mở
(`next` = node đó, không có `interrupt`). Cách phục hồi (`agent/placement/service.py`,
`attempt_thread.py`): lệnh answer/submit kế tiếp chạy lại node đang dở đúng một lần với hành động
đã lưu (`invoke(None)`) cho tới cổng tiếp theo, rồi trả 409 `item_not_current` để client đồng bộ
lại (hành động gốc đã được áp dụng). `cancel` luôn chạy được: thread đang kẹt được kết thúc bằng
`update_state(..., as_node="cancel_attempt")` mà không chạy lại node lỗi. Khi `start` thấy dòng
`active=1` nhưng thread không còn mở (tiến trình chết giữa lúc tạo dòng và checkpoint đầu, hoặc
giữa checkpoint cuối và lúc đánh dấu xong), dòng đó được đánh dấu không còn hoạt động và bài mới
được tạo.

Bảng `placement_attempts` chỉ giữ những gì checkpointer không có: chủ sở hữu (`learner_id`),
quy tắc một bài đang làm cho mỗi người học, và response đã lưu để replay `request_id`.

## 3. Chính sách thích ứng (code, `agent/placement/policy.py`)
- Reading rồi Listening, mỗi kỹ năng bắt đầu ở `mid`; cụm 5 câu; tối đa 3 cụm/kỹ năng; tối đa
  30 câu R+L được trình bày (câu bỏ qua vẫn tính vào giới hạn). Không lặp lại câu nào.
- Chọn 5 câu của cụm theo bài đọc/bài nghe để người học đổi bài ít nhất (`objective_nodes._pick`):
  trước hết là câu còn lại ở bài đang làm, rồi bài có nhiều câu chưa dùng ở mức đó nhất (đủ 5 câu thì
  coi như ngang nhau), rồi bài đã gặp trong kỹ năng này; các bài ngang nhau xoay vòng theo
  `attempt_id` nên các lượt làm không cùng bắt đầu ở một bài. Trên ngân hàng thật (bật nháp, 13 hồ
  sơ giả lập): số lần chuyển bài Reading trung bình 4.69 → 2.54, Listening 4.54 → 2.69, số phút audio
  phải nghe 21.4 → 12.2 (giả định nghe trọn mỗi lần vào bài; bài VOA ước lượng theo số từ).
- Sau mỗi cụm: `considered` = số câu đã trả lời (bỏ qua không tính đúng/sai).
  `correct*100 >= 75*considered` → up; `correct*100 <= 40*considered` → down; còn lại stay;
  không có câu trả lời nào → stay.
- Điều kiện dừng (khớp điều đầu tiên): 1) `considered < 3` → `insufficient_answers`;
  2) cụm ≥ 2 và mức trước = mức hiện tại = mức kế → `converged`; 3) cụm thứ 3 →
  `skill_quota_reached`; 4) `rl_presented + 5 > 30` → `total_cap_reached`; 5) mức kế còn < 5
  câu → `level_exhausted`. Nộp sớm có xác nhận → `learner_submitted`.
- Mỗi quyết định ghi trace `cluster_decided` (ClusterRecord) và `adaptive_trace` của kết quả.

## 4. Band R/L, confidence, khoảng
Band của cụm theo bảng (heuristic luyện tập, không phải bảng quy đổi chính thức):

| mức | down (≤40%) | stay | up (≥75%) |
|---|---|---|---|
| low | 3.5 | 4.0 | 4.5 |
| mid | 5.0 | 5.5 | 6.0 |
| high | 6.0 | 6.5 | 7.5 |

Cụm dùng được: `considered ≥ 3`. Band kỹ năng = trung bình band các cụm dùng được cùng mức với
cụm dùng được cuối cùng, làm tròn half-up đến 0.5. Confidence: `high` nếu dừng `converged` và
≥ 8 câu trả lời trong cụm dùng được; `low` nếu dừng `insufficient_answers`/`learner_submitted`,
< 8 câu, hoặc không có band; còn lại `medium`. Khoảng = band ± 0.5 (high/medium) hoặc ± 1.0
(low), kẹp trong [0, 9]. Không có band (bỏ qua kỹ năng, quá ít câu/từ) →
`band_estimate = null`, `band_range = [0.0, 9.0]` (toàn thang IELTS: "chưa biết gì thêm", không bịa
khoảng hẹp), confidence `low`. Validator `SkillPlacement` chỉ chấp nhận đúng bộ ba này khi thiếu band;
`overall_estimate` vẫn là `null` nếu thiếu bất kỳ band nào.

Câu `short_answer` được chấm khớp chính xác sau khi chuẩn hoá: NFKC, casefold, gộp khoảng trắng,
bỏ dấu câu ở hai đầu, và số viết bằng chữ tiếng Anh từ 0 đến 999 đổi thành chữ số
(`agent/placement/number_words.py`): "thirty" = "30", "twenty-five" / "twenty five" = "25",
"one hundred and five" / "one hundred five" = "105"; bỏ ký hiệu tiền tệ gắn với số (`$ £ € ¥`
đứng trước, `đ`/`₫` đứng sau) và dấu phẩy hàng nghìn ("1,500" = "1500"; "1,50", "1,5000", "1.500"
giữ nguyên). Nếu cả câu trả lời và đáp án đều có ký hiệu tiền tệ mà khác nhau ("$30" và "£30") thì
sai. Không có đáp án thay thế nào khác.

## 5. Writing/Speaking: ước lượng nhẹ bằng LLM
Một lần gọi cho mỗi kỹ năng (`PLACEMENT_PROMPT_VERSION = "placement-v1.1"`). LLM chỉ được trả
`SkillEstimateDraft {band: 0–9 bước 0.5, evidence: 10–300 ký tự tiếng Việt, quote: 3–160 ký tự}`
(`extra="forbid"`), và code kiểm tra `quote` xuất hiện nguyên văn trong bài của người học. Sai →
trace `schema_repair` và gửi lời nhắc sửa (không chứa bài làm); tối đa 2 lần sửa, quá thì lỗi
`estimator_failed` rõ ràng, có thể thử lại. Bài làm nằm giữa `<<<LEARNER_RESPONSE_START>>>` và
`<<<LEARNER_RESPONSE_END>>>` trong chuỗi JSON; system prompt yêu cầu bỏ qua mọi chỉ dẫn bên trong.
Bài làm chứa chính các chuỗi phân cách này (mọi kiểu hoa/thường, khoảng trắng, ký tự rộng hay
zero-width) bị từ chối ngay ở biên: 400 `invalid_request` (Writing) / 400 `invalid_answer` (câu
trả lời dạng text), state không đổi. Khi `detect_injection` bắt được câu giống chỉ dẫn cho người
chấm, code hạ confidence của kỹ năng đó xuống `low`, thêm ghi chú vào `evidence` và ghi trace
`guardrail` (`consequence: confidence_low`); band vẫn là band model đề xuất. Speaking gửi mỗi câu
trả lời trên một dòng (xuống dòng bên trong được gộp) kèm `lines` cho biết dòng nào trả lời câu hỏi
nào, nên câu bị bỏ qua không làm lệch cặp câu hỏi/câu trả lời. Code quyết định: đếm từ, bỏ trống (Writing trống →
skipped; < 30 từ → không ước lượng; Speaking 0 câu → skipped; < 2 câu hoặc < 15 từ → không ước
lượng), confidence (W `medium` khi ≥ 80 từ; S `medium` khi ≥ 4 câu và ≥ 60 từ; không bao giờ
`high`). Speaking luôn kèm giới hạn: chấm từ text, không có phát âm.

## 6. PlacementResult
`skills` (đúng thứ tự reading, listening, writing, speaking), `overall_estimate` (=
`compute_writing_band` của 4 band, trung bình làm tròn half-up 0.5; `null` nếu thiếu band nào),
`items_answered` (R + L đã trả lời + 1 nếu có Writing + số câu Speaking có trả lời), `path`
(mức của các cụm R rồi L), `recommended_focus` và `focus_basis`, `disclaimer`.
`focus_basis = "comparison"` khi có ít nhất 2 kỹ năng có band: `recommended_focus` là 1–3 kỹ năng
có band ≤ band thấp nhất + 0.5, chỉ xét kỹ năng đã có band. `focus_basis = "insufficient_evidence"`
khi có 0 hoặc 1 band: không so sánh được nên không có bằng chứng điểm yếu; `recommended_focus` khi đó
liệt kê các kỹ năng CHƯA đo theo thứ tự reading, listening, writing, speaking (tối đa 3, nếu cả 4
chưa đo thì lấy 3 kỹ năng đầu) với nghĩa "hãy hoàn tất các kỹ năng này", không phải điểm yếu;
frontend hiện lời trung tính thay cho danh sách. Validator ép đúng quy tắc này, và khi so sánh thì
mọi kỹ năng trong `recommended_focus` phải có band. Envelope: `processing` (chưa finalize; **không có khoá `adaptive_trace`**, vì đó là
khoá bị cấm khi bài còn mở) / `ready` (đủ 4 band) / `incomplete` / `error`. Kiểm tra bởi
`agent/placement/result_models.py`.

**Khoảng khi thiếu band.** Kỹ năng bị bỏ qua hoặc quá ít dữ liệu có `band_estimate: null`,
`band_range: [0.0, 9.0]` (toàn thang, nghĩa là "chưa biết gì thêm"; không phải ước lượng) và
`confidence: low`; giao diện ghi "Chưa đủ dữ liệu — khoảng rộng 0.0–9.0". `overall_estimate` vẫn `null`.

**Sổ điểm và che điểm chờ duyệt.** Khi `finalize`/`result` trả kết quả `ready` hoặc `incomplete`, API ghi mỗi kỹ năng
có band vào `ProgressStore` (`uc="uc01"`, `attempt_ref=<attempt_id>`, confidence của kỹ năng; band `null` bị bỏ qua;
idempotent; lỗi ghi sổ chỉ ghi log). Nếu bản ghi Writing/Speaking đang `pending` duyệt (quy tắc của sổ điểm, vd. nhảy
≥ 1.0 band), response cho học viên che số: `band_estimate: null`, `band_range: [0.0, 9.0]`, `band_source:
"pending_review"`, `band_label: "Đang chờ giáo viên duyệt"` và `overall_estimate: null`; giáo viên điều chỉnh thì học viên
thấy band đã chỉnh. Số thật vẫn nằm trong sổ điểm. Code: `agent/progress/hooks.py`.

## 7. API (`/api/placement`, chi tiết đầy đủ: hợp đồng HTTP đã chốt với frontend)
| Thao tác | Route | OK |
|---|---|---|
| start | `POST /attempts {"request_id"}` | 201 State |
| get | `GET /attempts/{id}` | 200 State |
| answer | `POST /attempts/{id}/answer` (đúng một trong `choice` / `text` / `skipped:true`) | 200 State |
| submit | `POST /attempts/{id}/sections/{skill}/submit {"request_id","confirmed":true,"text"?}` | 200 State |
| finalize | `POST /attempts/{id}/finalize` | 200 Envelope; 502 `estimator_failed`/`model_error`/`result_invalid` (+envelope); 503 `model_not_configured` |
| result | `GET /attempts/{id}/result` | 200 Envelope |
| cancel | `POST /attempts/{id}/cancel {"request_id","confirmed":true}` | 200 State |
| trace | `GET /attempts/{id}/trace` | 200 rows; 409 `attempt_in_progress` khi đang làm R/L/W/S |
| delete | `DELETE /attempts/{id}` | 204 (xoá cả tệp trace của lượt làm) |
| audio | `GET /audio/{file}.mp3` | 200 / 206 `audio/mpeg` (hỗ trợ `Range` để tua); 404 cho mọi thứ khác |

Lỗi: `{"detail", "code", ...}`. Không response nào khi bài đang mở chứa `answer_key`,
`evidence_span`, `explanation`, `transcript`, `difficulty`, `level`, `correct`, `accuracy`,
`path`, `adaptive_trace`. `request_id` giống + body giống → replay; body khác → 409
`request_id_reused`. Một worker uvicorn (khoá theo tiến trình → 409 `attempt_busy`).

## 8. Trace (JSONL, một `run_id` cho mỗi lượt làm bài)
Trace UC-01 nằm riêng trong `runtime/traces/placement/`, chỉ đọc được qua
`GET /api/placement/attempts/{id}/trace` (409 khi bài còn mở). Các route trace chung
(`/api/srs/trace/{run_id}`, trace phiên Speaking, trace bài Writing) chỉ đọc thư mục cha nên không
bao giờ thấy `cluster_decided` (đúng/sai, accuracy, mức) của bài đang làm.
`run_started` (bank_version, số câu theo kỹ năng × mức, untagged/excluded), `human_input` (cổng,
loại hành động, xác nhận), `node_completed` (từng node), `cluster_decided`, `section_completed`,
`tool_completed` (`save_attempt`, `submit_section`), `model_*`, `schema_repair`,
`estimate_validated`, `guardrail`, `result_validated`, `run_completed`, `run_failed`,
`attempt_cancelled`. Không bao giờ ghi bài làm, câu trả lời, trích dẫn hay prompt.

## 9. Hướng dẫn gắn độ khó cho ngân hàng đề (việc của nhóm)
`data/bank/reading.json` và `listening.json` đã có mức `difficulty` **đề xuất, chưa duyệt**
(`difficulty_review.status = pending_human_review`; hồ sơ duyệt: `docs/bank/reading_listening_review.md`).
Quy tắc:
- Thêm `"difficulty": "low" | "mid" | "high"` cho từng câu hỏi, hoặc cho cả passage/script (câu
  hỏi ghi đè passage). Giá trị khác → 503 `placement_bank_invalid` (không âm thầm bỏ qua).
- Tối thiểu mỗi kỹ năng: low 5 / mid 10 / high 5 câu đủ điều kiện; khuyến nghị 10 / 15 / 10 để
  luôn chạy đủ 3 cụm.
- Đủ điều kiện: có `source`, `license`; loại câu: `multiple_choice`, `true_false_not_given`,
  `yes_no_not_given`, `short_answer`; câu có gắn mức phải có `answer_key` (với câu chọn: nằm trong `options`).
  Các loại câu `matching` và `multiple_select` (cần danh sách lựa chọn dùng chung của nhóm) **không** vào placement
  (lý do loại `unsupported_question_type`); chúng chỉ dùng cho thi thử UC-09. Quyết định này giữ placement không đổi UI/scorer
  và pool theo mức vẫn đủ (kiểm bởi `tests/test_placement_bank.py`). Lời chỉ dẫn của câu lấy từ `instruction` của nhóm
  (`question_groups`) khi câu không có `task_instruction`; câu `short_answer` trong note/table/flow chart được phục vụ như một câu
  đơn lẻ, nên `question_text` của chúng phải là câu tự đủ nghĩa chứa một chỗ trống. `accepted_answers` được `score_item` chấp nhận.
  Schema đầy đủ: `docs/bank/question-types.md`.
- Khi tắt bản nháp, loader đóng chặt (fail closed): chỉ phục vụ passage/script có cả
  `verification` và `difficulty_review` ở `status = "approved"` kèm `reviewer` và `reviewed_at`
  không rỗng (cùng quy tắc với ngân hàng Speaking `agent/bank.py`). Thiếu một trong hai, `status`
  khác, hoặc thiếu người/ngày duyệt → bản nháp: lý do loại `pending_human_review`
  (`verification`) hoặc `difficulty_pending_review` (`difficulty_review`). Khi bật bản nháp, các mục
  này được phục vụ.
- Listening cần `audio_url`: URL tuyệt đối `http(s)://…`, hoặc URL cùng origin
  `/api/placement/audio/<tên>.mp3` trỏ tới một tệp có thật trong `data/bank/audio/` (tên chỉ gồm
  `a-z 0-9 _ -`; tệp không tồn tại → lý do `missing_audio_file`; dạng khác → `missing_audio_url`).
  Route audio chỉ đọc thư mục đó và không bao giờ trả transcript.
- Cần ít nhất 1 đề Writing Task 2 và 1 bộ Speaking hợp lệ (đã có).

### Chạy thử với ngân hàng nháp
Cờ là `ALLOW_DRAFT_BANK` (`agent/bank.py`, đọc từ môi trường hoặc `.env`; **mặc định `1` khi
không đặt**, `.env.example` cũng ghi `1`).
- Chạy thử: đặt `ALLOW_DRAFT_BANK=1` trong `.env` (hoặc để trống), khởi động lại uvicorn. Với
  ngân hàng hiện tại, start trả 201; pool Reading 42 low / 40 mid / 17 high, Listening 17 / 18 / 15.
- Chỉ dùng mục đã duyệt: `ALLOW_DRAFT_BANK=0`. Hôm nay start trả 503 `placement_bank_insufficient`:
  thiếu cả 6 ô kỹ năng × mức, `excluded` liệt kê 8 mục `pending_human_review` và 6 bài Reading
  `difficulty_pending_review`.
- Huy hiệu nháp: khi pool Reading/Listening có bài chưa được duyệt đầy đủ (`verification` hoặc
  `difficulty_review` chưa `approved`), state và envelope có `draft_items: true` và giao diện hiện "Đề nháp — chưa được
  nhóm duyệt". `ALLOW_DRAFT_BANK` mặc định vẫn là `1`: rủi ro là người học thật có thể nhận câu chưa người duyệt; đặt `0`
  khi đã duyệt xong ngân hàng (hôm nay start sẽ trả 503).
- Cờ được kiểm tra ở mỗi lần start (khi `PlacementService` không đặt `allow_drafts`), nhưng sửa
  `.env` thì phải khởi động lại uvicorn vì `load_dotenv` không ghi đè biến đã nạp. Bài đang làm giữ
  nguyên bản chụp ngân hàng đề lúc bắt đầu.

## 10. Fixture, hồ sơ giả lập, quy trình duyệt nhãn
`evals/placement_fixtures.py` là ngân hàng tự viết, gắn nhãn TEST FIXTURE, `source:
"test_fixture"` (loader file thật từ chối nguồn này nên fixture không bao giờ tới người học).
14 hồ sơ (`evals/placement_profiles.py`, bài viết/câu nói tự viết trong
`evals/placement_profile_texts.py`) với band tham chiếu do tác giả dựng
(`label_meta.method = author_constructed`). Theo quy định 1.5.3, một thành viên khác cần duyệt
nhãn rồi điền `reviewer`/`reviewed_at`; tới lúc đó báo cáo ghi `labels_confirmed: false`.
Mô hình người học R/L: P(đúng) = 1/(1+e^(−1.5·(B − c))), c_low 4.5, c_mid 5.75, c_high 7.0.

## 11. Chạy
```
uv run pytest -q
uv run python -m evals.run --all              # 14 case UC-01 offline (gồm 1 case tấn công), không mạng
uv run python -m evals.placement_live --dry-run   # kiểm tra wiring live eval, không mạng
uv run python -m evals.placement_live             # tuỳ chọn: W/S với model thật
```
Kết quả offline hiện tại: R/L trong ±1.0 band ở 25/26 cặp (0.962). W/S offline dùng model kịch
bản nên chỉ kiểm tra luồng (`ws_plumbing_only: true`), không phải độ chính xác.

## 12. Giới hạn
Khoảng trống đã biết: khi audio Listening không phát được (mạng, tệp hỏng), backend không ghi nhận
lỗi kỹ thuật đó; người học chỉ có thể bỏ qua câu, và câu bỏ qua vẫn tính vào giới hạn 30 câu.
Trace của lượt làm bị xoá cùng `DELETE`, nhưng việc tự xoá sau 7 ngày hiện chỉ xoá dữ liệu SQLite,
chưa xoá tệp trace.
Tiêu đề bài nghe được bỏ nhãn "Section/Part N" trước khi gửi cho người học; `stimulus_id` và
`item_id` của 4 script mới (`ls-cooking-class`, `ls-river-volunteers`, `ls-metro-project`,
`ls-urban-heat` và các câu `…-q1`…) và tên tệp MP3 đã được đặt tên trung tính, không còn số Section.
`client_title` còn bỏ nhãn "Section 1 …" không dấu phân cách, "Part One — …" và "IELTS Section 2: …".
Chỉ là ước lượng; bảng band là heuristic, chưa đối chiếu với điểm thật; Speaking chỉ từ text,
không có phát âm; mẫu ngắn nên confidence của W/S tối đa `medium`; độ chính xác R/L đo trên
người học giả lập theo một mô hình đã nêu, không phải trên người thật; nhãn hồ sơ chưa duyệt.
Checkpointer lưu toàn bộ state ở mỗi checkpoint (gồm bản chụp ngân hàng đề của lượt làm), nên
mỗi lượt chiếm vài MB trong SQLite; dữ liệu tự xoá sau 7 ngày hoặc qua `DELETE`.

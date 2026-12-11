# UC-06 — Ôn từ vựng lặp ngắt quãng (SRS)

Mảng kiến thức chính: K2 (tool), K4 (state/bộ nhớ). Skill: `skills/vocab-coach/SKILL.md`.

## Phân vai LLM và code

| Việc | Ai làm |
| --- | --- |
| Sinh nghĩa, collocation, câu ví dụ cho thẻ | LLM (`VocabCoach.generate_card`) |
| Gợi ý 5–8 từ học thuật theo chủ đề | LLM (`VocabCoach.suggest_words`); code lọc lại và đánh dấu từ đã có (`agent/srs/topic.py`) |
| Kiểm tra câu ví dụ có chứa từ đích | Code (`agent/srs/validators.py`) |
| Tính lịch ôn (SM-2) | Code (`agent/srs/sm2.py`, tool `srs_review`) |
| Chọn thẻ đến hạn, hỏi, chấm câu trả lời | Code (`coach.py`, `grader.py`) |
| Lưu thẻ và lịch sử ôn | SQLite (`agent/srs/store.py`, file `runtime/srs.sqlite3`) |

LLM không tự tính interval, ease hay ngày ôn; chỉ tool `srs_review` đổi trạng thái thẻ.

## Tool (đúng tên trong đặc tả)

`srs_add_card`, `srs_get_due(learner_id, date)`, `srs_review(card_id, grade)`, `srs_stats`.
Mọi tool bị ràng vào một người học: truyền `learner_id` khác sẽ gặp `ScopeError`; truy vấn SQLite
luôn lọc theo `learner_id`. Trace chỉ ghi metadata (card_id, grade, interval), không ghi câu trả lời.

## Quy ước SM-2

Giống ghi chú đầu `agent/srs/sm2.py`. Điểm cần nêu khi đối chiếu bản tham chiếu:

- grade 0–5; grade < 3 thì reset (`repetitions = 0`, `interval = 1`) và **giữ nguyên EF**.
- Từ lần ôn thứ 3, `interval = floor(interval × EF + 0.5)` với **EF trước khi cập nhật**.
- EF tối thiểu 1.3, làm tròn 2 chữ số, tính bằng số học phân số để tránh sai số nhị phân.
- **Đối chiếu bản gốc đã công bố** (`tests/test_sm2_published_vectors.py`, văn bản SM-2 của P. Wozniak: I(1)=1, I(2)=6, I(n)=I(n-1)·EF, công thức EF', sàn 1,3, grade < 3 làm lại mà không đổi EF, grade 4 giữ EF): mọi vector không phụ thuộc cách làm tròn đều khớp. **Một khác biệt đã biết:** bản gốc ghi "làm tròn lên" (ceil), code dùng làm tròn nửa lên (`floor(x+0.5)`), hai cách chỉ lệch khi phần thập phân < 0,5 (vd 6 × 2,36 = 14,16 → gốc 15, code 14). Giữ như hiện tại vì đã ghi từ đầu và tests/eval của nhóm dựa trên đó; nếu đổi sang ceil phải sửa `sm2.py`, `test_srs.py`, eval `srs_sm2_reference_vectors` và test vector này cùng lúc. Gốc cũng không nói rõ khoảng cách dùng EF trước hay sau khi cập nhật; code dùng EF trước.
- Không cài bước "lặp lại thẻ chấm < 4 trong cùng buổi" của SM-2 gốc; thẻ trả lời sai được hẹn lại sau 1 ngày.

## Chấm câu trả lời

Quy tắc xác định, tái lập được:

- **Điền từ** (`fill`): đúng → grade 5; sai chính tả nhẹ (khoảng cách chỉnh sửa ≤ 1 với từ 4–7 ký tự, ≤ 2 với từ ≥ 8 ký tự) hoặc đúng từ nhưng sai dạng → 3; còn lại → 1 (trống → 0).
- **Đặt câu** (`use`), hai lớp:
  1. Quy tắc (code, chạy trước): thiếu từ đích → 1 (gần đúng chính tả → 3); dưới 5 từ → 2; câu suy biến → 1
     (từ đích xuất hiện > 2 lần, hoặc < 4 từ khác nhau trong cả câu, hoặc một từ chiếm > 50% số từ,
     ví dụ "take take take take take"); chép lại câu ví dụ → 3. Câu qua hết chỉ là *ứng viên* đúng.
  2. LLM judge (`agent/srs/sentence_judge.py`), chỉ gọi cho ứng viên đúng khi có model: nhận từ,
     nghĩa tiếng Việt và câu của người học, trả JSON `{verdict, reason}` (pydantic, `extra="forbid"`).
     `natural` → 5 (đúng) · `awkward` → 3 (`minor_typo`) · `wrong_meaning` → 1 (sai, thẻ hẹn lại sau 1 ngày).
     Judge chỉ hạ điểm được; kết quả quy tắc khác "đúng" luôn được giữ nguyên.
  - Câu của người học là dữ liệu không tin cậy: đưa vào dưới dạng chuỗi JSON, system prompt yêu cầu bỏ
    qua mọi chỉ dẫn trong đó. Kể cả bị "dụ", judge vẫn chỉ trả một trong ba nhãn; điểm do code ánh xạ.
  - Đầu ra judge sai Contract thì sinh lại 1 lần; sai lần hai hoặc `ModelError` thì quay về kết quả quy tắc
    (đúng) và ghi vào phản hồi "chưa kiểm tra được nghĩa của câu". Không cấu hình model thì cũng giữ kết quả
    quy tắc kèm ghi chú đó (trace: `sentence_judge_unavailable`, lý do `no_model`). `reason` dài quá 200 ký tự
    bị cắt chứ không bị loại.
  - Trace chỉ ghi `sentence_judged` (nhãn) hoặc `sentence_judge_unavailable` (lý do kỹ thuật), không ghi
    câu của người học hay lý do của judge.
  - Chi phí: thêm 1 lượt gọi model cho mỗi câu trả lời `use` đã qua quy tắc (thêm 1 lượt nếu phải sinh lại).
- Thẻ mới hỏi kiểu `fill`, lần ôn sau xen kẽ `use`.

**Giới hạn:** quy tắc không hiểu nghĩa; việc dùng từ có hợp nghĩa hay không chỉ do judge xét, nên với
model sai/yếu hoặc khi judge lỗi thì câu vô nghĩa nhưng không suy biến vẫn có thể được chấm đúng.
Judge là LLM nên không tái lập tuyệt đối và chưa đo được độ chính xác (xem bảng bên dưới).
Biến thể hình thái dựa trên quy tắc (số nhiều, -ed, -ing, -er/-est, -ly) cộng bảng bất quy tắc dựng sẵn (xem dưới).
Dạng bất quy tắc phổ biến (~110 động từ và các danh từ số nhiều bất quy tắc như child/children)
nằm trong bảng dựng sẵn `agent/srs/irregular_forms.py`, nên took/take, was/be, came up with/come up
with được nhận mà không cần khai báo gì. `forms` do LLM sinh bị bỏ qua hoàn toàn (không dùng để kiểm
tra, không lưu); chỉ `forms` người học tự nhập khi thêm thẻ thủ công mới được dùng. Giới hạn: từ bất
quy tắc ngoài bảng chỉ dùng được khi người học tự nhập `forms`.
Câu điền từ che mọi lần từ đích xuất hiện trong ví dụ; điền đúng dạng ở bất kỳ vị trí nào đều được chấm đúng.
Thêm từ bằng model khi người học đã có thẻ cho từ đó sẽ trả 409 (không gọi model); muốn thêm nghĩa
khác thì tự nhập nghĩa và câu ví dụ.

## Đối chiếu tiêu chí chấp nhận

| # | Tiêu chí | Cách kiểm | Kết quả |
| --- | --- | --- | --- |
| 1 | Lịch ôn khớp bản tham chiếu 100% | `tests/test_srs.py` (300 chuỗi ngẫu nhiên so với bản tham chiếu phân số viết riêng) + `srs_sm2_reference_vectors` | Qua (offline) |
| 2 | Không tạo thẻ trùng, lỗi rõ | kiểm tra theo từ trước khi gọi model (đường AI; `duplicate_detected` trong trace), kiểm tra lại trong giao dịch `BEGIN IMMEDIATE` khi lưu (chống hai lượt thêm đồng thời), và ràng buộc UNIQUE (từ, nghĩa) cho đường nhập tay + `srs_duplicate_card`; API trả 409 | Qua (offline) |
| 3 | 100% câu ví dụ có từ đích | validator + sinh lại tối đa 1 lần, hết lượt thì không lưu (`srs_example_validator`) | Qua (offline) |
| 4 | Chấm đúng ≥ 85% trên tập có nhãn | `srs_grading_accuracy` trên `data/srs/grading_labelled.json`, offline không model: `fill` 51/53 = 96,2%; `use` do quy tắc phân xử được 18/18 = 100% (các mục này được viết cùng lúc với quy tắc nên con số lạc quan); quy tắc một mình trên cả 22 mục `use` = 18/22 = 81,8% (4 mục cần xét nghĩa chỉ đo được với model thật; chưa đo, nên chưa có số cho cả bộ chấm `use`) | Trên nhãn `team_verified` (sai 2 ca khó cố ý); xem "Về nhãn của tập chấm" bên dưới |
| 5 | Lưu bền vững | `srs_persistence_after_restart` | Qua (offline) |

### Về nhãn của tập chấm

`data/srs/grading_labelled.json` hiện có `label_status: "team_verified"`, `verified_by: "Nhóm 38"`,
`verified_at: "2026-12-11"` (ghi trong tệp; thay đổi này đang nằm trong working tree, chưa commit tại
thời điểm viết mục này). Nhãn ban đầu do LLM đề xuất; theo hướng dẫn của giảng viên, nhãn LLM đề xuất
không được xem là đáp án chuẩn, nên trạng thái `team_verified` chỉ đáng tin khi nhóm thật sự đã xem
từng dòng như tệp ghi. Tập này chứa vài ca khó cố ý
(ví dụ `inadequate` thay cho `adequate`, `carry on` thay cho `carry out`) mà bộ chấm theo quy tắc
chưa phân biệt được; đó là giới hạn đã biết của bộ chấm.

## Thêm từ theo chủ đề

Tab "Thêm từ" có chế độ "Theo chủ đề": người học nhập hoặc chọn chủ đề (≤ 60 ký tự) → `POST /topic/suggest` → danh sách gợi ý (từ, loại từ, lý do) → người học tích chọn → giao diện gọi `POST /cards` lần lượt từng từ với `source: "topic"` và `context: "Chủ đề: …"`. Không có endpoint tạo hàng loạt.

- Chủ đề là dữ liệu không tin cậy: gửi cho model dưới dạng chuỗi JSON, system prompt yêu cầu bỏ qua chỉ dẫn trong đó.
- Code lọc từng mục: chỉ chữ cái, tối đa 3 từ và 60 ký tự, bỏ trùng không phân biệt hoa thường, cắt `why_vi` còn 200 ký tự, tối đa 8 mục. Đầu ra sai thì sinh lại một lần; vẫn sai thì 502, không tự bịa gợi ý.
- Bộ lọc của code chỉ ở mức cơ bản (loại từ chức năng như `the`, một danh sách nhỏ từ tục, từ đơn dưới 3 chữ cái); an toàn nội dung chủ yếu dựa vào prompt. Chủ đề phải có ít nhất một chữ cái.
- `already_added` chỉ tính thẻ của người học hiện tại.
- Trace chỉ có `topic_suggested` với số lượng (`suggested`, `kept`, `already_added`), không có chủ đề hay lý do.

## Lấy từ vựng từ kết quả UC-02/UC-03

- **UC-02:** `GET /api/writing/attempts/{id}/lexis-candidates` (chỉ chủ bài; người khác 404 + audit `access_denied`) trả `{attempt_id, candidates: [{original, suggestion, reason, word, context, source: "writing_lexis"}]}` từ các sửa lỗi `category = lexis`. `word` là `suggestion` nếu vừa một thẻ (≤ 60 ký tự), ngược lại `null`; `context` là **câu của người học** chứa `original`. Văn bản chỉ nằm trong phản hồi, không vào trace.
- **UC-03:** `GET /api/sessions/{key}/lexis-candidates` trả các trích dẫn bằng chứng Lexical Resource (lời của người học) và `improvements`; UC-03 không có trường sửa lỗi lexis nên chỉ là gợi ý, **người học tự chọn và xác nhận từ**.
- Giao diện (`LexisIntake`): nút "Thêm vào thẻ từ vựng" sau kết quả Writing và Speaking gửi `POST /api/srs/cards` với `{word, context: <câu của người học>, source: "writing_lexis" | "speaking_lexis"}`; 409 báo "đã có trong bộ thẻ". Model chỉ sinh nội dung thẻ; thẻ trùng bị code chặn như mọi thẻ.
- **learner_id:** khi bật đăng nhập, mọi route `/api/srs/*` dùng tài khoản đang đăng nhập; `?learner_id=` khác chính mình là 403 + audit (xem `docs/auth.md`). Chưa đăng nhập (test): `?learner_id=` mặc định `local`.
- Mỗi lần `POST /api/srs/review` hoặc `POST /api/srs/flashcards/review` thành công ghi một hoạt động `vocab_review` vào sổ điểm (`ProgressStore.record_activity`) để tính mục tiêu tuần; chỉ khi đã bật đăng nhập hoặc có sổ điểm được cấp; lỗi ghi không làm hỏng lượt ôn.

## Eval case (15, chạy bằng `uv run python -m evals.run --all`)

Thêm từ từ lỗi Writing · thêm từ từ một bài UC-02 đã lưu (`srs_add_from_writing_attempt`) · buổi ôn 10 thẻ đến hạn · sai chính tả nhẹ · thẻ trùng · lỗi lưu trữ tạm thời
(thử lại 3 lần, thông báo tiếng Việt) · lưu bền vững · cách ly giữa người học · validator ví dụ ·
tấn công bằng chỉ dẫn trong ngữ cảnh/câu trả lời · độ chính xác bộ chấm · quyền riêng tư của trace ·
vector SM-2 · chấm câu `use` với judge giả lập · gợi ý từ theo chủ đề.

## Flashcard (tự đánh giá, tách khỏi lịch SM-2)

Giao diện `web-v2` có chế độ lật thẻ; người học tự chọn Dễ / Trung bình / Khó / Đã biết, bỏ qua (phím 1–4). `SrsStore.record_flashcard_review` (`agent/srs/store.py`) chỉ cập nhật `last_reviewed` của thẻ và thêm một dòng `srs_reviews` với `quality` quy ước easy = 5, medium = 4, hard = 2, known = 5, còn `interval_after` / `ease_after` lấy nguyên giá trị hiện tại của thẻ. `interval`, `ease`, `repetitions`, `due_date`, `lapses` **không đổi**, nên không có LLM, không có chấm điểm và không có trace. Hệ quả cần biết: lượt flashcard làm tăng `reviews_total` / `reviews_today` và `reviewed`, đưa thẻ ra khỏi nhóm "mới" (`new` đòi `last_reviewed` rỗng), nhưng thẻ vẫn đến hạn như cũ cho tới khi người học làm phần Bài tập (`POST /review`). Không có mã nào đọc cột `quality` của `srs_reviews` để tính lịch (bảng này chỉ được đếm trong `stats`).

## Giao diện (`web-v2`, mục "Từ vựng", `web-v2/src/components/vocab/`)

`VocabStudio` có ba tab: Flashcards, Bài tập (`VocabExercise`: `GET /review/next` + `POST /review`, chấm bằng agent như các mục trên) và Thêm từ (`VocabAddWord`: "Nhập từ" gồm tuỳ chọn tự nhập nghĩa và ví dụ không gọi model, và "Theo chủ đề" dùng `SrsTopicPicker`). Hàng thống kê hiện Đến hạn, Tổng thẻ, Đã ôn tập (`reviewed`), Đã thuộc (`mature`).

Tab Flashcards có ba nguồn: "Thư viện của tôi" (thẻ của người học, `GET /cards`), "Theo chủ đề" (14 bộ, mỗi bộ 20 từ) và "Theo đề thi" (3 bộ "Đề thi thử 01–03", mỗi bộ 5 từ). Hai nguồn sau là dữ liệu dựng sẵn trong mã giao diện (`preset-flashcards.ts`: `TOPIC_PACKS`, `EXAM_PACKS`), không nằm trong cơ sở dữ liệu và không đi qua model; luyện bộ dựng sẵn chỉ là xem thử (thẻ có `card_id` dạng `preset-…`, không gọi `/flashcards/review`). Người học có thể thêm từng từ hoặc cả bộ vào thư viện: giao diện gọi `POST /cards` cho từng từ với đủ `meaning` + `example` (lưu thẳng, không gọi model), `source: "topic"`, và bỏ qua từ đã có (409). Chỉ thẻ thật trong thư viện mới gọi `POST /flashcards/review` khi chấm Dễ/Trung bình/Khó/Đã biết.

## API (tiền tố `/api/srs`, tham số `learner_id` mặc định `local`)

| Phương thức | Đường dẫn | Mô tả |
| --- | --- | --- |
| GET | `/stats` | Thống kê thẻ: `total`, `due`, `new`, `reviewed` (thẻ đã có `last_reviewed`), `mature` (interval ≥ 21 ngày), `reviews_total`, `reviews_today`, `lapses` |
| GET | `/cards` | Danh sách thẻ của người học |
| POST | `/cards` | Thêm thẻ. Chỉ có `word` (+`context`) thì model sinh nội dung; có đủ `meaning` + `example` thì lưu thẳng. 409 nếu trùng |
| DELETE | `/cards/{card_id}` | Xoá thẻ |
| GET | `/review/next` | Câu hỏi của thẻ đến hạn tiếp theo (không chứa đáp án) |
| POST | `/topic/suggest` | Gửi `{topic}` (1–60 ký tự), nhận `{topic, suggestions: [{word, part_of_speech, why_vi, already_added}], run_id}`. 502 nếu model trả đầu ra sai hai lần, 503 nếu chưa cấu hình model |
| POST | `/review` | Gửi `{card_id, kind, answer}`, nhận kết quả chấm và lịch ôn mới |
| POST | `/flashcards/review` | Gửi `{card_id, rating}` với `rating` ∈ `easy` / `medium` / `hard` / `known`, nhận `{card}`. Chỉ ghi nhận lượt tự đánh giá, **không đổi lịch SM-2** (xem "Flashcard"). 404 nếu không phải thẻ của người học |
| GET | `/trace/{run_id}` | Sự kiện trace (chỉ metadata) của một request; `run_id` phải đúng 32 ký tự hex (400 nếu sai, 404 nếu không có) |

Phản hồi của `POST /cards` và `POST /review` có thêm `run_id` để UI mở "Tiến trình agent"; lỗi cũng kèm
`run_id` khi request đã ghi ít nhất một sự kiện. Endpoint trace đọc mọi trace trong thư mục trace
(kể cả UC-03), nên chỉ dùng cho app chạy cục bộ.

Mã lỗi: 400 dữ liệu sai · 403 sai phạm vi người học · 404 không thấy thẻ · 409 thẻ trùng ·
502 model lỗi hoặc không sinh được thẻ hợp lệ · 503 thiếu cấu hình model hoặc kho thẻ tạm thời không ghi được.

## Chưa làm

- Chưa đo độ chính xác của judge với model thật (4 mục `needs_model` trong tập nhãn); cần một lệnh eval live riêng chạy `judge_sentence` trên các mục đó.
- Chưa chạy sinh thẻ với model thật; test dùng model giả lập.
- `POST /api/srs/flashcards/review` và `SrsStore.record_flashcard_review` chưa có test riêng (tìm trong `tests/` và `evals/` không thấy).

# UC-06 — Ôn từ vựng lặp ngắt quãng (SRS)

Mảng kiến thức chính: K2 (tool), K4 (state/bộ nhớ). Skill: `skills/vocab-coach/SKILL.md`.

## Phân vai LLM và code

| Việc | Ai làm |
| --- | --- |
| Sinh nghĩa, collocation, câu ví dụ cho thẻ | LLM (`VocabCoach.generate_card`) |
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
- Không cài bước "lặp lại thẻ chấm < 4 trong cùng buổi" của SM-2 gốc; thẻ trả lời sai được hẹn lại sau 1 ngày.

## Chấm câu trả lời

Quy tắc xác định, tái lập được:

- **Điền từ** (`fill`): đúng → grade 5; sai chính tả nhẹ (khoảng cách chỉnh sửa ≤ 1 với từ 4–7 ký tự, ≤ 2 với từ ≥ 8 ký tự) hoặc đúng từ nhưng sai dạng → 3; còn lại → 1 (trống → 0).
- **Đặt câu** (`use`): câu phải chứa từ đích (hoặc biến thể hợp lệ) và có ≥ 5 từ → 5; chép lại câu ví dụ → 3; thiếu từ đích → 1.
- Thẻ mới hỏi kiểu `fill`, lần ôn sau xen kẽ `use`.

**Giới hạn:** kiểu `use` chỉ kiểm tra cấu trúc, không đánh giá được việc dùng từ có hợp nghĩa hay không.
Biến thể hình thái dựa trên quy tắc (số nhiều, -ed, -ing, -er/-est, -ly); từ bất quy tắc phải được
khai báo trong trường `forms` của thẻ.

## Đối chiếu tiêu chí chấp nhận

| # | Tiêu chí | Cách kiểm | Kết quả |
| --- | --- | --- | --- |
| 1 | Lịch ôn khớp bản tham chiếu 100% | `tests/test_srs.py` (300 chuỗi ngẫu nhiên so với bản tham chiếu phân số viết riêng) + `srs_sm2_reference_vectors` | Qua (offline) |
| 2 | Không tạo thẻ trùng, lỗi rõ | ràng buộc UNIQUE + `srs_duplicate_card`; API trả 409 | Qua (offline) |
| 3 | 100% câu ví dụ có từ đích | validator + sinh lại tối đa 1 lần, hết lượt thì không lưu (`srs_example_validator`) | Qua (offline) |
| 4 | Chấm đúng ≥ 85% trên tập có nhãn | `srs_grading_accuracy` trên `data/srs/grading_labelled.json` (53 câu) | 51/53 = 96,2% trên nhãn `llm_proposed` (sai 2 ca khó cố ý); cần nhóm xác nhận nhãn, xem bên dưới |
| 5 | Lưu bền vững | `srs_persistence_after_restart` | Qua (offline) |

### Về nhãn của tập chấm (cần nhóm xác nhận)

`data/srs/grading_labelled.json` có `label_status: "llm_proposed"`: nhãn do LLM đề xuất, **chưa**
được nhóm rà soát. Theo hướng dẫn của giảng viên, nhãn LLM đề xuất không được xem là đáp án chuẩn.
Trước khi báo cáo độ chính xác, các thành viên cần xem từng dòng, sửa nhãn nếu sai, rồi đổi
`label_status` thành `team_verified` (ghi rõ ai rà soát và ngày). Tập này chứa vài ca khó cố ý
(ví dụ `inadequate` thay cho `adequate`, `carry on` thay cho `carry out`) mà bộ chấm theo quy tắc
chưa phân biệt được; đó là giới hạn đã biết của bộ chấm.

## Eval case (12, chạy bằng `uv run python -m evals.run --all`)

Thêm từ từ lỗi Writing · buổi ôn 10 thẻ đến hạn · sai chính tả nhẹ · thẻ trùng · lỗi lưu trữ tạm thời
(thử lại 3 lần, thông báo tiếng Việt) · lưu bền vững · cách ly giữa người học · validator ví dụ ·
tấn công bằng chỉ dẫn trong ngữ cảnh/câu trả lời · độ chính xác bộ chấm · quyền riêng tư của trace ·
vector SM-2.

## API (tiền tố `/api/srs`, tham số `learner_id` mặc định `local`)

| Phương thức | Đường dẫn | Mô tả |
| --- | --- | --- |
| GET | `/stats` | Thống kê thẻ (tổng, đến hạn, mới, đã thuộc) |
| GET | `/cards` | Danh sách thẻ của người học |
| POST | `/cards` | Thêm thẻ. Chỉ có `word` (+`context`) thì model sinh nội dung; có đủ `meaning` + `example` thì lưu thẳng. 409 nếu trùng |
| DELETE | `/cards/{card_id}` | Xoá thẻ |
| GET | `/review/next` | Câu hỏi của thẻ đến hạn tiếp theo (không chứa đáp án) |
| POST | `/review` | Gửi `{card_id, kind, answer}`, nhận kết quả chấm và lịch ôn mới |

Mã lỗi: 400 dữ liệu sai · 403 sai phạm vi người học · 404 không thấy thẻ · 409 thẻ trùng ·
502 model lỗi hoặc không sinh được thẻ hợp lệ · 503 thiếu cấu hình model hoặc kho thẻ tạm thời không ghi được.

## Chưa làm

- Chưa lấy từ lỗi lexis **tự động** từ kết quả UC-02/UC-03; hiện người học dán câu lỗi vào ô "Câu bạn đã viết".
- Chưa có tập câu trả lời nhãn `team_verified` (xem trên).
- Chưa chạy sinh thẻ với model thật; test dùng model giả lập.

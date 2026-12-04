# Dạng câu hỏi Reading/Listening và bộ đề thi thử (schema cho người soạn nội dung)

Áp dụng cho `data/bank/reading.json`, `data/bank/listening.json` và `data/bank/mock_papers.json`. Code đọc: `agent/question_groups.py`
(schema nhóm câu), `agent/mock_manifest.py` (bộ đề), `agent/mock_scoring.py` (chấm), `scripts/validate_bank.py` (kiểm).
Chạy `uv run python scripts/validate_bank.py` sau mỗi lần sửa: 0 vi phạm mới được coi là xong. Nội dung do nhóm tự viết, bắt chước
**định dạng** IELTS (lời chỉ dẫn lấy từ trang chính thức ielts.org / British Council / IDP), không chép đề, bài, transcript của
Cambridge, sách luyện thi hay khóa trả phí. Mục mới: `source = llm_generated`, `license = CC-BY-4.0`, `verification.status =
pending_human_review` (không tự đặt `approved`).

## 1. Cấu trúc một mục

Giữ nguyên các trường cũ (`item_id`, `skill`, `topic`, `passage` | `transcript`, `source`, `license`, ..., `questions`). Thêm
**`question_groups`**: bắt buộc, phủ đúng một lần mọi câu của `questions`, theo thứ tự, liên tục.

- `questions`: danh sách phẳng, **mỗi phần tử là một số câu** (một ô điền, một lựa chọn). Thứ tự = thứ tự làm bài/nghe.
- `question_groups[]`: một nhóm = một khối "Questions a–b" có chung lời chỉ dẫn và cách hiển thị. Đánh số "a–b" do code tính từ vị
  trí trong đề (đừng viết số câu vào `instruction`).

### Nhóm (`question_groups[i]`)
| Trường | Bắt buộc | Ý nghĩa |
|---|---|---|
| `group_id` | có | duy nhất trong mục, nên có tiền tố mục (`rd-x-g1`) |
| `type` | có | một trong bảng mục 2 |
| `instruction` | có | lời chỉ dẫn nguyên văn kiểu IELTS, `\n` là xuống dòng. Chuỗi "ONE/TWO/THREE/FOUR WORD(S)" phải khớp `word_limit` của mọi câu (validator kiểm) |
| `question_ids` | có | các `question_id` liên tiếp thuộc nhóm |
| `options` | tuỳ dạng | `[{"label": "A", "text": "..."}]`, nhãn duy nhất. Dùng cho matching, choose-N, summary có box |
| `options_title` | không | "List of Headings", "List of Researchers", "Words"... |
| `reuse` | matching | `true` nếu một nhãn được dùng nhiều lần (ghi thêm "NB You may use any letter more than once." trong `instruction`); `false` thì khoá phải khác nhau |
| `choose` | choose-N | số lựa chọn cần chọn = số câu của nhóm (2 hoặc 3) |
| `template` | các dạng completion có bố cục | xem mục 3 |

### Câu (`questions[i]`)
| Trường | Ý nghĩa |
|---|---|
| `question_id` | duy nhất toàn ngân hàng, giữ ổn định (bài làm đã lưu tham chiếu) |
| `question_type` | `multiple_choice` · `true_false_not_given` · `yes_no_not_given` · `short_answer` · `matching` · `multiple_select` |
| `question_text` | đề của câu. Completion: **một câu tự đủ nghĩa chứa đúng một chỗ trống `______`** (placement còn dùng nó như câu đơn lẻ) trừ `short_answer_questions` |
| `answer_key` | khoá. MCQ/TFNG/YNNG: nguyên văn một phần tử `options` (MCQ: gồm tiền tố "B. "). matching, multiple_select: **nhãn** (`iv`, `C`). short_answer: chữ trong bài/transcript |
| `accepted_answers` | tuỳ chọn, các đáp án thay thế được chấp nhận (mỗi cái ≤ `word_limit`). Chữ số và chữ cái số đã tự quy đổi (`twelve` = `12`), hoa/thường và khoảng trắng bỏ qua, nên **không** liệt kê những biến thể đó |
| `word_limit` | số nguyên ≥ 1, bắt buộc với `short_answer` (so số từ người học gõ; số đếm là 1 từ) |
| `options` | MCQ: 3–4 lựa chọn khác nhau ("A. ..."). TFNG: `["True","False","Not Given"]`. YNNG: `["Yes","No","Not Given"]` |
| `evidence_span` | trích **nguyên văn** (khớp không phân biệt hoa/thường, `...` nối các đoạn) từ bài/transcript; NOT GIVEN để rỗng. Completion: span phải chứa đáp án |
| `explanation` | giải thích ngắn (không bao giờ gửi cho học viên) |
| `difficulty` | tuỳ chọn `low|mid|high`; câu không có mức (và mục không có `difficulty`) **không** vào placement |

## 2. Các dạng nhóm

| `type` | Skill | `question_type` của câu | Hiển thị / cách trả lời | Ví dụ lời chỉ dẫn (rút gọn) |
|---|---|---|---|---|
| `true_false_not_given` | R | `true_false_not_given` | radio 3 lựa chọn | "Do the following statements agree with the information given in the passage? Write TRUE if ... FALSE if ... NOT GIVEN if ..." |
| `yes_no_not_given` | R | `yes_no_not_given` | radio | "... agree with the views of the writer ... YES / NO / NOT GIVEN" |
| `multiple_choice` | R, L | `multiple_choice` | radio | "Choose the correct letter, A, B, C or D." |
| `multiple_choice_multi` | R, L | `multiple_select` × `choose` | checkbox, chọn tối đa `choose`; chấm **không theo thứ tự** | "Choose TWO letters, A–E." |
| `matching_headings` | R | `matching` | box tiêu đề + select i–x; nhiều tiêu đề hơn đoạn, mỗi nhãn dùng một lần | "Choose the correct heading for paragraphs ... from the list of headings below." |
| `matching_information` | R | `matching` | select chữ đoạn; nhãn được lặp (`reuse: true`) | "Which paragraph contains the following information? ... NB You may use any letter more than once." |
| `matching_features` | R, L | `matching` | box người/niên đại + select | "Match each statement with the correct researcher, A, B or C." |
| `matching_sentence_endings` | R | `matching` | `question_text` = phần đầu câu; box các vế sau | "Complete each sentence with the correct ending, A–F, below." |
| `matching` | L | `matching` | box lựa chọn + select | "Choose THREE answers from the box and write the correct letter..." |
| `sentence_completion` | R, L | `short_answer` | mỗi câu một dòng có ô điền | "Complete the sentences below. Choose NO MORE THAN TWO WORDS from the passage for each answer." |
| `short_answer_questions` | R, L | `short_answer` | câu hỏi + ô điền (không cần `______`) | "Answer the questions below. ..." |
| `summary_completion` | R, L | `short_answer` (từ trong bài) hoặc `matching` (chọn từ **box** A–H, `options` + khoá nhãn) | đoạn tóm tắt có ô | "Complete the summary below. ..." / "... using the list of words, A–H, in the box below." |
| `note_completion` | R, L | `short_answer` | ghi chú có tiêu đề, gạch đầu dòng | "Complete the notes below. ..." |
| `form_completion` | L | `short_answer` | biểu mẫu (cùng bố cục với note) | "Complete the booking form. Write ONE WORD AND/OR A NUMBER for each answer." |
| `table_completion` | R, L | `short_answer` | bảng | "Complete the table below. ..." |
| `flow_chart_completion` | R, L | `short_answer` | các khung nối bằng mũi tên | "Complete the flow chart below. ..." |

`summary_completion`, `note_completion`, `form_completion`, `table_completion`, `flow_chart_completion` **bắt buộc** có `template`;
các dạng còn lại **không** có. Ngoài phạm vi (cần hình ảnh): plan/map/diagram labelling (Listening) và diagram label completion
(Reading). Không hỗ trợ đáp án "in either order" cho ô điền (choose-N là dạng duy nhất chấm không theo thứ tự).

## 3. `template` (bố cục completion)

Mỗi ô điền là `{question_id}` đặt trong chuỗi; mỗi `question_id` của nhóm xuất hiện **đúng một lần** (validator kiểm).
Đúng một trong ba dạng:
```json
"template": {"title": "The silkworm", "lines": ["# Heading", "- Egg: about the size of a {rd-silk-13-q4}", "plain text {rd-silk-13-q5}"]}
"template": {"title": "Types of silk", "columns": ["Type", "Raw material"], "rows": [["Wild silk", "Larvae that feed on {rd-silk-13-q7}"]]}
"template": {"title": "Preparing the silk thread", "steps": ["Cocoons are heated with {rd-silk-13-q9}", "..."]}
```
`lines`: dòng bắt đầu `# ` là tiêu đề nhỏ, `- ` là gạch đầu dòng; summary dùng một dòng dài. Summary có box: nhóm có `options`
và các câu là `matching`; ô điền hiện dưới dạng select.

## 4. Ví dụ JSON (rút từ ngân hàng)

Matching headings (`rd-green-roofs-11`): câu `{"question_id":"rd-green-roofs-11-q1","question_type":"matching","question_text":"Paragraph B","answer_key":"iv","evidence_span":"the effect is largest on hot, dry days and smallest in damp, cloudy weather","explanation":"..."}` và nhóm
`{"group_id":"rd-green-roofs-11-g1","type":"matching_headings","question_ids":[...q1..q4],"instruction":"The passage has seven paragraphs, A–G.\nChoose the correct heading ...","options_title":"List of Headings","options":[{"label":"i","text":"Is the higher cost worth paying?"},...],"reuse":false}`.

Choose TWO: hai câu `multiple_select`, **cùng `question_text`**, mỗi câu `answer_key` là một nhãn đúng (`"A"`, `"C"`), nhóm
`{"type":"multiple_choice_multi","choose":2,"options":[{"label":"A","text":"..."},...5 nhãn],"instruction":"Choose TWO letters, A–E."}`.
Người học có thể chọn theo thứ tự nào cũng được: mỗi chữ đúng được 1 điểm, một chữ không tính hai lần.

Completion có từ thay thế: `{"question_type":"short_answer","answer_key":"waterproof membrane","accepted_answers":["membrane"],"word_limit":2,...}`.

Yes/No/Not Given, matching features, sentence endings, summary box, note/table/flow chart: xem `rd-green-roofs-11`, `rd-wayfinding-12`,
`rd-silk-13`, `ls-campus-bikes` (mẫu của mọi dạng mới).

## 5. Bộ đề (`data/bank/mock_papers.json`)
```json
{"version": 1, "papers": [{"number": 1, "status": "ready",
  "reading": ["rd-...", "rd-...", "rd-..."],
  "listening": ["ls-part1", "ls-part2", "ls-part3", "ls-part4"],
  "writing": {"task1": "wt1-...", "task2": "wt2-..."}, "speaking": "sp-..."}]}
```
- `reading`: tối đa 3 bài, mỗi bài 8–14 câu, **tổng đúng 40**. `listening`: đúng 4 ô theo thứ tự part (`null` = còn phải soạn); mục ở ô *k*
  phải có `mock_listening_part == k` (1 hội thoại đời thường, 2 độc thoại đời thường, 3 thảo luận học thuật, 4 bài giảng), `audio_url`,
  đúng 10 câu (tổng 40) và topic bắt đầu "Section k — ".
- Writing: `task1` trỏ mục `task_type: task1`, `task2` trỏ `task2`; Task 1 nên khác dạng giữa các đề (biểu đồ / bản đồ / quy trình).
- **Không mục nào xuất hiện hai lần trong toàn manifest** (kể cả Writing/Speaking).
- `status: "draft"` = đang soạn, không mở thi (API trả 409, danh sách đề hiện "Đang soạn"); `"ready"` chỉ khi validator báo đủ. Code
  tự tính lại: manifest "ready" mà thiếu nội dung là vi phạm. `ALLOW_DRAFT_BANK=0` chặn mục chưa duyệt.
- Đề đã lưu giữ bản sao `paper` riêng trong DB nên đổi manifest không làm hỏng đề đang làm dở.

## 6. Checklist soạn một đề
1. Reading: 3 bài 600–900 từ (không tính tiêu đề và nhãn đoạn A, B, ...), tổng 40 câu, mỗi bài ≥ 3 dạng nhóm; câu hỏi theo thứ tự xuất hiện
   trong bài (trừ matching headings/information); độ khó tăng dần Passage 1 → 3.
2. Listening: 4 script 400–700 từ (không tính nhãn người nói `NAME:`), mỗi script 10 câu, đủ part 1–4; giọng đọc khai báo trong `VOICES` của
   `scripts/generate_listening_audio.py`, sinh mp3 bằng `uv run --with lameenc python scripts/generate_listening_audio.py <item_id>`; trong đề
   cả 4 phần có tối thiểu: form/note/table completion, MCQ 1 đáp án, choose TWO, matching, sentence completion hoặc short answer.
3. Mỗi nhóm: `instruction` nguyên văn IELTS, `word_limit` khớp lời chỉ dẫn, đáp án có trong văn bản đúng nguyên văn (và nằm trong `evidence_span`).
4. `accepted_answers` cho mọi đáp án có hai cách viết hợp lý (ngoài chữ số/chữ cái, hoa/thường); câu có hai đáp án ngang nhau thì viết lại câu.
5. Mọi mục: `source`, `license`, `author`, `created_at`, `verification` (pending), `difficulty_review` (pending), `target_band`; bài lấy từ nguồn mở thì
   thêm `source_url` + `attribution`.
6. Giải **mù** đáp án bằng người/agent khác (không thấy `answer_key`), ghi kết quả vào báo cáo; chỉnh tới khi khớp.
7. Thêm mục vào `mock_papers.json`, chạy `uv run python scripts/validate_bank.py`, `uv run pytest -q -p no:cacheprovider`, đặt `status: "ready"` khi hết mục `missing`.

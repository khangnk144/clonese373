# Nhật ký thay đổi dữ liệu — 2026-11-28 (agent D)

Phạm vi: kiểm kê toàn bộ bank theo đề bài (1.5, 2.1–2.4) bằng `scripts/validate_bank.py`. Không thêm điểm chuẩn
nào; mọi nhãn người chấm còn `null`/`awaiting_teacher`. Giá trị cũ được ghi lại nguyên văn bên dưới.

## 1. `data/bank/reading.json`

| Mục | Thay đổi |
|---|---|
| `rd-global-warming-02`, `rd-gothic-evo-03`, `rd-chocolate-04`, `rd-ai-evo-05`, `rd-egypt-06`, `rd-sleep-07` | `source`: "Provided Text" / "Provided Text / Simple English Wikipedia Adaptation" → `open_license`. `license`: "CC BY-SA 3.0" → `CC-BY-SA-4.0`. Thêm `source_url` (bài Simple English Wikipedia tương ứng) và `attribution` (tên bài, "Simple English Wikipedia contributors", giấy phép, thay đổi, nhom-38, share-alike). |
| `rd-egypt-06` | Thêm đoạn F (religion/society, ~110 từ, phỏng theo bài "Ancient Egypt": thờ nhiều thần, pharaoh là thần, ướp xác, đền thờ làm hành chính và giáo dục, Ebers Papyrus, Story of Sinuhe). Số từ thân bài 553 → 663. Không câu hỏi nào đổi; đoạn A–E giữ nguyên nên mọi `evidence_span`/`answer_key` còn khớp. |
| `rd-chocolate-04`, `rd-sleep-07`, `rd-mekong-subsidence-10` | 14 → 13 câu (xem mục 3). |
| Các câu NOT GIVEN có `evidence_span` | Đặt `evidence_span` = "" (quy tắc: câu NOT GIVEN không có đoạn xác nhận/phủ nhận). Giá trị cũ ở mục 4. `explanation` giữ nguyên. |
| `rd-gothic-evo-03` / `rd-gothic3-q5` | Sửa `evidence_span` cho nguyên văn (cũ có `[the pointed arch]` chèn tay và dấu `...` cuối). |

## 2. `data/bank/listening.json`

| Mục | Thay đổi |
|---|---|
| `ls-teens-english` | `source` cũ: `VOA Learning English (Dan Novak, 2024-03-12) — https://learningenglish.voanews.com/a/study-looks-at-how-15-year-olds-learn-english/7514595.html` → `open_license` + `source_url` + `attribution`; `license` "Public Domain" → `Public-Domain` (không loader nào so khớp chuỗi cũ). Transcript 723 → 677 từ bằng cách bỏ nguyên một đoạn (xem mục 4); không `evidence_span` nào bị ảnh hưởng. Thêm `audio_note`: audio VOA gốc dài hơn transcript. |
| `ls-cooking-class-q4` | `evidence_span` "me and my sister." → "So it's just two: me and my sister." (đoạn trích phải chứa đáp án `2`). |

## 3. Câu hỏi đã bỏ (nguyên văn)

`rd-choc-q12` (short_answer, mid; trùng ý với `rd-choc-q4` và `rd-choc-q11` cùng một câu gốc):
```json
{"question_id": "rd-choc-q12", "question_type": "short_answer", "difficulty": "mid", "question_text": "To neutralize acidity, manufacturers treat Dutch-process cocoa with ______.", "word_limit": 2, "answer_key": "alkali", "evidence_span": "This powder comes in two main forms: natural cocoa, which retains its natural acidity, and Dutch-process cocoa, which is treated with alkali to neutralize acidity, resulting in a milder taste and darker color.", "explanation": "The passage states: This powder comes in two main forms: natural cocoa, which retains its natural acidity, and Dutch-process cocoa, which is treated with alkali to neutralize acidity, resulting in a milder taste and darker color.", "task_instruction": "Complete the sentences. Choose NO MORE THAN TWO WORDS from the passage for each answer."}
```
`rd-sleep-q9` (true_false_not_given, low; câu tuyệt đối "exactly the same" quá dễ đoán, mức low đã dư):
```json
{"question_id": "rd-sleep-q9", "question_type": "true_false_not_given", "difficulty": "low", "question_text": "Adolescents require exactly the same amount of daily sleep as adults do.", "options": ["True", "False", "Not Given"], "answer_key": "False", "evidence_span": "...adolescents need approximately 9 to 11 hours, and adults generally function optimally on 7 to 9 hours.", "explanation": "Paragraph D provides different sleep requirements: 9 to 11 hours for adolescents versus 7 to 9 hours for adults."}
```
`rd-mk10-q14` (short_answer, mid; trùng câu hỏi MC `rd-mk10-q9` về cùng câu cuối bài):
```json
{"question_id": "rd-mk10-q14", "question_type": "short_answer", "difficulty": "mid", "question_text": "The writer concludes that the future height of the delta depends largely on ______ made locally.", "word_limit": 2, "answer_key": "choices", "evidence_span": "What is clear is that the future height of the delta will be decided, in large part, by choices made on the delta itself.", "explanation": "The passage states: What is clear is that the future height of the delta will be decided, in large part, by choices made on the delta itself.", "task_instruction": "Complete the sentences. Choose NO MORE THAN TWO WORDS from the passage for each answer."}
```
`question_id` còn lại không đánh số lại (id ổn định cho lịch sử làm bài).

## 4. Giá trị cũ khác

`evidence_span` cũ của các câu NOT GIVEN (đã đặt thành ""):
- `rd-gw2-q9`: `In the Paris Agreement, almost all countries agreed to keep temperature rise below 2 °C...`
- `rd-choc-q8`: `Conversely, white chocolate contains no chocolate liquor at all, relying entirely on cocoa butter mixed with sugar, milk, and vanilla.`
- `rd-sleep-q10`: `Clinical pathologies, such as insomnia... sleep apnea... and narcolepsy... severely diminish quality of life.`
- `rd-cg8-q3`: `The work was carried out mainly by members of the city's youth volunteer brigades, who lived in simple camps on the mudflats and planted seedlings by hand.`
- `rd-pv9-q4`: `For migrants arriving from the countryside without formal qualifications, a mobile stall may be the most realistic route into the urban economy.`
- `rd-mk10-q4`: `Researchers disagree about the precise contribution of each, but there is broad agreement that the amount of sediment reaching the delta today is substantially lower than it was in the past.`

`rd-gothic3-q5` cũ: `This innovation [the pointed arch], along with the "flying buttress," allowed for profound structural changes... Gothic buildings could afford thinner walls, much larger windows...`

Đoạn đã cắt khỏi `ls-teens-english` (đoạn thứ 10 của transcript, 46 từ):
> “They think they know it better than I do because they use it in computer games and it’s present in their lives all the time,” the teacher said. “They think they don’t have to listen to me in English classes, I feel that is a challenge.

## 5. Mã nguồn đổi theo dữ liệu

- `agent/mock_exam.py`: `build_paper` không còn đòi đúng 40 câu Reading; mỗi bài đọc phải có 8–13 câu (đề 3 bài = 24–39 câu). Điểm band Reading vẫn là `round_half(9 × đúng / số câu thực tế)` (tuyến tính). Hiện mỗi đề Reading có 39 câu. Giao diện lấy số câu từ `questions` nên không cần đổi.
- `tests/test_mock_reading_groups.py`: bỏ giả định 40 câu, đổi dải số câu nhóm, thêm test 3 bài × 8–13 câu và test quy đổi band theo số câu thực tế.

## 6. File mới

`scripts/validate_bank.py`, `tests/test_bank_rules.py`, `docs/bank/validation-report.md`,
`evals/benchmark_writing.py`, `evals/benchmark_speaking.py`, `tests/test_benchmarks.py`,
`evals/benchmarks/writing/{README.md,teacher_scoring_template.csv}`, `evals/benchmarks/speaking/{transcripts.json,README.md,teacher_scoring_template.csv}`,
`data/demo/history.json`, `tests/test_demo_history.py`.
`evals/benchmarks/writing/records.json`: thêm `task_type` (suy ra từ đề), `source_dataset`, `source_url`, `license`, `label_source`, `label_status = external_unverified`, `rater`, `label_url`; các trường cũ giữ nguyên, không điền điểm tiêu chí.

## 7. Việc còn lại cho người

- `reviewed_at` của `writing.json`/`speaking.json` ghi "10/12/2026" (dd/mm hay mm/dd chưa rõ; nếu dd/mm thì là ngày tương lai, nếu mm/dd thì trước `created_at` của speaking). Người duyệt (Tran Bao Ngoc) cần xác nhận lại ngày; agent D không sửa thay.
- Mọi mục `llm_generated` (3 bài Reading 08–10 và 4 script Listening) còn `pending_human_review`.

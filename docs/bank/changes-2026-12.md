# Nhật ký thay đổi dữ liệu — 2026-12-04 (rà soát định dạng IELTS + kiểm đáp án)

Phạm vi: `data/bank/reading.json`, `data/bank/listening.json`. Không sửa `writing.json`, `speaking.json`, code hay test.
Báo cáo đầy đủ (nguồn tham khảo định dạng, bảng giải mù từng câu, gợi ý cho mục đã duyệt):
`plans/reports/data-audit-2026-12-04.md`.

Cách kiểm: 167 câu R/L được một agent độc lập giải **mù** (không thấy `answer_key`), rồi so với khoá đã lưu và chấm lại
bằng `agent/placement/scoring.py::score_item`. Kết quả: 0 khoá sai; 11 câu có hai đáp án hợp lý / định dạng sai / thông
tin lỗi thời được sửa dưới đây; các câu sửa được giải mù lại lần hai và khớp khoá mới. Nội dung mới đều do nhóm tự viết,
chỉ bắt chước định dạng đề IELTS; không chép đề/bài/transcript nào của Cambridge hay sách luyện thi.

Mọi mục bị sửa có thêm `revision_log` (ngày, người sửa, tóm tắt, trỏ về file này). `question_id` giữ nguyên.

## 1. Mục đã duyệt bị mở lại duyệt (`verification` → `pending_human_review`)

Ba bài sau từng có `verification = {"status": "approved", "reviewer": "Tran Bao Ngoc", "reviewed_at": "2026-11-13"}`.
Giá trị đó được giữ nguyên ở `verification.previous_approval`; thêm `reopened_at = "2026-12-04"` và
`reopened_reason`. Nhóm cần duyệt lại nội dung mới rồi mới đặt lại `approved`.

| Câu / đoạn | Cũ (nguyên văn) | Mới | Lý do + bằng chứng |
|---|---|---|---|
| `rd-gothic3-q7` (TFNG, khoá giữ `Not Given`) | The Germanic people known as the Goths were the original inventors of the pointed arch. | The Goths left the area near the lower Vistula river because of wars with the Romans. | Câu cũ có thể bảo vệ cả False: đoạn A/B/E nói phong cách khởi nguồn ở Pháp thế kỷ 12 và tên "Gothic" chỉ là lời chê ("used during the Renaissance as an insult"). Câu mới: đoạn B chỉ nói người Goth "living near the lower Vistula river", không nói họ rời đi hay vì sao. |
| `rd-gothic3-q11` (khoá giữ `French Style`) | Before it became known as Gothic, the style exemplified by Suger’s church was called the ______. | Before it became known as Gothic, the style was called “Opus Francigenum”, meaning “the ______”. | Hai đáp án hợp lệ, đều ≤ 2 từ trong bài: "the French Style" (Opus Francigenum). Scorer chỉ nhận một chuỗi. |
| `rd-chocolate-04`, đoạn A | the cacao tree's seeds were first harvested for human consumption approximately two thousand years ago | the cacao tree's seeds have been harvested for human consumption for several thousand years | Tự mâu thuẫn với câu sau cùng đoạn ("as early as 1750 BC", tức ~3.775 năm). Lỗi có từ bài nguồn Simple English Wikipedia ("about two thousand years ago"). Không câu hỏi nào dùng câu này. |
| `rd-choc-q11` | `Natural cocoa retains its ______.` · key `natural acidity` · evidence "This powder comes in two main forms: natural cocoa, which retains its natural acidity, and Dutch-process cocoa, …" | `Cocoa powder consists of the solids that remain after cocoa ______ has been extracted.` · key `butter` · evidence "In the realm of baking, cocoa powder—the pulverized solids left after extracting cocoa butter—is widely utilized." | Câu cũ có hai đáp án ("natural acidity" / "acidity", scorer từ chối "acidity") và bị lộ nguyên văn ở phương án B của `rd-choc-q4`. |
| `rd-egypt-q13` (evidence giữ nguyên) | `The Edwin Smith Papyrus describes 48 distinct ______.` · key `medical conditions` | `The Edwin Smith Papyrus is described as the world's oldest surviving surgical ______.` · key `treatise` | Hai đáp án ("medical conditions" / "conditions"); bị lộ ở phương án D của `rd-egypt-q5` ("48 conditions"). |

Ảnh hưởng tới nơi dùng: khi `ALLOW_DRAFT_BANK=0`, Reading chỉ còn 3 bài `approved` (`rd-global-warming-02`,
`rd-ai-evo-05`, `rd-sleep-07`), nên `build_paper` của UC-09 cho cả 3 đề cùng một bộ Reading (trước đây đề 2 khác đề
1/3). Placement khi tắt nháp vốn đã trả 503 vì `difficulty_review` của mọi bài còn chờ duyệt, nên không đổi. Mặc định
(`ALLOW_DRAFT_BANK=1`) không đổi hành vi; đề 1 và 2 của UC-09 nay có `draft_items = true`.

## 2. Mục nháp đã sửa (vẫn `llm_generated`, `pending_human_review`)

| Câu / đoạn | Cũ (nguyên văn) | Mới | Lý do |
|---|---|---|---|
| `rd-can-gio-mangrove-08` đoạn A | This is Cần Giờ, the city's only coastal district and the site of … | This is Cần Giờ, which was the city's only coastal district until Ho Chi Minh City merged with two neighbouring provinces, one of them with a long coastline of its own, in 2025, and the site of … | Sự thật lỗi thời: từ 01/07/2025 TP.HCM sáp nhập Bình Dương và Bà Rịa–Vũng Tàu (có bờ biển Vũng Tàu). |
| `rd-cg8-q1` | Cần Giờ is the only part of Ho Chi Minh City that is next to the sea. · `True` · low · evidence "This is Cần Giờ, the city's only coastal district" | Cần Giờ is still the only part of Ho Chi Minh City that is next to the sea. · `False` · mid · evidence = câu mới ở đoạn A | Theo đoạn A mới. |
| `rd-can-gio-mangrove-08` đoạn C | … and planted seedlings by hand. | … and planted the seed pods by hand. | "seedlings" khiến `rd-cg8-q4` có thể hiểu là NOT GIVEN (cây con có thể từ vườn ươm). |
| `rd-cg8-q4` (khoá giữ `False`) | Red mangrove seedlings had to be raised in nurseries before they could be planted. | The red mangrove seed pods had to be grown in nurseries before they could be planted on the mudflats. | Khớp đoạn C: "they could simply be pushed into the soft mud". |
| `rd-can-gio-mangrove-08` đoạn F | Mangroves also store carbon in their wood and, even more importantly, in the waterlogged soil beneath them | Mangroves also store some carbon in their wood but far more in the waterlogged soil beneath them | `rd-cg8-q9` hỏi nơi chứa "the largest amount"; "more importantly" không có nghĩa là nhiều hơn. |
| `rd-cg8-q9` (khoá giữ C) | evidence cũ như trên · high | evidence = câu mới · mid | Câu nay nói thẳng nên hạ mức. |
| `rd-pv9-q5` | The writer considers shop owners' complaints about competition from vendors to be unjustified. · `False` · high | Businesses that rent shop space complain that street vendors compete with them unfairly. · `True` · mid | Câu cũ hỏi quan điểm tác giả, thuộc dạng YES/NO/NOT GIVEN, không phải TRUE/FALSE/NOT GIVEN. Evidence giữ nguyên. |
| `rd-mk10-q11` (khoá giữ `construction`) | What is much of the sand dredged from riverbeds used for? | Which industry uses much of the sand dredged from riverbeds? | "for construction" (2 từ) cũng đúng nhưng scorer từ chối. |
| `ls-cooking-class-q9` (khoá giữ `farm`) | Kitchen location: on a small ______ across the bridge | Kitchen location: on a small ______ with a vegetable garden | "island" khớp ngữ pháp và nghĩa ("it's on the island, just across the bridge"). Transcript/MP3 không đổi. |
| `ls-urban-heat-q10` (khoá giữ `breeze`) | Buildings along waterways must allow the ______ to pass through. | Buildings along the river and canals must not block the ______. | Bám câu trong bài nói ("don't block the breeze"); câu cũ dễ điền "air". Transcript/MP3 không đổi. |
| `ls-teens-english` | thứ tự q1–q10; chỉ dẫn viết trong ngoặc cuối câu, ví dụ "(NO MORE THAN ONE WORD)"; q7 "Which kids can travel to English-speaking countries or attend summer camps? (NO MORE THAN TWO WORDS)"; q6 "What did teachers say about English-language platforms?" | thứ tự trong mảng: q1, q2, q10, q5, q6, q3, q7, q8, q9, q4 (đúng thứ tự nghe); chỉ dẫn chuyển sang `task_instruction` ("Choose the correct letter, A, B, C or D." / "Answer the question. Write ONE WORD AND/OR A NUMBER for your answer." / "… ONE WORD ONLY …" / "… NO MORE THAN TWO WORDS …"); q7 "Kids from ______ are able to travel to English-speaking countries or attend summer camps."; q6 "What is said about English-language platforms?" | Đáp án IELTS Listening phải theo thứ tự nghe (q3, q4, q10 bị lệch); khoá q7 "wealthy families" không trả lời được "Which kids"; ý B của q6 là lời của nhà nghiên cứu Rawkins chứ không phải giáo viên. Khoá, `evidence_span`, `question_id` và transcript VOA không đổi. |

## 3. Số liệu sau sửa

- Reading: số từ `rd-chocolate-04` 689 → 688, `rd-can-gio-mangrove-08` 625 → 651. Mức khó: low/mid/high 41/59/17 →
  **40/62/15** (`rd-cg8-q1` low→mid, `rd-cg8-q9` high→mid, `rd-pv9-q5` high→mid); vẫn trên mức tối thiểu 5/10/5.
- Listening: không đổi số từ hay mức (17/18/15).
- `scripts/validate_bank.py`: 0 vi phạm; `docs/bank/validation-report.md` đã sinh lại.

## 4. Không thêm mục mới

Đã xét các chỗ thiếu theo yêu cầu (Listening/Reading/Writing/Speaking) nhưng không thêm mục, vì các chỗ thiếu đều bị
code chặn, không lấp được bằng dữ liệu (chi tiết ở báo cáo, mục "Khoảng trống"): UC-09 chỉ lấy đúng một script cho mỗi
`mock_listening_part` 1–4; loader Writing chỉ nhận Task 1 dạng line/bar/pie/table/mixed (không có process/map); UI và
scorer chỉ có 3 dạng câu (MC, TFNG, short_answer); mỗi bài đọc tối đa 13 câu nên một đề tối đa 39 câu. Pool cho
placement đủ mức tối thiểu ở mọi mức.

## 5. Writing Task 1: thêm dạng sơ đồ quy trình và bản đồ (2026-12-04)

Mục 4 ở trên ghi loader Writing chưa nhận process/map; nay đã nhận (`agent/writing/diagram_validation.py`, xem
[`docs/uc02-writing.md`](../uc02-writing.md), mục "Task 1: sơ đồ quy trình và bản đồ"). Thêm 4 đề **mới** vào cuối
`data/bank/writing.json`; 20 đề cũ không đổi (diff chỉ có dòng thêm). Nội dung do nhóm tự viết, chỉ bắt chước cách nêu
đề của IELTS ("The diagram below shows…", "The maps below show…", "Summarise the information by selecting and reporting
the main features, and make comparisons where relevant.", "Write at least 150 words."); không chép đề, hình hay số liệu
của Cambridge IELTS, sách luyện thi hay khóa học trả phí. Địa danh và quy trình là hư cấu/đơn giản hóa (`data_note`).

Cả 4 đề: `source = llm_generated`, `license = CC-BY-4.0`, `author = "nhom-38 — LLM-assisted draft"`,
`verification = {status: pending_human_review, reviewer: null, reviewed_at: null}`, `created_at = 2026-12-04`,
`target_band` ghi bên dưới (ước lượng biên tập, chưa thử với học viên).

| item_id | question_type | Nội dung | Ghi chú dữ liệu |
|---|---|---|---|
| `wt1-mangrove-propagule-life-cycle` | `process_diagram` | Vòng đời cây đước, 6 giai đoạn, chu trình (`cycle = true`), 2 nhóm ("On the parent tree", "In the water and mud"); band 4.5–6.5 | Mô tả giản lược, không phải tài liệu khoa học |
| `wt1-cassava-starch-production` | `process_diagram` | Sản xuất bột sắn, 9 giai đoạn, quy trình thẳng có **nhánh** (sau "Mix with water and sieve": bã sợi → thức ăn gia súc, hoặc lắng → sấy → nghiền → đóng bao), 3 nhóm; band 5.0–7.0 | Quy trình minh họa |
| `wt1-marlow-bay-waterfront-change` | `map` (2 bản đồ 600×420) | Bờ biển làng Marlow Bay 2006 và 2026: lán cá → quán cà phê, thêm khách sạn và cầu tàu, bãi đỗ xe dời xuống đông nam chỗ rừng cây, lối đi kéo dài; band 5.0–7.0 | `changes` ở cấp đề (6 ý) |
| `wt1-riverside-park-proposed-plan` | `map` (2 bản đồ 600×420) | Công viên Riverside hiện tại và phương án cải tạo: quán cà phê → trung tâm khách, sân bóng → nhà thi đấu, bãi đỗ xe dời, một phần cây nhường chỗ sân chơi, thêm cầu tàu hồ; band 5.5–7.5 | `changes` ở cấp đề (6 ý) |

`key_features` và `changes` viết tay, đã đối chiếu với đoạn mô tả do code dựng (`grader_charts`); test
`tests/test_writing_diagrams.py` khoá các dòng Added/Removed/Changed/Unchanged của hai bản đồ. Người duyệt cần xem:
(1) sơ đồ vẽ có đúng ý đề không (xem ở UC-02 → Writing Task 1), (2) `key_features`/`changes` khớp hình, (3) đề không
giống đề đã công bố (ghi vào log duyệt của nhóm), rồi mới đặt `verification` thành `approved`.

Ảnh hưởng tới nơi dùng:
- UC-02, UC-07: chọn được 4 đề mới (`WritingPromptCard` vẽ SVG); đầu vào cho model là mô tả văn bản tự dựng từ dữ liệu.
- `ALLOW_DRAFT_BANK=0`: `load_writing_bank` nay **lọc bỏ** đề `llm_generated` thay vì báo lỗi cả ngân hàng, nên Writing vẫn chạy với 20 đề đã duyệt.
- UC-09 (`agent/mock_exam.py`): lấy Task 1 thứ `number` (1–3) trong thứ tự file, tức vẫn là 3 đề line graph đầu; đề mới nằm cuối nên không được chọn.
- Placement chỉ dùng Task 2; plagiarism corpus và benchmark không đổi.
- Test đếm đề (`tests/test_writing_bank.py`, `tests/test_writing_api.py`) cập nhật từ 20 lên 24.

## 6. Dạng câu IELTS và bộ đề thi thử (2026-12-04)

Schema và quy tắc: [`question-types.md`](question-types.md). Thay đổi dữ liệu:
- Cả 14 mục Reading/Listening cũ được thêm `question_groups`; `task_instruction` và `heading` của từng câu chuyển lên nhóm (câu, khoá,
  evidence giữ nguyên). Reading MCQ/TFNG nay có lời chỉ dẫn IELTS ("Choose the correct letter, A, B, C or D.", "Do the following statements agree
  with the information given in the passage? ..."). Ba câu cuối `rd-pavement-economy-09` đổi "Complete the summary." thành "Complete the sentences."
  vì không có đoạn tóm tắt đi kèm. Listening note/form chuyển thành `template` (tiêu đề "Lantern Kitchen Cooking School · Booking form" từ giao diện cũ).
- Mục mới (nháp, `llm_generated`, CC-BY-4.0, `pending_human_review`), nội dung nhóm tự viết, 50 đáp án được một agent độc lập giải mù và khớp 50/50:
  `rd-green-roofs-11` (14 câu: matching headings, matching information, YNNG, choose TWO, short answer), `rd-wayfinding-12` (13: matching features,
  sentence endings, summary có box, MCQ; nhân vật/nghiên cứu là bịa, ghi ở `data_note`), `rd-silk-13` (13: TFNG, note, table, flow chart, summary),
  `ls-campus-bikes` (Listening part 3: MCQ, choose TWO, matching, table; audio TTS `data/bank/audio/ls-campus-bikes.mp3`).
- `data/bank/mock_papers.json` mới: Đề 1 sẵn sàng, Đề 2/3 `draft`. Placement: thêm `yes_no_not_given`, bỏ `matching`/`multiple_select`.

## Listening — papers 2 and 3 (2026-12-04)

New scripts (source `llm_generated`, CC-BY-4.0, `pending_human_review`, TTS draft audio via
`scripts/generate_listening_audio.py`; voices added to `VOICES`; existing MP3s unchanged, sha256 checked):

| Paper | Part | Item | Words | Question groups |
|---|---|---|---|---|
| 2 | 1 | `ls-language-course` — enrolling on a Vietnamese course in Hà Nội | 624 | form completion ×7, short-answer questions ×3 |
| 2 | 2 | `ls-library-reopening` — talk at a reopened city library in Cần Thơ | 658 | MCQ ×3, choose TWO ×2, matching ×5 |
| 2 | 3 | `ls-metro-project` (existing, unchanged) | 603 | MCQ ×4, note completion ×6 |
| 2 | 4 | `ls-lotus-biomimicry` — lecture on biomimicry and the lotus leaf | 622 | note completion ×10 (ONE WORD ONLY) |
| 3 | 1 | `ls-sports-centre` — joining a sports centre in Đà Nẵng | 548 | form completion ×6, table completion ×4 |
| 3 | 2 | `ls-farm-stay` — welcome talk at a farm stay near Đà Lạt | 621 | MCQ ×4, matching ×4, short-answer questions ×2 |
| 3 | 3 | `ls-canteen-waste` — students discussing a canteen food-waste study | 609 | MCQ ×3, choose TWO ×2, matching (opinions, reuse) ×5 |
| 3 | 4 | `ls-bamboo-building` — lecture on bamboo as a building material | 623 | note completion ×10 (ONE WORD ONLY) |

- Manifest: paper 2 `listening` = `["ls-language-course", "ls-library-reopening", "ls-metro-project", "ls-lotus-biomimicry"]`;
  paper 3 `listening` = `["ls-sports-centre", "ls-farm-stay", "ls-canteen-waste", "ls-bamboo-building"]`.
- Questions are in recording order and every completion answer appears verbatim in the transcript. MCQ and short-answer
  questions carry `difficulty`; matching / choose-TWO questions are untagged (mock only), as in `ls-campus-bikes`.
- Blind check: an independent agent solved all 80 questions of papers 2–3 Listening without keys; scored with
  `agent/mock_scoring.section_flags`: 80/80, no transcript or key change needed.
- Length: scripts stay within the validator's 400–700 words (real IELTS parts 2–4 run longer).
- Needs human review: listen to the TTS audio (number/date reading), and fact-check the two lectures (Velcro/burdock, Shinkansen
  kingfisher nose, Barthlott's lotus-effect work, bamboo growth rate and treatment, Võ Trọng Nghĩa's bamboo dome). Venues and
  people in parts 1–3 are fictional. All part 3 recordings use two voices (only two SAPI voices are installed).
- `ls-teens-english` (VOA) stays placement-only, in no paper.

## Reading — papers 2 and 3 (2026-12-04)

Six original passages by teammate BNgocsayhiii were imported from branch `datav1` (`data/bank/reading.json` on
`clone/datav1`, commit `30c666e`). Only these six items were copied; that branch's listening, audio, manifest and code
changes were not merged. Passages are unchanged. Items stay `llm_generated`, CC-BY-4.0, `pending_human_review`, with
`author = "nhom-38 — BNgocsayhiii (LLM-assisted draft)"` and a `revision_log` entry naming the source id. Old flat
questions were converted to `question_groups`. Teammate `difficulty` tags are kept on MCQ/TFNG/YNNG/short-answer
questions and dropped on matching questions (mock only, as in the Listening scripts above).

| Paper | Passage | New id (datav1 id) | Words | Questions | Groups |
|---|---|---|---|---|---|
| 2 | 1 | `rd-oc-eo-trade-14` (`rd-oc-eo-trade-10`) | 786 | 13 | headings ×7, TFNG ×4, sentence completion ×2 |
| 2 | 2 | `rd-seaweed-bioplastic-16` (`rd-seaweed-bioplastic-12`) | 716 | 13 | matching information ×7, sentence completion ×3, summary ×3 |
| 2 | 3 | `rd-bilingual-brain-15` (`rd-bilingual-brain-11`) | 752 | 14 | MCQ ×6, YNNG ×2, sentence completion ×6 |
| 3 | 1 | `rd-gig-economy-17` (`rd-gig-economy-13`) | 698 | 13 | TFNG ×7, sentence completion ×3, notes ×3 |
| 3 | 2 | `rd-honeybee-dance-18` (`rd-honeybee-dance-14`) | 762 | 13 | headings ×7, MCQ ×4, sentence completion ×2 |
| 3 | 3 | `rd-typhoon-forecasting-19` (`rd-typhoon-forecasting-15`) | 688 | 14 | matching information ×7, TFNG ×5, short answer ×2 |

Changes to the teammate's questions (each datav1 item had only two task types; the validator needs three):
- Rewritten in another format, same fact and key: oc-eo TFNG q11/q12 → completion (`technologies`, `stilts`); seaweed
  q11–q13 → summary; bilingual MCQ q7 → YNNG (`No`); gig q11–q13 → notes; honeybee MCQ q8/q13 → completion
  (`kilometre`, `lean seasons`); typhoon TFNG q11 → short answer (`hybrid approaches`, also `hybrid`).
- Key/format fixes: seaweed q8 key `half a metre` is three words but had `word_limit` 2 (group now THREE WORDS);
  typhoon q9 NOT GIVEN was arguable as FALSE ("Japan's Himawari satellites … exclusively funded by Southeast Asian
  governments") and was replaced by a clean NOT GIVEN ("first satellites to provide images every ten minutes"); gig q7
  asked for the author's view in a TFNG group and now states information; bilingual completion "MRI studies of ______"
  could also be filled with "adults" and "Greater integrity in ______" with "nerve fibres"; both reworded; bilingual MCQ
  q1/q5 distractors that gave away completion answers ("military interpreters", "white-matter tracts") replaced.
- Hyphenated answers (`white-matter tracts`, `video-game design`, `portable social-protection`) sit in THREE-WORD
  groups so the unhyphenated spelling is accepted; other `accepted_answers` added where a second spelling is reasonable.
- After the blind check: gig q5, oc-eo TFNG on ground-penetrating radar and seaweed q9 reworded (see report).

Added questions (40 per paper): `rd-bilingual-brain-15-q7` (YES: evidence is more consistent in infancy and old age
than among young adults, paragraphs D–E) and `rd-typhoon-forecasting-19-q14` (`dry season`, paragraph F).

Manifest: paper 2 reading = oc-eo, seaweed, bilingual; paper 3 reading = gig, honeybee, typhoon (easiest → hardest
by target band); both papers `ready`. The old reading items of papers 2/3 (`rd-global-warming-02` … `rd-sleep-07`)
stay in the bank for placement. Blind check: an independent agent solved all 80 questions without keys, scored with
`agent/mock_scoring.section_flags`: 80/80. Full report: `plans/reports/reading-import-datav1-2026-12-04.md`.
Needs human review: fact-check real-world details in the passages (Notpla at the 2019 London Marathon, GraphCast /
Pangu-Weather speed claims, track-error figures, the 2005 radar and 2023 bee-learning studies).

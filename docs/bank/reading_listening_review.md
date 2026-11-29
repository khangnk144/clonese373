# Reading & Listening Bank — Hồ sơ rà soát cho UC-01

**Ngày soạn nháp:** 2026-11-25
**Phạm vi:** gắn mức `difficulty` (đề xuất) cho 60 câu Reading + 10 câu Listening có sẵn; thêm 3 bài Reading
(39 câu) và 4 script Listening (40 câu) tự soạn theo khuôn dạng IELTS Academic; audio TTS nháp cho 4 script mới.
**Trạng thái:** **TẤT CẢ CHƯA DUYỆT.** Không mục nào được người duyệt. Mọi mức độ khó là đề xuất của trợ lý soạn
thảo (LLM: Claude, Anthropic), cần thành viên nhóm xác nhận trước khi dùng ngoài mục đích chạy thử.

> Điểm ước lượng do AI chấm, chỉ dùng để luyện tập, không thay thế điểm thi chính thức.

## 1. Đánh dấu "chưa duyệt" trong dữ liệu

| Nơi | Trường | Giá trị hiện tại |
|---|---|---|
| Mọi câu hỏi R/L | `difficulty` | `low` / `mid` / `high` (đề xuất) |
| Mọi passage/script (cũ và mới) | `difficulty_review` | `{"status": "pending_human_review", "proposed_by", "proposed_at", "guide", "reviewer": null, "reviewed_at": null}` |
| 7 mục mới | `source` / `license` / `author` / `created_at` | `llm_generated` / `CC-BY-4.0` / `nhom-38 — LLM-assisted draft` / `2026-11-25` |
| 7 mục mới | `verification` | `{"status": "pending_human_review", "reviewer": null, "reviewed_at": null}` |
| 4 script mới | `audio_url`, `audio_file`, `audio_note` | `audio_url = /api/placement/audio/<id>.mp3` (API phục vụ, xem §5); `audio_file` là đường dẫn MP3 trong repo |

**Chặn bản nháp (cập nhật sau khi sửa loader `agent/placement/bank.py`):** khi `ALLOW_DRAFT_BANK=0`, loader chỉ
phục vụ passage/script có **cả** `verification` **và** `difficulty_review` ở trạng thái `"approved"` kèm
`reviewer` và `reviewed_at` không rỗng (cùng quy tắc với ngân hàng Speaking). Thiếu `difficulty_review`, hoặc
`status` khác `approved`, hoặc thiếu người/ngày duyệt đều bị coi là nháp (lý do loại `pending_human_review` cho
`verification`, `difficulty_pending_review` cho `difficulty_review`). Vì vậy 6 bài Reading cũ dù
`verification = approved` vẫn **không** được phục vụ khi tắt bản nháp, cho tới khi mức độ khó của chúng được duyệt.

## 2. Số câu đủ điều kiện theo kỹ năng × mức

Engine (`agent/placement/policy.py`) luôn bắt đầu ở `mid`, mỗi cụm 5 câu, tối đa 3 cụm mỗi kỹ năng. Vì vậy mỗi
kỹ năng dùng tối đa 10 câu `low`, 15 câu `mid`, 10 câu `high` (đúng khuyến nghị 10/15/10 ở
`docs/uc01-placement.md` §9). Tối thiểu để start: 5/10/5.

| Kỹ năng | Trước (low/mid/high) | Sau (low/mid/high) | Đủ điều kiện khi chạy thật hôm nay |
|---|---|---|---|
| Reading | 0/0/0 (câu chưa gắn) | **41 / 59 / 17** (117 câu) | 41 / 59 / 17 — đủ (tối thiểu 5/10/5) |
| Listening | 0/0/0 (câu chưa gắn) | **17 / 18 / 15** (50 câu) | 17 / 18 / 15 — đủ (4 script mới đã có `audio_url`) |

Cột cuối là khi bật bản nháp (`ALLOW_DRAFT_BANK=1`). Khi tắt (`=0`) hôm nay mọi ô đều 0 vì chưa mục nào được
duyệt, nên start trả 503 `placement_bank_insufficient`.

Dạng câu hỏi: Reading 44 MC, 44 TFNG, 29 short_answer (3 dạng); Listening 8 MC, 42 short_answer.

**Cập nhật 2026-11-28 (agent D, kiểm kê bằng `scripts/validate_bank.py`):** số liệu trong bảng trên là số đo lại
sau khi bỏ 3 câu (mỗi bài Reading tối đa 13 câu theo đề bài): `rd-choc-q12` (mid), `rd-sleep-q9` (low),
`rd-mk10-q14` (mid) — nội dung nguyên văn ở `docs/bank/changes-2026-11.md`. Các số "60/99 câu" ở phần đầu tài
liệu là số tại thời điểm soạn ban đầu và đã lỗi thời. Mức tối thiểu 5/10/5 (`MIN_PER_LEVEL`) vẫn thỏa: Reading
dư 36/49/12, Listening dư 12/8/10. Số từ đo lại theo quy tắc ở `docs/data_sources.md`: `rd-egypt-06` 553 → 663
(thêm đoạn F), `ls-teens-english` 723 → 677 (cắt 1 đoạn); các bài khác không đổi. Hai bài vẫn sát ngưỡng
dưới: `rd-sleep-07` 604 từ, `rd-gothic-evo-03` 618 từ.

## 3. Tiêu chí gắn mức (áp dụng cho từng câu)

| Mức | Band nhắm | Văn bản / bài nói | Câu hỏi |
|---|---|---|---|
| `low` | ≈ 4.5–5.0 | Từ vựng thông dụng, câu ngắn, thông tin nói thẳng | Đáp án gần nguyên văn hoặc paraphrase một bước; nhiễu dễ loại; số/tên nói rõ |
| `mid` | ≈ 5.5–6.0 | Câu ghép, có từ B2, thông tin rải trong 1–2 câu | Paraphrase rõ; nhiễu tái dùng từ trong bài; thông tin bị sửa (Listening); NOT GIVEN dễ thấy |
| `high` | ≈ 6.5–7.5 | Từ học thuật ít gặp, rào đón, lập luận | Suy luận quan điểm tác giả, phủ định kép/nói giảm, NOT GIVEN hấp dẫn, nhiều con số/ý gây nhiễu liên tiếp |

Mức gắn cho **câu hỏi**, không chỉ cho bài: một bài khó vẫn có thể có câu `low` nếu câu đó chỉ cần định vị.
Lý do cụ thể từng câu ở §9.

## 4. Mục mới

| item_id | Kiểu | Số từ | Số câu | Dạng | target_band | Phân bố mức |
|---|---|---|---|---|---|---|
| `rd-can-gio-mangrove-08` | Reading, bài báo khoa học phổ thông (đoạn A–G) | 637 | 13 | TFNG 5, MC 5, SA 3 | 5.0–6.5 | 3 low / 8 mid / 2 high |
| `rd-pavement-economy-09` | Reading, bài nghị luận xã hội (đoạn A–G) | 743 | 13 | TFNG 5, MC 5, SA 3 | 6.0–7.5 | 6 mid / 7 high |
| `rd-mekong-subsidence-10` | Reading, bài khoa học môi trường (đoạn A–G) | 740 | 13 | TFNG 5, MC 4, SA 4 | 6.0–7.5 | 1 low / 5 mid / 7 high |
| `ls-cooking-class` | Listening Section 1, hội thoại đặt lớp nấu ăn (form completion) | 552 | 10 | SA 8, MC 2 | 4.0–5.5 | 7 low / 3 mid |
| `ls-river-volunteers` | Listening Section 2, độc thoại giới thiệu nhóm tình nguyện | 536 | 10 | SA 5, MC 5 | 4.5–6.0 | 4 low / 6 mid |
| `ls-metro-project` | Listening Section 3, hai sinh viên bàn dự án khảo sát | 603 | 10 | SA 4, MC 6 | 5.5–7.0 | 4 mid / 6 high |
| `ls-urban-heat` | Listening Section 4, bài giảng về đảo nhiệt đô thị | 606 | 10 | SA 3, MC 7 | 6.0–7.5 | 1 mid / 9 high |

Số từ Listening không tính nhãn người nói. Tất cả do trợ lý tự viết, chỉ mô phỏng **định dạng** IELTS (chữ cái
đoạn, câu lệnh "Choose NO MORE THAN TWO WORDS from the passage", TFNG, nhiễu tái dùng từ, thông tin bị sửa
trong Listening); không chép hay paraphrase đề/bài đọc/script cụ thể nào của Cambridge, sách luyện thi hay
website thương mại.

`short_answer` đang đóng vai sentence/summary/form/note completion vì UI và scorer chỉ hỗ trợ
`multiple_choice`, `true_false_not_given`, `short_answer`. Câu lệnh đầy đủ được đặt ở đầu `question_text`.

## 5. Audio (Listening)

- 4 file MP3 nháp trong `data/bank/audio/`: `ls-cooking-class.mp3` (269 s, 1.28 MiB),
  `ls-river-volunteers.mp3` (226 s, 1.08 MiB), `ls-metro-project.mp3` (298 s, 1.42 MiB),
  `ls-urban-heat.mp3` (268 s, 1.28 MiB). Tổng 5.1 MiB.
- Tạo offline bằng Windows SAPI 5 (giọng Microsoft David Desktop / Zira Desktop, tốc độ -1), 22.05 kHz mono, mã
  hoá MP3 40 kbps bằng `lameenc`. Không dùng audio của video tham khảo hay nguồn bên ngoài. Tên Việt (Hội An,
  Thủ Đức…) được bỏ dấu khi đưa vào TTS nên phát âm theo kiểu tiếng Anh; tên đánh vần dùng chế độ SpellOut.
- **Đã phát được (cập nhật):** API phục vụ chỉ-đọc `GET /api/placement/audio/<tên>.mp3` từ `data/bank/audio/`
  (chỉ tệp `.mp3`, tên `a-z 0-9 _ -`, không đi ra ngoài thư mục; hỗ trợ `Range` để tua). Mỗi script mới có
  `audio_url = /api/placement/audio/<item_id>.mp3`; loader chỉ nhận URL cùng origin này khi tệp tồn tại
  (thiếu tệp → loại với lý do `missing_audio_file`). URL tuyệt đối `http(s)://` (VOA) vẫn dùng được. Với bản
  nháp bật, start trên ngân hàng thật trả 201, pool R 42/40/17, L 17/18/15.
- Giọng TTS máy, không có các giọng Anh/Úc/NZ như đề thật; chỉ dùng để chạy thử.

## 6. Kiểm tra tự động đã chạy (script ngoài repo)

- Các mục mới: số từ trong khoảng (Reading 600–900, Listening 400–700), số câu (8–13 / 8–10), Reading mới có ≥ 3
  dạng; mọi `evidence_span` xuất hiện **nguyên văn** trong passage/transcript; `answer_key` nằm trong `options`
  (MC 4 phương án A–D; TFNG đúng `True/False/Not Given`); đáp án short_answer không vượt `word_limit`, có
  trong evidence (và nguyên văn trong passage với Reading); không trùng `item_id`/`question_id`; đủ metadata;
  `verification` và `difficulty_review` đều pending; file audio tồn tại. Không lỗi.
- Loader thật (`build_content`): không còn câu `untagged`, `invalid = []`.
- Định dạng JSON giữ nguyên (indent 2, CRLF, UTF-8, không xuống dòng cuối file); nội dung câu cũ không đổi, chỉ
  thêm `difficulty` và `difficulty_review`.

## 7. Vấn đề có sẵn ở item cũ (chỉ báo cáo, không sửa)

- 6 bài Reading cũ chỉ có 2 dạng câu hỏi (MC, TFNG), không đạt yêu cầu "ít nhất 3 dạng" của đề bài (§2.1).
- `rd-egypt-06` chỉ có 564 từ (< 600). `ls-teens-english` có 723 từ (> 700). *(Đã xử lý 2026-11-28: 663 và 677 từ.)*
- 30 `evidence_span` cũ không nguyên văn (có `...`, `[chèn]` hoặc ghép câu); 3 câu NOT GIVEN để trống
  (`rd-gothic3-q7`, `rd-ai-q8`, `rd-egypt-q9`).
- Nguồn của bài cũ ghi `Provided Text` / `Provided Text / Simple English Wikipedia Adaptation` với
  `CC BY-SA 3.0`. Đây không thuộc bộ giá trị `self_written · llm_generated_verified · open_license`; nếu là bài
  phỏng theo Wikipedia thì cần ghi tên bài gốc, URL, URL giấy phép (Wikipedia hiện dùng CC BY-SA 4.0) và
  giữ CC BY-SA cho bản phỏng.

## 8. Người duyệt cần kiểm tra

**Với mọi câu (cũ và mới):**
1. Mức đề xuất có hợp lý theo §3 không; sửa `difficulty` nếu cần và ghi lý do.
2. Câu mới: đáp án là duy nhất, nhiễu không có phương án đúng thứ hai, NOT GIVEN không suy ra được từ bài.
3. Short answer: scorer so khớp **chính xác** sau khi chuẩn hoá (casefold, bỏ dấu câu ở hai đầu, số viết bằng chữ
   tiếng Anh 0–999 → chữ số, ví dụ "thirty" = `30`, "twenty-five" = `25`, "one hundred and five" = `105`; bỏ ký
   hiệu tiền tệ gắn với số `$ £ € ¥` / `đ ₫` và dấu phẩy hàng nghìn "1,500" = `1500`; hai ký hiệu tiền tệ khác
   nhau thì vẫn sai), **không có đáp án thay thế**. Kiểm tra `evapotranspiration` (chính tả), số ít/số nhiều.

**Với nội dung mới:**
- Kiểm tra sự thật của các chi tiết về địa danh có thật (bài vẫn tự đứng được, nhưng không được sai lệch):
  - Cần Giờ: rải chất diệt cỏ giữa thập niên 1960 – đầu 1970; trồng lại từ 1978 bởi lực lượng thanh niên xung
    phong; chủ yếu cây đước (*Rhizophora apiculata*), trái giống lấy từ các rừng phía nam; giao khoán bảo vệ rừng
    cho hộ gia đình từ thập niên 1990; khu dự trữ sinh quyển UNESCO năm 2000, đầu tiên ở Việt Nam; dự án đô thị
    lấn biển.
  - Vỉa hè: chiến dịch "giành lại vỉa hè" ở Quận 1 năm 2017, người bán quay lại sau vài tháng; một số quận ở Hà
    Nội/TP.HCM thí điểm thu phí sử dụng vỉa hè.
  - Mekong: khoảng 17 triệu dân, khoảng một nửa sản lượng lúa; sụt lún 1 đến vài cm/năm so với mực nước biển
    tăng vài mm/năm; hàng trăm nghìn giếng; nghiên cứu 2019 ước tính cao độ trung bình dưới 1 m (ước tính cũ ≥ 2 m);
    xâm nhập mặn 2016 và 2020; Tokyo giảm sụt lún nhờ hạn chế bơm nước ngầm; nghị quyết năm 2017 (Nghị quyết
    120/NQ-CP).
  - Bài giảng đảo nhiệt: quy định của Singapore buộc bù diện tích xanh trên mái/tường.
- Nghe hết 4 file MP3, đối chiếu với transcript; xác nhận tên đánh vần (H-A-R-T-L-E-Y, M-I-N-H) và con số nghe rõ.
- Dò tính nguyên bản: tìm thử vài câu đặc trưng của mỗi bài trên web để chắc không trùng văn bản có bản quyền.

## 9. Checklist phê duyệt (nhóm thực hiện)

- [ ] Phân công người duyệt (khác người soạn), ghi ngày duyệt.
- [ ] Đọc từng bài/script mới; sửa chính tả, văn phong, sự thật theo §8.
- [ ] Làm thử mỗi bài như thí sinh (không xem đáp án), rồi so với `answer_key`; ghi câu nào có tranh cãi.
- [ ] Xác nhận hoặc sửa `difficulty` từng câu (149 câu, bảng §10).
- [ ] Nghe 4 file audio; ghi lại đoạn khó nghe do TTS.
- [ ] Sau khi chuyển một mục: đặt `verification = {"status": "approved", "reviewer": "<tên>", "reviewed_at":
      "<YYYY-MM-DD>"}`, đổi `source` từ `llm_generated` sang `llm_generated_verified`, và cập nhật
      `difficulty_review` tương tự (`status: approved`, `reviewer`, `reviewed_at`). Không đổi sang `self_written`.
- [ ] Bài cũ: bổ sung nguồn/URL/giấy phép đúng (§7) và quyết định có cần thêm dạng câu thứ ba hay không.
- [x] Route phục vụ audio và `audio_url` cho 4 script mới (đã làm; chạy thử trên UI với `ALLOW_DRAFT_BANK=1`).
- [ ] Chạy thử với `ALLOW_DRAFT_BANK=0` sau khi duyệt để chắc chỉ còn mục đã duyệt được phục vụ (cần cả
      `verification` và `difficulty_review` đã duyệt, có `reviewer` và `reviewed_at`).

## 10. Bảng chi tiết từng câu

MC = multiple_choice, TFNG = true_false_not_given, SA = short_answer. Mọi dòng đều **chưa duyệt**.

#### `rd-global-warming-02` — Global Warming: Causes, Impacts, and Mitigation (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-gw2-q1` | MC | B. People are putting carbon dioxide into the atmosphere at a faster rate. | `low` | Paraphrase trực tiếp (more quickly → faster rate), một câu, phương án nhiễu rõ sai. | chưa duyệt |
| `rd-gw2-q2` | MC | C. It adds large amounts of carbon dioxide to the air. | `mid` | Phải hiểu tương phản 'the heat itself only ... tiny bit' vs 'carbon dioxide ... biggest part'; phương án A dùng ý có trong bài. | chưa duyệt |
| `rd-gw2-q3` | MC | C. It has a much stronger heat-trapping ability than carbon dioxide. | `low` | Đáp án gần như trùng nguyên văn 'much stronger heat-trapping ability'. | chưa duyệt |
| `rd-gw2-q4` | MC | C. By measuring the distance between tree growth rings. | `low` | Đáp án khớp trực tiếp 'how far apart the growth rings are'; từ khoá dendrochronology dễ định vị. | chưa duyệt |
| `rd-gw2-q5` | MC | B. Building walls around cities to keep floodwater out. | `low` | Đáp án gần nguyên văn; phương án nhiễu vô lý. | chưa duyệt |
| `rd-gw2-q6` | TFNG | False | `low` | So sánh số rõ ràng (30% vs more than half). | chưa duyệt |
| `rd-gw2-q7` | TFNG | False | `low` | So sánh mốc năm rõ ràng (1979 vs early 1900s). | chưa duyệt |
| `rd-gw2-q8` | TFNG | True | `low` | Gần nguyên văn câu gốc. | chưa duyệt |
| `rd-gw2-q9` | TFNG | Not Given | `mid` | NOT GIVEN: 'exactly 195 countries' vs 'almost all countries' — phải nhận ra con số không được nêu. | chưa duyệt |
| `rd-gw2-q10` | TFNG | True | `low` | Gần nguyên văn, ví dụ insulation nói rõ. | chưa duyệt |

#### `rd-gothic-evo-03` — The Evolution of Gothic Cathedrals (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-gothic3-q1` | MC | D. The 19th century | `low` | Tra cứu mốc thế kỷ, định vị bằng 'Gothic Revival'. | chưa duyệt |
| `rd-gothic3-q2` | MC | B. To insult the style by associating it with the uncivilized Goths. | `mid` | Phải tổng hợp nhiều câu (insult, Goths uncivilized, ironic revenge); D dùng chi tiết 'French' có trong bài. | chưa duyệt |
| `rd-gothic3-q3` | MC | A. The wealth generated from expanding trade. | `mid` | Suy ra nguồn tài trợ từ chuỗi trade → wealthy → construction (không nói 'funded'). | chưa duyệt |
| `rd-gothic3-q4` | MC | C. To design a structure that symbolized Heaven with abundant light. | `low` | Đáp án gần nguyên văn 'symbolize Heaven ... light and bright'. | chưa duyệt |
| `rd-gothic3-q5` | MC | D. The pointed arch and the flying buttress. | `mid` | Phải giải quy chiếu 'This innovation' = pointed arch; A gom đặc điểm Romanesque gây nhiễu. | chưa duyệt |
| `rd-gothic3-q6` | TFNG | False | `low` | So sánh mốc thời gian rõ (1200 vs until the 1500s). | chưa duyệt |
| `rd-gothic3-q7` | TFNG | Not Given | `mid` | NOT GIVEN: Goths và pointed arch đều có trong bài nhưng không liên hệ — cần xác nhận không có thông tin (evidence_span hiện để trống). | chưa duyệt |
| `rd-gothic3-q8` | TFNG | True | `low` | Paraphrase gần 'Suger created the first truly "Gothic" building'. | chưa duyệt |
| `rd-gothic3-q9` | TFNG | False | `low` | Đảo ngược trực tiếp thick/thin, small/large trong một câu. | chưa duyệt |
| `rd-gothic3-q10` | TFNG | True | `low` | Gần nguyên văn định nghĩa clerestory. | chưa duyệt |

#### `rd-chocolate-04` — The History and Science of Chocolate (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-choc-q1` | MC | B. To create a bitter, unsweetened beverage for the elite. | `low` | Đáp án gần nguyên văn 'bitter, unsweetened beverage reserved exclusively for the elite'. | chưa duyệt |
| `rd-choc-q2` | MC | C. Its high cost made it unaffordable for most people. | `mid` | Cần hiểu từ ít gặp 'exorbitant cost' = high cost. | chưa duyệt |
| `rd-choc-q3` | MC | D. To eliminate the rough texture and create a smooth mouthfeel. | `mid` | Các phương án nhiễu là các bước khác của cùng quy trình (fermentation, tempering) trong đoạn C. | chưa duyệt |
| `rd-choc-q4` | MC | A. It is treated with alkali to reduce acidity and create a darker color. | `mid` | Phương án B mô tả natural cocoa — phải phân biệt hai loại được nêu cạnh nhau. | chưa duyệt |
| `rd-choc-q5` | MC | B. It helps lower blood pressure and reduces cardiovascular disease risk. | `low` | Đáp án B gần nguyên văn; nhiễu dùng từ tuyệt đối (eliminates, completely cures) dễ loại. | chưa duyệt |
| `rd-choc-q6` | TFNG | True | `low` | Gần nguyên văn. | chưa duyệt |
| `rd-choc-q7` | TFNG | False | `mid` | Phải xác định đúng chủ thể (Spanish explorers, không phải Montezuma) qua hai câu. | chưa duyệt |
| `rd-choc-q8` | TFNG | Not Given | `high` | NOT GIVEN hấp dẫn: cả hai loại đều có milk và sugar nhưng bài không so sánh lượng. | chưa duyệt |
| `rd-choc-q9` | TFNG | False | `mid` | 'just once' và 'rapidly' mâu thuẫn với 'multiple times' — cần đọc kỹ trạng từ. | chưa duyệt |
| `rd-choc-q10` | TFNG | True | `low` | Paraphrase gần câu gốc về environmental stresses. | chưa duyệt |

#### `rd-ai-evo-05` — The Evolution and Trajectory of Artificial Intelligence (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-ai-q1` | MC | C. A month-long collaborative symposium held at Dartmouth College. | `low` | Định vị bằng 1956/Dartmouth, đáp án gần nguyên văn. | chưa duyệt |
| `rd-ai-q2` | MC | A. Exponential increases in computational power and a focus on highly specific problems. | `mid` | Câu gốc dài, từ vựng khó (exponential, delineated); cần paraphrase 'highly specific problems'. | chưa duyệt |
| `rd-ai-q3` | MC | D. Human-inspired AI | `mid` | Phân biệt hai nhãn gần giống (Human-inspired vs Humanized). | chưa duyệt |
| `rd-ai-q4` | MC | B. Genuine comprehension, emotional nuance, and common sense. | `low` | Đáp án nguyên văn. | chưa duyệt |
| `rd-ai-q5` | MC | C. AI hallucinations | `low` | Định vị bằng ngoặc kép 'AI hallucinations'. | chưa duyệt |
| `rd-ai-q6` | TFNG | False | `low` | Đảo ngược trực tiếp increase vs drastically reduced. | chưa duyệt |
| `rd-ai-q7` | TFNG | True | `low` | Gần nguyên văn. | chưa duyệt |
| `rd-ai-q8` | TFNG | Not Given | `mid` | NOT GIVEN (Nobel Prize không được nhắc) — dễ nhận ra nhưng vẫn cần khái niệm NG (evidence_span hiện để trống). | chưa duyệt |
| `rd-ai-q9` | TFNG | False | `low` | Mâu thuẫn trực tiếp 'unable to create ... videos' vs 'capable of generating ... videos'. | chưa duyệt |
| `rd-ai-q10` | TFNG | True | `low` | Gần nguyên văn. | chưa duyệt |

#### `rd-egypt-06` — The Enduring Legacy of Ancient Egypt (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-egypt-q1` | MC | C. The liberation of citizens to engage in cultural, technological, and architectural pursuits. | `low` | Đáp án gần nguyên văn; nhiễu vô lý. | chưa duyệt |
| `rd-egypt-q2` | MC | C. Contribute manual labor to monumental public works like canal excavation. | `low` | Đáp án gần nguyên văn câu về corvée. | chưa duyệt |
| `rd-egypt-q3` | MC | B. Hieratic script | `mid` | Ba hệ chữ được mô tả liên tiếp; phải ghép 'cursive adaptation' với Hieratic, nhiễu Demotic. | chưa duyệt |
| `rd-egypt-q4` | MC | C. Imhotep | `mid` | Phải phân tích 'designed by Imhotep for Pharaoh Djoser' — phương án Djoser hấp dẫn. | chưa duyệt |
| `rd-egypt-q5` | MC | D. Detailed medical examinations, diagnoses, and treatments for 48 conditions. | `low` | Đáp án gần nguyên văn. | chưa duyệt |
| `rd-egypt-q6` | TFNG | False | `low` | Đối chiếu ngoặc đơn Shemu (harvesting). | chưa duyệt |
| `rd-egypt-q7` | TFNG | False | `mid` | Cấu trúc 'In the absence of a standardized monetary system' phải hiểu là không có tiền xu. | chưa duyệt |
| `rd-egypt-q8` | TFNG | True | `mid` | Cần hiểu 'parallel texts' = cùng một nội dung. | chưa duyệt |
| `rd-egypt-q9` | TFNG | Not Given | `mid` | NOT GIVEN về số năm/số nhân công (evidence_span hiện để trống). | chưa duyệt |
| `rd-egypt-q10` | TFNG | True | `low` | Gần nguyên văn. | chưa duyệt |

#### `rd-sleep-07` — The Science of Sleep: Mechanisms, Consequences, and Pathologies (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-sleep-q1` | MC | B. As an intense period of neurological and physical maintenance. | `low` | Đáp án B gần nguyên văn; A là quan niệm cũ được nêu rõ là 'historically'. | chưa duyệt |
| `rd-sleep-q2` | MC | C. Physical healing, tissue repair, and growth hormone secretion. | `low` | Đáp án nguyên văn. | chưa duyệt |
| `rd-sleep-q3` | MC | C. It inhibits the release of cytokines. | `low` | Đáp án nguyên văn. | chưa duyệt |
| `rd-sleep-q4` | MC | A. It causes the brain to enter deeper sleep stages, resulting in grogginess and sleep inertia. | `low` | Đáp án gần nguyên văn. | chưa duyệt |
| `rd-sleep-q5` | MC | B. By suppressing melatonin production and tricking the circadian rhythm into wakefulness. | `low` | Đáp án nguyên văn. | chưa duyệt |
| `rd-sleep-q6` | TFNG | False | `mid` | Phải hiểu ngôn ngữ rào đón 'remain a subject of scientific inquiry' mâu thuẫn 'definitively proven'. | chưa duyệt |
| `rd-sleep-q7` | TFNG | True | `low` | Nguyên văn. | chưa duyệt |
| `rd-sleep-q8` | TFNG | True | `low` | Paraphrase quen thuộc (alcohol intoxication). | chưa duyệt |
| `rd-sleep-q9` | TFNG | False | `low` | So sánh hai khoảng số rõ ràng. | chưa duyệt | **(đã bỏ 2026-11-28, xem changes-2026-11.md)**
| `rd-sleep-q10` | TFNG | Not Given | `mid` | NOT GIVEN hấp dẫn vừa phải: sleep apnea có trong danh sách nhưng không có thông tin 'most frequently diagnosed'. | chưa duyệt |

#### `rd-can-gio-mangrove-08` — Restoring the Cần Giờ mangrove forest (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-cg8-q1` | TFNG | True | `low` | Paraphrase gần nghĩa đen (only coastal district → only part next to the sea), một câu, không cần suy luận. | chưa duyệt |
| `rd-cg8-q2` | TFNG | False | `mid` | Phải nhận ra 'largely disappeared' mâu thuẫn với 'more'; mệnh đề lý do gây nhiễu. | chưa duyệt |
| `rd-cg8-q3` | TFNG | Not Given | `high` | NOT GIVEN dễ bị bẫy: 'simple camps' gợi ý khó khăn nhưng bài không nói cảm nhận — đòi hỏi phân biệt suy diễn và thông tin. | chưa duyệt |
| `rd-cg8-q4` | TFNG | False | `mid` | Cần hiểu 'simply be pushed into the soft mud' loại trừ bước ươm cây; từ 'nurseries' không có trong bài. | chưa duyệt |
| `rd-cg8-q5` | TFNG | False | `mid` | Bài liệt kê điều được phép (fallen wood, fish) rồi điều bị cấm; người học phải tách hai vế của câu ghép. | chưa duyệt |
| `rd-cg8-q6` | MC | B. Its seeds were easy to collect and plant. | `mid` | Đáp án paraphrase hai mệnh đề; phương án D tái dùng từ 'fuel' ở đoạn B để gây nhiễu. | chưa duyệt |
| `rd-cg8-q7` | MC | B. gave local people a motive to protect the forest. | `mid` | Paraphrase reason → motive; phương án A mâu thuẫn với 'small annual payment' — cần đọc kỹ chi tiết. | chưa duyệt |
| `rd-cg8-q8` | MC | C. It raised the area's profile and supported research. | `mid` | Ba phương án nhiễu đều dùng chi tiết có trong đoạn E; D đòi hỏi phân biệt 'đi sau' với 'gây ra'. | chưa duyệt |
| `rd-cg8-q9` | MC | C. in the soil beneath them | `high` | Phải hiểu tín hiệu so sánh 'even more importantly'; đáp án sai B xuất hiện trước trong câu. | chưa duyệt |
| `rd-cg8-q10` | MC | B. Its lack of variety may make it less able to cope with change. | `mid` | Paraphrase từ vựng B1+/B2 (varied, vulnerable); A là phương án ngược nghĩa. | chưa duyệt |
| `rd-cg8-q11` | SA | dead zone | `low` | Từ cần điền nằm trong ngoặc kép, dễ định vị; câu hỏi gần như trùng câu gốc. | chưa duyệt |
| `rd-cg8-q12` | SA | waves | `low` | Từ khoá 'trap sediment' định vị ngay, đáp án đơn từ thông dụng. | chưa duyệt |
| `rd-cg8-q13` | SA | reclaimed | `mid` | Từ ít gặp (reclaimed) nằm trong câu dài nhiều mệnh đề ở cuối bài. | chưa duyệt |

#### `rd-pavement-economy-09` — Street vending and the use of city pavements (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-pv9-q1` | TFNG | True | `mid` | Hai paraphrase cùng lúc (popular with → supported; complained → disliked). | chưa duyệt |
| `rd-pv9-q2` | TFNG | False | `mid` | Cần nối 'within months ... returned' với 'permanently'; tín hiệu 'however'. | chưa duyệt |
| `rd-pv9-q3` | TFNG | False | `high` | Cấu trúc 'not X ... but Y' và paraphrase 'incomes rise' → 'become richer'; dễ đọc nhầm phủ định. | chưa duyệt |
| `rd-pv9-q4` | TFNG | Not Given | `high` | NOT GIVEN hấp dẫn: bài nói về migrants và vendors nhưng không có thông tin tỉ lệ 'majority'. | chưa duyệt |
| `rd-pv9-q5` | TFNG | False | `high` | Phải hiểu phép nói giảm 'not unreasonably' thể hiện quan điểm tác giả — kỹ năng band 7. | chưa duyệt |
| `rd-pv9-q6` | MC | A. It has swung between strict enforcement and tolerance without solving the basic issue. | `high` | Câu tổng quát hoá ở cuối đoạn, ngôn ngữ ẩn dụ (waves); phương án D tái dùng nguyên cụm từ trong bài. | chưa duyệt |
| `rd-pv9-q7` | MC | B. It needs little money to start and no formal qualifications. | `mid` | Ghép thông tin từ hai câu liền nhau; phương án D tái dùng từ 'farm'. | chưa duyệt |
| `rd-pv9-q8` | MC | B. illustrate who is put at risk when pavements are blocked. | `mid` | Câu hỏi mục đích tác giả nhưng ví dụ nằm gọn trong một câu rõ ràng. | chưa duyệt |
| `rd-pv9-q9` | MC | B. The central dispute is about what the pavement should be used for. | `high` | Câu hỏi ý chính của đoạn; A đảo ngược ý 'how little the two sides actually disagree about the facts'. | chưa duyệt |
| `rd-pv9-q10` | MC | D. Permits may attract more vendors from the countryside. | `high` | Dạng NOT mentioned: phải xác nhận ba ý, từ vựng khó (prohibitive, selectively). | chưa duyệt |
| `rd-pv9-q11` | SA | pedestrians | `mid` | Định vị bằng 'clear strip'; đáp án là danh từ số nhiều phải viết đúng chính tả. | chưa duyệt |
| `rd-pv9-q12` | SA | resource | `mid` | Cấu trúc 'not as X but as Y' bị đảo thứ tự trong câu hỏi. | chưa duyệt |
| `rd-pv9-q13` | SA | crackdowns | `high` | Từ vựng ít gặp (crackdowns) và paraphrase periodic → occasional; ngữ pháp loại trừ 'periodic'. | chưa duyệt |

#### `rd-mekong-subsidence-10` — Land subsidence in the Mekong delta (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `rd-mk10-q1` | TFNG | True | `low` | Câu đầu bài, paraphrase đơn giản growing → getting bigger. | chưa duyệt |
| `rd-mk10-q2` | TFNG | False | `mid` | So sánh tốc độ (centimetres vs millimetres, several times faster) — cần đọc đơn vị và chiều so sánh. | chưa duyệt |
| `rd-mk10-q3` | TFNG | False | `high` | So sánh phủ định 'unlike a sponge ... does not readily expand' + suy luận từ 'effectively permanent'. | chưa duyệt |
| `rd-mk10-q4` | TFNG | Not Given | `high` | NOT GIVEN tinh vi: cả hai nguyên nhân đều được nêu, nhưng bài chủ động nói không có so sánh. | chưa duyệt |
| `rd-mk10-q5` | TFNG | False | `high` | Phân biệt nguyên nhân chính (triggered by) với yếu tố làm trầm trọng (makes worse). | chưa duyệt |
| `rd-mk10-q6` | MC | A. They have different causes, so they need different solutions. | `high` | Tương phản 'effect is the same' / 'causes ... very different'; B và D tái dùng từ trong bài. | chưa duyệt |
| `rd-mk10-q7` | MC | B. pumping water from underground | `mid` | Câu chủ đề rõ ràng, nhưng C là quá trình tự nhiên được nêu ngay trước, dễ nhầm. | chưa duyệt |
| `rd-mk10-q8` | MC | B. It suggested the land was lower than thought, putting more of the delta at risk. | `high` | Phải so sánh với ước tính cũ và hiểu hệ quả; C, D đảo ngược chi tiết trong bài. | chưa duyệt |
| `rd-mk10-q9` | MC | B. Local decisions will strongly influence how far the delta sinks. | `high` | Câu hỏi quan điểm tác giả, cần tổng hợp cả đoạn và thái độ thận trọng (cautious optimism, uncertain). | chưa duyệt |
| `rd-mk10-q10` | SA | shrimp ponds | `mid` | Định vị bằng 'water-hungry crops'; đáp án hai từ đứng ngay sau. | chưa duyệt |
| `rd-mk10-q11` | SA | construction | `mid` | Câu hỏi trực tiếp, nhưng từ khoá 'dredged' là từ ít gặp. | chưa duyệt |
| `rd-mk10-q12` | SA | brackish | `high` | Từ học thuật ít gặp (brackish), paraphrase tolerate → survive, nằm trong câu dài nhiều vế. | chưa duyệt |
| `rd-mk10-q13` | SA | piped supplies | `mid` | Câu hỏi bám sát cấu trúc câu gốc; cần chép đúng hai từ. | chưa duyệt |

#### `ls-teens-english` — How teenagers learn English outside the classroom (có sẵn — chỉ gắn mức)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `ls-teens-english-q1` | MC | B. OECD | `low` | Tên tổ chức được nói đầy đủ và viết tắt ngay sau đó. | chưa duyệt |
| `ls-teens-english-q2` | SA | five | `low` | Con số 'five' nói rõ, sau đó liệt kê năm nước. | chưa duyệt |
| `ls-teens-english-q3` | SA | Finland | `low` | Tên nước nói rõ ở đầu câu. | chưa duyệt |
| `ls-teens-english-q4` | MC | B. writing and speaking | `mid` | Cả hai cặp kỹ năng đều được nói trong cùng câu ('rather than') — bẫy đảo vị trí. | chưa duyệt |
| `ls-teens-english-q5` | SA | digital tools | `mid` | Cụm hai từ ở cuối câu dài, có số liệu 'half' gây phân tán. | chưa duyệt |
| `ls-teens-english-q6` | MC | B. They may increase motivation but are not necessarily teaching English. | `mid` | Phải nắm cả hai vế (might increase motivation / not necessarily teaching). | chưa duyệt |
| `ls-teens-english-q7` | SA | wealthy families | `mid` | Câu hỏi diễn đạt hơi khác ('Which kids'); đáp án là cụm hai từ trong câu dài. | chưa duyệt |
| `ls-teens-english-q8` | SA | cities | `low` | Từ đơn, có tương phản rõ với 'rural areas'. | chưa duyệt |
| `ls-teens-english-q9` | MC | A. textbooks | `low` | Ví dụ 'textbooks' nói rõ. | chưa duyệt |
| `ls-teens-english-q10` | SA | 90 | `low` | Con số '90' nói rõ. | chưa duyệt |

#### `ls-cooking-class` — Section 1 — Booking a cooking class in Hội An (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `ls-cooking-class-q1` | SA | morning | `mid` | Có thông tin bị thay đổi (evening → morning), kiểu bẫy điển hình của Section 1. | chưa duyệt |
| `ls-cooking-class-q2` | SA | Hartley | `low` | Tên được đánh vần từng chữ cái, chỉ cần chép đúng. | chưa duyệt |
| `ls-cooking-class-q3` | SA | Garden Palm | `mid` | Tự sửa lời (Riverside → Garden Palm) — phải nghe đến hết lượt nói. | chưa duyệt |
| `ls-cooking-class-q4` | SA | 2 | `low` | Có số gây nhiễu (four) nhưng câu chốt 'just two' rất rõ. | chưa duyệt |
| `ls-cooking-class-q5` | SA | $30 | `low` | Hai con số (35/30) nhưng câu hỏi chỉ rõ 'student'. Khoá là `$30` để '30' và '$30' đều đúng còn '£30', '€30', '30đ' bị chấm sai (scorer so khớp ký hiệu tiền tệ khi cả hai bên đều có). Scorer quy đổi số viết bằng chữ 0–999, nên 'thirty' cũng được chấm đúng. | chưa duyệt |
| `ls-cooking-class-q6` | SA | meat | `low` | Từ đơn thông dụng, nói rõ ràng. | chưa duyệt |
| `ls-cooking-class-q7` | SA | central | `low` | Từ đơn, nằm ngay sau từ khoá 'speciality'. | chưa duyệt |
| `ls-cooking-class-q8` | SA | hat | `low` | Có vật được cung cấp (apron, recipe book) gây nhiễu nhẹ, đáp án rõ. | chưa duyệt |
| `ls-cooking-class-q9` | MC | C. on a farm on the island | `low` | Người nói phủ định trực tiếp 'old town' ('No, it's on the island'). | chưa duyệt |
| `ls-cooking-class-q10` | MC | B. the hotel receptionist | `mid` | Phương án A (leaflet) được nhắc trước và có thật — phải nghe vế 'but'. | chưa duyệt |

#### `ls-river-volunteers` — Section 2 — Welcome talk for river clean-up volunteers (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `ls-river-volunteers-q1` | MC | B. some university students | `low` | Thông tin nói thẳng, không có nhiễu đáng kể. | chưa duyệt |
| `ls-river-volunteers-q2` | SA | 60 | `mid` | Hai con số (300/60) trong cùng câu, phải chọn đúng theo 'typical weekend'. | chưa duyệt |
| `ls-river-volunteers-q3` | MC | B. at the entrance to the riverside park | `mid` | Thông tin cũ (ferry terminal) được nhắc trước — bẫy thay đổi thông tin. | chưa duyệt |
| `ls-river-volunteers-q4` | SA | shoes | `low` | Từ đơn thông dụng, được nhấn mạnh. | chưa duyệt |
| `ls-river-volunteers-q5` | SA | 5 | `low` | Số nhỏ, nói rõ; con số 'ten' ở mệnh đề sau ít gây nhầm. | chưa duyệt |
| `ls-river-volunteers-q6` | MC | B. at least ten clean-ups with the group | `mid` | Thông tin nằm giữa câu dài; A và D dùng từ xuất hiện ở phần khác của bài nói. | chưa duyệt |
| `ls-river-volunteers-q7` | MC | C. drinking water and snacks | `mid` | Phương án A dùng đồ vật được nhắc trước đó; cần nối đúng mệnh đề. | chưa duyệt |
| `ls-river-volunteers-q8` | MC | B. tell their team leader | `low` | Chỉ dẫn an toàn nói trực tiếp, mệnh lệnh rõ. | chưa duyệt |
| `ls-river-volunteers-q9` | SA | Minh | `mid` | Tên riêng tiếng Việt được đánh vần, có tên gây nhiễu (Linh, người nói). | chưa duyệt |
| `ls-river-volunteers-q10` | SA | 15 | `mid` | Hai con số liền nhau (12/15), phải phân biệt last year / this year. | chưa duyệt |

#### `ls-metro-project` — Section 3 — Students planning a metro commuting survey (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `ls-metro-project-q1` | MC | A. The topic was good, but the research question needed narrowing. | `high` | Phải gộp hai vế (liked ... but too broad); C, D tái dùng từ ngữ của lượt nói sau. | chưa duyệt |
| `ls-metro-project-q2` | MC | B. They are easy for the researchers to contact. | `mid` | Lý do nói trực tiếp; C là suy diễn hợp lý nhưng không được nói. | chưa duyệt |
| `ls-metro-project-q3` | MC | C. getting between the station and their destination | `high` | Ba yếu tố được xếp hạng, có giả định sai của Jake — bẫy nhiều lớp. | chưa duyệt |
| `ls-metro-project-q4` | MC | B. People in a group may simply agree with the first speaker. | `high` | Phân biệt quan điểm hai người nói; A là mối lo của Jake bị gán sai. | chưa duyệt |
| `ls-metro-project-q5` | SA | 20 | `mid` | Số nói rõ ở cuối lượt, ít nhiễu. | chưa duyệt |
| `ls-metro-project-q6` | SA | 15 | `high` | Ba con số liên tiếp (25, 30, 15) — cần theo dõi đâu là con số của bản mới. | chưa duyệt |
| `ls-metro-project-q7` | MC | B. Respondents understood 'public transport' in different ways. | `high` | Cần khái quát hoá ví dụ thành 'hiểu khác nhau'; A là vấn đề của cả bảng hỏi, C tái dùng 'ride-hailing'. | chưa duyệt |
| `ls-metro-project-q8` | MC | B. More people agree to take part. | `high` | Paraphrase thuật ngữ 'response rate'; A ngược với lo ngại của Jake. | chưa duyệt |
| `ls-metro-project-q9` | SA | business | `mid` | Từ đơn, nhưng nằm trong lượt nói ngắn của người còn lại. | chưa duyệt |
| `ls-metro-project-q10` | SA | union | `mid` | Phân công việc giữa hai người; cụm 'student union' quen thuộc. | chưa duyệt |

#### `ls-urban-heat` — Section 4 — Lecture on urban heat islands (mới)

| question_id | Dạng | Đáp án | Mức đề xuất | Lý do | Trạng thái |
|---|---|---|---|---|---|
| `ls-urban-heat-q1` | MC | C. at night | `high` | Bẫy 'It's often assumed ... In fact' — đáp án nhiễu được nói trước. | chưa duyệt |
| `ls-urban-heat-q2` | SA | evapotranspiration | `high` | Thuật ngữ học thuật dài, đòi hỏi chính tả chính xác. | chưa duyệt |
| `ls-urban-heat-q3` | MC | B. Students often overlook it. | `high` | Thông tin nằm trong lời chen ngang (aside); paraphrase forget → overlook. | chưa duyệt |
| `ls-urban-heat-q4` | SA | canyons | `high` | Thuật ngữ ẩn dụ ít gặp, phải viết đúng số nhiều. | chưa duyệt |
| `ls-urban-heat-q5` | MC | B. The body cannot recover from the heat of the day. | `high` | Paraphrase 'no chance to recover'; D mâu thuẫn với ý ở phần trước bài giảng. | chưa duyệt |
| `ls-urban-heat-q6` | MC | A. Heat increases air-conditioner use, which creates more heat. | `high` | Phải hiểu chuỗi nhân quả và thành ngữ 'vicious circle'. | chưa duyệt |
| `ls-urban-heat-q7` | MC | B. It can redirect heat onto walls and pedestrians. | `high` | Paraphrase bounce → redirect; D gây nhầm với ý về cool roofs. | chưa duyệt |
| `ls-urban-heat-q8` | MC | A. Its rules require lost greenery to be replaced on roofs and walls. | `mid` | Đáp án bám sát lời nói, các phương án nhiễu khá xa — dễ hơn các câu khác của Section 4. | chưa duyệt |
| `ls-urban-heat-q9` | SA | corridors | `high` | Thuật ngữ quy hoạch ít gặp; định nghĩa đi sau thuật ngữ. | chưa duyệt |
| `ls-urban-heat-q10` | MC | A. Buildings along the banks must not block the breeze. | `high` | Điều kiện nằm trong mệnh đề 'though only if' ở cuối câu — dễ bỏ lỡ. | chưa duyệt |

## 11. Nguồn đã tham khảo (chỉ để học định dạng; không lấy nội dung)

- Cambridge English — IELTS test format: https://www.cambridgeenglish.org/exams/ielts/test-format/ (cấu trúc 4 phần Listening, nguồn/văn phong và các dạng câu Reading Academic).
- IDP — Academic Reading question types: https://ielts.idp.com/prepare/article-question-types-academic-reading (qua kết quả tìm kiếm: định nghĩa TRUE/FALSE/NOT GIVEN, luật giới hạn số từ; trang trả 403 khi tải trực tiếp).
- British Council — Listening format: https://takeielts.britishcouncil.org/what-is-ielts/how-it-works/test-format/listening (qua kết quả tìm kiếm; tải trực tiếp bị timeout).
- Council of Europe — CEFR Companion Volume: https://rm.coe.int/cefr-companion-volume-with-new-descriptors-2018/1680787989 (mô tả chung B1/B2/C1 dùng để định hướng mức).

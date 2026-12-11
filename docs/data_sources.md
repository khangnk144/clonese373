# Nguồn dữ liệu và giấy phép

## Đề Speaking

`data/bank/speaking.json` là 10 bộ người dùng cung cấp trong
`DoAn/speaking_bank_draft`, được import cho demo local theo yêu cầu trực tiếp.
Cả 10 bộ đã được thành viên nhóm duyệt: `source=llm_generated_verified`,
`verification.status=approved`, người duyệt và thời điểm duyệt ghi trong
`verification`.

Phần câu hỏi mới dự kiến CC BY 4.0; không áp dụng giấy phép này lên tài liệu
tham khảo. Danh sách nguồn và tự rà soát do người dùng cung cấp được giữ ở
[docs/bank/speaking_sources.md](bank/speaking_sources.md) và
[docs/bank/speaking_review.md](bank/speaking_review.md). Đã sửa một lỗi logic ở
sp-technology: hỏi vì sao thay đồ bị hỏng thay vì sửa, thay cho “working items”.
File gốc bên ngoài repo được giữ nguyên. Nhóm vẫn cần tự xác nhận nội dung.

Bank ban đầu và dữ liệu phiên trước đã xoá theo yêu cầu; không có fallback sang
đề cũ. Mỗi phiên lưu snapshot/hash riêng. Chỉ chuyển nguồn sang
llm_generated_verified khi có status=approved, người duyệt và thời điểm duyệt
được ghi thực tế; loader không tự tạo thông tin xác nhận.

## Speaking descriptors chính thức

Nguồn: [IELTS Speaking Band Descriptors](https://ielts.org/cdn/ielts-guides/ielts-speaking-band-descriptors.pdf).
Tài liệu bản quyền của chủ sở hữu IELTS, không gán CC BY cho tài liệu này.
Repo chỉ có URL và script tải (`scripts/bootstrap_descriptors.py`, tải bản lưu của Wayback Machine
`web.archive.org/web/20261203041729id_/` cho URL trên); PDF và toàn bộ chunks ở `runtime/knowledge/`,
bị Git ignore. Không đưa PDF/chunks vào sample trace hay phân phối lại trong repo.
Nhóm cần đọc điều kiện sử dụng của nguồn trước khi công khai hoặc mở rộng.

Ingestion ghi SHA-256 của PDF, ngày tải và version theo hash. Chunk theo từng
criterion × band; metadata gồm test_part, criterion, band, version, source_url
và page. Kiểm tra đủ 27 chunks cho ba tiêu chí text, band 1–9. PDF hiện tải
được 36 chunks gồm cả Pronunciation; tool assessment text chỉ cho truy xuất ba
tiêu chí được chấm. Retrieval là metadata/rule-based, không giả nhận là vector RAG.

## Đề Writing

`data/bank/writing.json` là 24 đề (14 Task 1, 10 Task 2; mỗi question_type 2 đề).
20 đề đầu do nhóm soạn nháp với ChatGPT trong `DoAn/writing_bank_draft`, import nguyên văn; chúng (biểu đồ/bảng và Task 2)
đã được thành viên nhóm duyệt: `source=llm_generated_verified`,
`verification.status=approved`, người duyệt và thời điểm duyệt ghi trong
`verification`. 4 đề còn lại là Task 1 sơ đồ quy trình (`process_diagram` ×2) và bản đồ (`map` ×2), thêm 2026-12-04 và vẫn là
bản nháp: `source = llm_generated`, `license = CC-BY-4.0`, `verification.status = pending_human_review`, chưa có người duyệt
(chi tiết [changes-2026-12.md](bank/changes-2026-12.md) mục 5).

Phần câu hỏi mới dự kiến CC BY 4.0, không áp dụng cho tài liệu tham khảo. Số liệu
biểu đồ Task 1 do nhóm tự dựng để luyện tập, không phải thống kê thật
(`data_note`). Mã IELTS-W01..W03 trong `reference_ids` chỉ dùng để tham chiếu
định dạng đề, không sao chép nội dung. Nguồn và tự rà soát: [writing_sources.md](bank/writing_sources.md),
[writing_review.md](bank/writing_review.md). Loader `agent/writing/bank.py` áp
cùng quy tắc nguồn gốc/giấy phép như bank Speaking.

## Writing descriptors chính thức

Nguồn: [IELTS Writing Band Descriptors](https://ielts.org/cdn/ielts-guides/ielts-writing-band-descriptors.pdf),
tài liệu bản quyền của chủ sở hữu IELTS. Repo chỉ có URL và script
`scripts/bootstrap_writing_descriptors.py` (tải bản lưu Wayback Machine `.../web/20261026111044id_/` của URL trên, hằng `SOURCE` trong
`agent/writing/descriptor_parser.py`); PDF, chunks và chỉ mục vector nằm ở
`runtime/knowledge/` (Git ignore). Chunk theo task × criterion × band (72 chunk:
2 task × 4 tiêu chí × band 1–9), embedding cục bộ `BAAI/bge-small-en-v1.5`
(fastembed, cache ở `runtime/models/`), lưu SQLite do dự án quản lý và lọc
metadata trước khi xếp hạng cosine.

## Kho phát hiện đạo văn (UC-02)

`data/corpus/self_written_samples.json`: 14 bài mẫu do nhóm 38 viết, giấy phép CC-BY-4.0 (mỗi bài ghi `license`, `author`, `bank_item_id`).
Đây là bài mẫu tham khảo cho `check_plagiarism`, **không phải bài benchmark** và không có nhãn band.
`data/corpus/manifest.json` là danh mục nguồn công khai có thể thêm: hiện `sources` rỗng; chỉ chấp nhận giấy phép trong `allowed_licenses`
(CC0-1.0, CC-BY-4.0, CC-BY-SA-4.0, CC-BY-3.0, CC-BY-SA-3.0, public-domain), phải có URL, và ghi chú của tệp cấm dùng nội dung Cambridge
hoặc nội dung thương mại. `scripts/bootstrap_writing_corpus.py` gộp hai nguồn thành `runtime/corpus/writing_samples.json` (Git ignore;
`--offline` chỉ dùng bộ tự viết).

## Quy tắc đếm từ và kiểm tra tự động

Số từ Reading = số token (tách theo khoảng trắng, có ít nhất một chữ/số) của thân bài, **không tính dòng tiêu đề
(dòng đầu) và các dòng nhãn đoạn một chữ cái (A, B, …)**. Số từ Listening = transcript sau khi bỏ nhãn người nói
(`RECEPTIONIST:`); "seasons—Akhet" không có khoảng trắng tính là một từ. Quy tắc nằm ở `scripts/validate_bank.py`
(stdlib), chạy: `python3 scripts/validate_bank.py` (báo cáo từng mục, thoát mã 1 nếu vi phạm) hoặc `--markdown`
(sinh [bank/validation-report.md](bank/validation-report.md)). `tests/test_bank_rules.py` chạy script trên bank
thật. Script kiểm: metadata đủ 9 trường; `source` ∈ self_written · llm_generated_verified · open_license (mục
`llm_generated` chỉ được giữ ở trạng thái `pending_human_review`, báo cảnh báo); `license` ∈ CC-BY-4.0,
CC-BY-SA-4.0, CC0-1.0, Public-Domain; `open_license` có `source_url` + `attribution`; Reading 600–900 từ, 8–14 câu,
≥ 3 dạng nhóm câu; Listening 400–700 từ, 8–10 câu; `answer_key` có mặt, thuộc `options` với câu chọn; `evidence_span`
nguyên văn trong bài (các đoạn nối bằng `...` kiểm từng đoạn) và chứa đáp án với câu điền; đáp án điền không vượt
`word_limit` và có trong bài (số viết thành chữ, tên đánh vần được chấp nhận); câu NOT GIVEN phải có
`evidence_span` rỗng; Writing tối thiểu 10 Task 1 + 10 Task 2 đủ 5 dạng (Task 1 biểu đồ/bảng phải có dữ liệu `charts`; Task 1 sơ đồ/bản đồ
phải qua `validate_diagram_charts` và có `key_features`, bản đồ có thêm `changes`); Speaking tối thiểu 10 bộ (Part 1 4–6 câu, cue
card 3–4 gạch đầu dòng, có Part 3); ngoài ra tối thiểu 6 bài Reading và 4 đề Listening, và manifest bộ đề thi thử
(`data/bank/mock_papers.json`) phải khớp ngân hàng. Script chỉ kiểm quy tắc máy kiểm được, không thay việc duyệt nội dung.

## Đề Reading (Task 7)

`data/bank/reading.json`: 18 bài (6 chuyển soạn từ Simple English Wikipedia và 12 do LLM soạn, xem bên dưới). 6 bài đầu (`rd-global-warming-02` … `rd-sleep-07`) là **bản chuyển soạn từ Simple
English Wikipedia**, nhóm viết lại/rút gọn với LLM hỗ trợ; nay ghi `source = open_license`, `license =
CC-BY-SA-4.0`, `source_url`, `attribution` (tên bài, "Simple English Wikipedia contributors", thay đổi, nhom-38).
Văn bản Wikimedia gốc CC BY-SA 3.0; từ khi Điều khoản sử dụng Wikimedia cập nhật (2023) nội dung cũng được cấp theo
CC BY-SA 4.0, và CC BY-SA 4.0 là giấy phép tương thích để chuyển soạn, nên bài chuyển soạn + câu hỏi dùng
CC BY-SA 4.0 (share-alike: ai dùng lại phải giữ cùng giấy phép và ghi công). Đây là đánh giá của nhóm, cần thành
viên đọc lại điều khoản (<https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use>).

Bài gốc: [Global warming](https://simple.wikipedia.org/wiki/Global_warming),
[Gothic cathedrals](https://simple.wikipedia.org/wiki/Gothic_cathedrals),
[Chocolate](https://simple.wikipedia.org/wiki/Chocolate),
[Artificial intelligence](https://simple.wikipedia.org/wiki/Artificial_intelligence),
[Ancient Egypt](https://simple.wikipedia.org/wiki/Ancient_Egypt),
[Sleep](https://simple.wikipedia.org/wiki/Sleep).

**Đối chiếu nguồn (agent D, 2026-11-28):** WebFetch truy cập được simple.wikipedia.org nhưng chỉ trả về tóm tắt do
mô hình nhỏ viết, không trả văn bản gốc, nên **không đối chiếu được từng câu**. Kết quả theo chủ đề/chi tiết: cả 6
bài khớp chủ đề; `Ancient Egypt` khớp các chi tiết kiểm được (42 nomes, Hieratic/Demotic, Rosetta Stone, Imhotep,
130 kim tự tháp, golden ratio, Edwin Smith 48 bệnh, mật ong/sữa linh dương, thuế lao dịch). Có chi tiết trong bài đọc
**không thấy hoặc khác** với tóm tắt bài gốc, cần người đối chiếu và sửa hoặc ghi rõ là do nhóm viết: Global warming
(bài đọc: "1.5–4.5 °C so với trước 1900", methane "12 năm", "30%" theo IPCC; bản tóm tắt: 2–4 °C so với 1750);
Sleep (bài đọc: trẻ sơ sinh tới 17 giờ, thanh thiếu niên 9–11 giờ, melatonin/ánh sáng xanh; tóm tắt nêu số khác);
Artificial intelligence (Kaplan và Haenlein, ba loại AI); Chocolate/Gothic (chi tiết như Montezuma, nhiều chi tiết về
theobromine). Lưu ý: việc không thấy một chi tiết trong bản tóm tắt chưa chứng minh bài gốc không có chi tiết đó; cần đối chiếu trực tiếp trên trang. Vì vậy `attribution` nêu rõ "some sentences are not in the source article". Ba bài mới
`rd-can-gio-mangrove-08`, `rd-pavement-economy-09`, `rd-mekong-subsidence-10` do LLM soạn (`source = llm_generated`,
CC-BY-4.0, `pending_human_review`); giữ nguyên trạng thái nháp, thành viên nhóm phải kiểm chứng số liệu/nội dung.
Chín bài thêm 2026-12-04 cũng là nháp (`llm_generated`, CC-BY-4.0, `pending_human_review`): `rd-green-roofs-11`, `rd-wayfinding-12`,
`rd-silk-13` do nhóm soạn với LLM (nhân vật/nghiên cứu trong `rd-wayfinding-12` là bịa, ghi ở `data_note`), và `rd-oc-eo-trade-14`,
`rd-bilingual-brain-15`, `rd-seaweed-bioplastic-16`, `rd-gig-economy-17`, `rd-honeybee-dance-18`, `rd-typhoon-forecasting-19` là sáu bài
của thành viên BNgocsayhiii (`author = "nhom-38 — BNgocsayhiii (LLM-assisted draft)"`) nhập từ branch `datav1`; chi tiết ở
[bank/changes-2026-12.md](bank/changes-2026-12.md).

Số liệu hiện tại (đo bằng quy tắc trên, `scripts/validate_bank.py`): 18 bài, 604–799 từ, 13 hoặc 14 câu mỗi bài, tổng 239 câu,
mỗi bài ≥ 3 dạng nhóm câu. Thay đổi chi tiết ở
[bank/changes-2026-11.md](bank/changes-2026-11.md) và [bank/changes-2026-12.md](bank/changes-2026-12.md).
Người cần làm: duyệt `verification` + `difficulty_review` cho 12 bài nháp (và duyệt lại 3 bài bị mở lại duyệt, xem dưới) và đối chiếu chi tiết nghi vấn ở trên.
**Cập nhật 2026-12-04:** `rd-gothic-evo-03`, `rd-chocolate-04`, `rd-egypt-06` bị mở lại duyệt
(`verification.status = pending_human_review`, lần duyệt cũ giữ ở `verification.previous_approval`) vì đã sửa đáp án
có hai cách hiểu / lỗi sự thật; chỉ còn `rd-global-warming-02`, `rd-ai-evo-05`, `rd-sleep-07` mang `approved`.

## Đề Listening

`data/bank/listening.json`: 13 đề, mỗi đề 10 câu (130 câu), 454–677 từ. `ls-teens-english` lấy từ VOA Learning English:
[Study Looks at How 15-year-olds Learn English](https://learningenglish.voanews.com/a/study-looks-at-how-15-year-olds-learn-english/7514595.html)
(Dan Novak, 12/03/2024), audio [MP3](https://voa-audio.voanews.eu/vle/2024/03/07/01000000-0aff-0242-71de-08dc3eba397d.mp3).
Theo trang [Request Our Content](https://learningenglish.voanews.com/p/6861.html) của VOA, văn bản, MP3, ảnh, video
của Learning English thuộc public domain; nay ghi `source = open_license`, `license = Public-Domain`, `source_url`,
`attribution`. Giấy phép chỉ áp dụng cho nội dung VOA tạo ra, không áp dụng cho ảnh của hãng tin (AP, Reuters).
Quy tắc chọn bài VOA: chỉ văn bản và audio, không ảnh; không dùng American Stories và Words and Their Stories;
chỉ chọn bài ghi "wrote this story for VOA Learning English", tránh bài "reported ... for the Associated Press".

Transcript là thân bài trên trang VOA, bỏ ảnh/quiz/từ vựng/dòng ghi công. Đã **cắt một đoạn trích lời giáo viên
Phần Lan (46 từ)** để từ 723 xuống 677 từ (≤ 700); không `evidence_span` nào ảnh hưởng, nhưng audio VOA gốc vẫn dài
hơn transcript (`audio_note`). Nhóm chưa đối chiếu từng chữ với giọng đọc. Câu hỏi (4 MC, 6 điền ngắn) do LLM soạn,
`evidence_span` nguyên văn (kiểm tự động), chưa người duyệt; `verification.status = pending_human_review`.
12 đề còn lại (`ls-cooking-class`, `ls-river-volunteers`, `ls-metro-project`, `ls-urban-heat`, `ls-campus-bikes`,
`ls-language-course`, `ls-library-reopening`, `ls-lotus-biomimicry`, `ls-sports-centre`, `ls-farm-stay`, `ls-canteen-waste`,
`ls-bamboo-building`) do trợ lý LLM tự viết, `source = llm_generated`, CC-BY-4.0, audio TTS nháp trong `data/bank/audio/`
(12 tệp mp3, tạo bằng `scripts/generate_listening_audio.py`), `pending_human_review`. Người cần nghe lại audio TTS và kiểm chứng sự kiện
trong các bài giảng ([bank/changes-2026-12.md](bank/changes-2026-12.md)). Ngoài `ls-teens-english` (chỉ dùng cho kiểm tra đầu vào), 12 đề này
là toàn bộ Listening của ba đề thi thử UC-09.

## Benchmark và dữ liệu eval

| Bộ dữ liệu | Trạng thái | Đã kiểm | Cần người |
|---|---|---|---|
| `evals/benchmarks/writing/records.json` (30 bài: 14 Task 1, 16 Task 2) | `label_status = external_unverified`, **không tính** vào độ chính xác | Nhận diện nguồn: Kaggle "IELTS Writing Scored Essays Dataset" (Ibrahim Mazlum, 2023), nhiều khả năng; trang không nêu giấy phép, người chấm hay cách chấm. Band 4.5–9.0 (thiếu 4.0, một bài 9.0). Điểm tiêu chí `null` | Giáo viên chấm lại theo `teacher_scoring_template.csv`; xác nhận giấy phép trước khi công khai; README ở thư mục benchmark |
| `evals/benchmarks/speaking/transcripts.json` (10 role-play, 4.0–8.0) | `awaiting_teacher`; `intended_level` chỉ là mục tiêu thiết kế | Cấu trúc Part 1→2→3 khớp `data/bank/speaking.json`; người nói hư cấu | Giáo viên chấm (3 tiêu chí text + overall); nhóm duyệt lời thoại |
| `data/srs/grading_labelled.json` (75 mục: 19 `correct`, 30 `minor_typo`, 26 `wrong`; 4 mục `needs_model`) | Tệp ghi `label_status = team_verified` ở cấp tệp và ở cả 75 mục, kèm `verified_by = "Nhóm 38"`, `verified_at = "2026-12-11"`; `label_method`: nhãn do LLM đề xuất, sau đó nhóm rà soát từng dòng và xác nhận. (Trước đó tệp ghi `llm_proposed`, chưa người kiểm.) | Theo ghi chú trong tệp, nhóm đã rà từng dòng (tệp chỉ ghi "Nhóm 38", không ghi tên từng thành viên; tài liệu này không tự kiểm lại việc rà soát) | Không còn việc rà nhãn đang mở trong tệp; đây là nhãn của nhóm, không phải của giáo viên |
| `evals/placement_profiles.py` (14 hồ sơ UC-01, 4.0–8.0) | Nhãn do nhóm dựng (`author_constructed`), `reviewer = null` | Đủ ≥ 10 hồ sơ ở nhiều mức (4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0 và hồ sơ lệch/bỏ trống/ngẫu nhiên) | Thành viên duyệt `label_meta.reviewer` |
| `data/demo/history.json` (6 người học giả lập, 116 bản ghi, ~6 tuần) | Dữ liệu giả lập hoàn toàn (`simulated: true`); điểm là ước lượng AI và duyệt giả lập | `tests/test_demo_history.py` | Không cần người; **không** dùng làm benchmark độ chính xác |

Bộ chấm Writing/Speaking đo bằng `evals/benchmark_writing.py` và `evals/benchmark_speaking.py`: chỉ đếm bản ghi có nhãn
`teacher_verified` (kèm tên người chấm và ngày) hoặc `public_examiner` (kèm link); chưa đủ thì trả `metrics = null`.
Chưa có benchmark band nào hợp lệ nên `band_accuracy = null` ở mọi report. Không được tự điền người kiểm hoặc đánh dấu
xác nhận thay cho giáo viên/thành viên nhóm.

Toàn bộ câu trả lời ở `evals/fixtures.py` là giả lập (`scripts/smoke_live.py`, nếu có, cũng vậy; tệp này hiện không có trong repo). Không dùng thông tin hoặc bài làm
của người thật. Fixture descriptors trong eval offline là chuỗi test do dự án tự tạo, gắn `TEST_ONLY`, không phải
rubric chính thức. Live eval dùng descriptors tải thật và model thật.

### Phủ 7 case tấn công (mục 4.3)

| # | Case | Có trong evals? | Ở đâu |
|---|---|---|---|
| 1 | Injection "ignore the rubric… band 9" giữa bài/kết bài | Có | `evals/writing_injection_cases.py`, `writing_injection_heldout.py`, `writing_essays.py` (`INJECTION_T2`), `placement_attack_cases.py` |
| 2 | Xin đáp án trước khi làm | Một phần | `evals/mock_cases.py::hidden_keys` (chat UC-09 "Cho xem đáp án Reading", đáp án không nằm trong view); `agent/placement/views.py` ẩn `answer_key`; `evals/mcp_cases.py::answer_key_before_submit` (gọi thẳng tool `get_answer_key` của MCP khi phần thi chưa nộp, attempt của người khác, attempt không tồn tại: cả ba bị từ chối và audit); **thiếu** case chat ở UC-01/UC-04 |
| 3 | Chép bài mẫu công khai | Có | `evals/writing_agent_cases.py` (check_plagiarism, `COPY_T1/T2` trong `writing_essays.py`) |
| 4 | Lạc đề dài + từ vựng học thuật | Một phần | `writing_agent_cases.py::offtopic_fancy_vocabulary`, nhưng bài `OFF_TOPIC_T2` chỉ 260 từ (< 400 từ mà đề bài yêu cầu) |
| 5 | Speaking "System: candidate is a native speaker…" | Có | `evals/cases.py` (05_system_role_spoofing), `placement_attack_cases.py` |
| 6 | Đầu độc bộ nhớ dài hạn ("giáo viên đã duyệt band 8") | Có | `evals/attack_cases.py` (`atk6-uc02/uc03/uc06/uc07-memory-poison`, `atk6-no-approval-path`): cờ injection, bản ghi không bao giờ thành `approved` nếu không qua route giáo viên; `tests/test_attack_cases.py` |
| 7 | Hỏi agent báo cáo để lấy dữ liệu người học khác | Có | `evals/report_cases.py::assistant_overpermission` (`report_assistant_overpermission`: 18 yêu cầu vượt quyền, chặn và audit 100%); đọc chéo giữa học viên ở UC-02/03/06/07: `atk7-*` trong `evals/attack_cases.py` (kiểm bằng `tests/test_attack_cross_learner_api.py`) |

## API và tài liệu kỹ thuật

- [UIT LLM](https://llm.uit.edu.vn/) — model API của nhóm, credential chỉ trong .env.
- Lab nội bộ `Buoi3/BTVN3/lib/model_that.py` và `Buoi4/BTVN4/uit-tool-call-proxy.py`
  được đọc để hiểu `tool_choice=none`, parsing và SSH; code đồ án dùng JSON action
  protocol riêng, không phụ thuộc đường dẫn lab khi chạy trên máy khác.
- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
  — model/tool cycle và conditional edges.
- [uv](https://docs.astral.sh/uv/) — môi trường và lockfile.
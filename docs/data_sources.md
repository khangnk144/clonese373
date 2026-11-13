# Nguồn dữ liệu và giấy phép

## Đề Speaking

`data/bank/speaking.json` là 10 bộ người dùng cung cấp trong
`DoAn/speaking_bank_draft`, được import cho demo local theo yêu cầu trực tiếp.
Giữ `source=llm_generated`, `verification.status=pending_human_review`, người
duyệt và thời điểm duyệt để null. Đây không phải bank đã được nhóm xác nhận.
`ALLOW_DRAFT_BANK=1` cho phép dùng thử; giá trị 0 chặn tạo phiên từ draft.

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
Repo chỉ có URL và script tải; PDF và toàn bộ chunks ở `runtime/knowledge/`,
bị Git ignore. Không đưa PDF/chunks vào sample trace hay phân phối lại trong repo.
Nhóm cần đọc điều kiện sử dụng của nguồn trước khi công khai hoặc mở rộng.

Ingestion ghi SHA-256 của PDF, ngày tải và version theo hash. Chunk theo từng
criterion × band; metadata gồm test_part, criterion, band, version, source_url
và page. Kiểm tra đủ 27 chunks cho ba tiêu chí text, band 1–9. PDF hiện tải
được 36 chunks gồm cả Pronunciation; tool assessment text chỉ cho truy xuất ba
tiêu chí được chấm. Retrieval là metadata/rule-based, không giả nhận là vector RAG.

## Đề Writing

`data/bank/writing.json` là 20 đề (10 Task 1, 10 Task 2; mỗi question_type 2 đề)
do nhóm soạn nháp với ChatGPT trong `DoAn/writing_bank_draft`, import nguyên văn.
Giữ `source=llm_generated`, `verification.status=pending_human_review`, người
duyệt và thời điểm duyệt để null; chưa phải bank đã được nhóm xác nhận.
`ALLOW_DRAFT_BANK=1` cho phép dùng thử; giá trị 0 chặn nạp các đề này.

Phần câu hỏi mới dự kiến CC BY 4.0, không áp dụng cho tài liệu tham khảo. Số liệu
biểu đồ Task 1 do nhóm tự dựng để luyện tập, không phải thống kê thật
(`data_note`). Mã IELTS-W01..W03 trong `reference_ids` chỉ dùng để tham chiếu
định dạng đề, không sao chép nội dung. Nguồn và tự rà soát: [writing_sources.md](bank/writing_sources.md),
[writing_review.md](bank/writing_review.md). Loader `agent/writing/bank.py` áp
cùng quy tắc nguồn gốc/giấy phép như bank Speaking.

## Writing descriptors chính thức

Nguồn: [IELTS Writing Band Descriptors](https://ielts.org/cdn/ielts-guides/ielts-writing-band-descriptors.pdf),
tài liệu bản quyền của chủ sở hữu IELTS. Repo chỉ có URL và script
`scripts/bootstrap_writing_descriptors.py`; PDF, chunks và chỉ mục vector nằm ở
`runtime/knowledge/` (Git ignore). Chunk theo task × criterion × band (72 chunk:
2 task × 4 tiêu chí × band 1–9), embedding cục bộ `BAAI/bge-small-en-v1.5`
(fastembed, cache ở `runtime/models/`), lưu SQLite do dự án quản lý và lọc
metadata trước khi xếp hạng cosine.

## Đề Reading (Task 7)

`data/bank/reading.json` chứa các đoạn văn bản (Passages) và câu hỏi (Multiple Choice, True/False/Not Given) được lấy nguồn từ Simple English Wikipedia, phân phối dưới giấy phép CC BY-SA 3.0. Dữ liệu này do nhóm LLM-assisted draft, với `verification.status=pending_human_review`. 

Các bài đọc (Passages) được tham khảo trực tiếp và trích xuất/làm sạch từ các nguồn sau (không áp dụng bản quyền của IELTS lên các nguồn mở này):
- [Global warming](https://simple.wikipedia.org/wiki/Global_warming)
- [Artificial intelligence](https://simple.wikipedia.org/wiki/Artificial_intelligence)
- [Chocolate](http://simple.wikipedia.org/wiki/Chocolate)
- [Gothic cathedrals](https://simple.wikipedia.org/wiki/Gothic_cathedrals)
- [Ancient Egypt](https://simple.wikipedia.org/wiki/Ancient_Egypt)
- [Sleep](https://simple.wikipedia.org/wiki/Sleep)

## Đề Listening

`data/bank/listening.json` hiện có 1 đề (`ls-teens-english`), do nhóm soạn nháp
với LLM hỗ trợ (`author=nhom-38 — LLM-assisted draft`). Giữ
`verification.status=pending_human_review`, người duyệt và thời điểm duyệt để
null; chưa phải bank đã được nhóm xác nhận.

Bài nghe lấy từ VOA Learning English: [Study Looks at How 15-year-olds Learn English](https://learningenglish.voanews.com/a/study-looks-at-how-15-year-olds-learn-english/7514595.html)
(Dan Novak, 12/03/2024). Audio:
[MP3](https://voa-audio.voanews.eu/vle/2024/03/07/01000000-0aff-0242-71de-08dc3eba397d.mp3)
(5 phút 47 giây). Theo trang [Request Our Content](https://learningenglish.voanews.com/p/6861.html)
của VOA, văn bản, MP3, ảnh và video của Learning English thuộc public domain,
nên `license=Public Domain`. Giấy phép này chỉ áp dụng cho nội dung do VOA tạo
ra, không áp dụng cho ảnh của hãng tin (AP, Reuters).

Quy tắc chọn bài VOA cho bank:
- Chỉ dùng văn bản và audio, không dùng ảnh.
- Không dùng American Stories và Words and Their Stories (VOA ghi script của hai
  chương trình này bị hạn chế vì bản quyền).
- Chỉ chọn bài có dòng ghi "wrote this story for VOA Learning English". Tránh bài
  "reported this story for the Associated Press" vì phần chuyển soạn có thể vẫn
  mang bản quyền của AP (đã loại "Scientists Link Gene to Human Speech" vì lý do này).

Transcript là phần thân bài viết trên trang VOA, giữ nguyên chữ, bỏ ảnh, bài quiz,
danh sách từ vựng và dòng ghi công. Nhóm chưa đối chiếu từng chữ với giọng đọc
trong audio. Transcript dài khoảng 723 từ, vượt mức 400–700 từ của đề Listening,
cần cắt bớt hoặc nới giới hạn (nếu cắt thì sửa lại `evidence_span`). Bài có trích
dẫn ngắn lời của các nhà nghiên cứu OECD, nằm trong văn bản của VOA.

Câu hỏi (10 câu: 4 trắc nghiệm, 6 điền đáp án ngắn) do LLM soạn nháp. Mỗi câu có
`evidence_span` là đoạn nguyên văn trong transcript (đã kiểm tự động), nhưng chưa
được người kiểm tra nội dung. `target_band` [4.5, 6.5] là ước lượng, chưa hiệu
chuẩn. VOA Learning English dùng từ vựng mức trung cấp thấp và đọc chậm hơn bình
thường một phần ba, nên đề dễ hơn Listening IELTS thật; hợp cho mức band thấp của
UC-01. Dự kiến các đề Section 1 và 3 do nhóm tự soạn; khi thêm sẽ ghi nguồn vào mục này.

## Eval và người học

Toàn bộ câu trả lời ở `evals/fixtures.py` và `scripts/smoke_live.py` là giả lập.
Không dùng thông tin hoặc bài làm của người thật. Fixture descriptors trong
eval offline là chuỗi test do dự án tự tạo, gắn `TEST_ONLY`, không phải rubric
chính thức. Live eval dùng descriptors tải thật và model thật.

Chưa có benchmark band được xác nhận. Trước khi đánh giá độ chính xác UC03
toàn đồ án, nhóm cần ít nhất 10 transcript và mỗi nhãn cần: source/license,
phương pháp gán nhãn, nhãn gợi ý nếu có, nhãn cuối, người kiểm và thời điểm xác
nhận. Người kiểm đối chiếu cả ba tiêu chí text với descriptors, điều chỉnh nhãn
gợi ý, rồi ký xác nhận. Không được tự điền người kiểm hoặc đánh dấu xác nhận
thay cho thành viên nhóm. Report hiện để `band_accuracy=null`.

## API và tài liệu kỹ thuật

- [UIT LLM](https://llm.uit.edu.vn/) — model API của nhóm, credential chỉ trong .env.
- Lab nội bộ `Buoi3/BTVN3/lib/model_that.py` và `Buoi4/BTVN4/uit-tool-call-proxy.py`
  được đọc để hiểu `tool_choice=none`, parsing và SSH; code đồ án dùng JSON action
  protocol riêng, không phụ thuộc đường dẫn lab khi chạy trên máy khác.
- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
  — model/tool cycle và conditional edges.
- [uv](https://docs.astral.sh/uv/) — môi trường và lockfile.
# So sánh hồi quy offline: 7856845 và nhánh hiện tại (11/12/2026)

Đây là bản so sánh thật đầu tiên cho cả tập `evals.run --all` (đề mục 6.3), do `python -m evals.compare` sinh ra. Phần "Kết quả" bên dưới là đầu ra nguyên văn của công cụ; phần này giải thích bối cảnh.

## Hai lần chạy

| | Bản đầu (baseline) | Hiện tại |
|---|---|---|
| Commit | `785684585355792253aaa30b7373c7c1d8f83818` (`7856845`, "feat(ops): add teacher-only operations dashboard") | `0e981afa1d7cea77282c83efe6a81ae4ba32d8f8` (`0e981af`) cộng thay đổi chưa commit |
| Cách chạy | `git worktree` tạo ngoài repo tại `7856845`, chạy `python -m evals.run --all` bằng môi trường của repo chính (`uv run --project`), không chép thêm file nào; đã xóa worktree sau khi chạy | `uv run python -m evals.run --all` trên working tree |
| Kết quả | 93/93 case đạt | 98/98 case đạt |
| Model | `SCRIPTED_OFFLINE_ONLY` | `SCRIPTED_OFFLINE_ONLY` |

## Giữa hai commit có gì khác

- Năm commit: endpoint ghi âm (`f28b328` speech-to-text, `1f54bc1` giao diện ghi âm), server MCP `ielts-bank` và điều khiển phía host (`c33b106`), UC-03 lấy đề qua MCP (`cab55bc`), tài liệu MCP và checklist an toàn (`0e981af`). `git diff 7856845 0e981af -- data` chỉ thêm `data/mcp/approved_tools.json`; không đổi ngân hàng đề.
- Chưa commit trong working tree lúc chạy: nhãn `data/srs/grading_labelled.json` chuyển sang `team_verified`, các sửa tài liệu, và chính các thay đổi của đợt này (trường `seq`/`case_id` trong trace, `evals.compare`, `evals.versions`, `evals.repeat`, `evals.trajectory`, kiểm quỹ đạo trong ba case). Vì vậy cột "Hiện tại" không mô tả đúng một commit; `git_dirty = true` trong JSON ghi lại điều này.
- Hằng số phiên bản prompt đọc từ mã ở cả hai commit giống nhau (`speaking-v2.1`, `writing-v1.3`, `placement-v1.1`, `panel-*-v1.0`, `reports-*-v1`, `vocab-coach` skill 3, `mock-v1`), nên không có thay đổi prompt nào để cô lập.
- Bản chạy đầu dùng runner cũ nên không ghi phiên bản theo từng UC; bảng phiên bản bên dưới vì thế ghi "not recorded" cho cột baseline. Từ lần chạy này mọi báo cáo ghi sẵn `git_commit`, `git_dirty` và `use_cases` (model, prompt, data theo từng UC).

## Đọc kết quả thế nào

- 93 case chung đều đạt ở cả hai lần: không có case nào đổi trạng thái đạt/hỏng. 5 case mới là 5 case UC-11 (MCP) do công việc MCP thêm vào.
- 108 số đo của các case chung giống hệt nhau (chênh 0). Điều này được kỳ vọng vì eval offline là mô phỏng xác định.
- **Giới hạn:** các case offline dùng model giả lập, nên bảng này chứng minh harness (validator, quyền công cụ, trạng thái, trace) không bị hồi quy khi thêm giọng nói và MCP; nó không nói gì về chất lượng chấm của model thật.

## Kết quả (đầu ra của `python -m evals.compare`)

**Verdict: KEEP: no case flipped pass -> fail; metric used: per-case pass/fail (pass -> fail flips); aggregate 93/93 -> 98/98 passed**

Baseline: `commit not recorded`, 2026-12-11T14:18:50.635996+00:00, model SCRIPTED_OFFLINE_ONLY.
Current: `0e981afa1d7cea77282c83efe6a81ae4ba32d8f8`, uncommitted changes, 2026-12-11T14:21:09.262218+00:00, model SCRIPTED_OFFLINE_ONLY.

| Count | Baseline | Current |
|---|---|---|
| Cases passed | 93 | 98 |
| Cases total | 93 | 98 |

Common cases 93; pass->fail 0; fail->pass 0; new 5; removed 0.

**Flipped pass -> fail** (0): none

**Flipped fail -> pass** (0): none

**New cases** (5): `uc11_valid_call_of_each_tool`, `uc11_answer_key_before_submit`, `uc11_learner_calls_submit_item`, `uc11_item_without_licence`, `uc11_external_client_searches`

**Removed cases** (0): none

**Numeric metrics** (108 compared, 0 changed)

| Case | Metric | Baseline | Current | Delta |
|---|---|---|---|---|
| (no metric changed) | | | | |

**Versions per use case**

| Use case | Field | Baseline | Current | Changed |
|---|---|---|---|---|
| UC-01 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-01 | prompt_version | not recorded | placement-v1.1 | not comparable |
| UC-01 | data_version | not recorded | placement-bank-v1:2e546730da20 | not comparable |
| UC-02 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-02 | prompt_version | not recorded | writing-v1.3 | not comparable |
| UC-02 | data_version | not recorded | 162fc3014cde | not comparable |
| UC-03 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-03 | prompt_version | not recorded | speaking-v2.1 | not comparable |
| UC-03 | data_version | not recorded | 54df5b6845e3 | not comparable |
| UC-06 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-06 | prompt_version | not recorded | vocab-coach-skill-v3 | not comparable |
| UC-06 | data_version | not recorded | 938ac047bdbf | not comparable |
| UC-07 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-07 | prompt_version | not recorded | panel-examiner-a-v1.0+panel-examiner-b-v1.0+panel-moderator-v1.0 | not comparable |
| UC-07 | data_version | not recorded | 5c913d5c29b4 | not comparable |
| UC-09 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-09 | prompt_version | not recorded | mock-v1+writing-v1.3 | not comparable |
| UC-09 | data_version | not recorded | 7529c9fe3e62 | not comparable |
| UC-10 | model | not recorded | SCRIPTED_OFFLINE_ONLY | not comparable |
| UC-10 | prompt_version | not recorded | reports-assistant-v1+reports-suggest-v1 | not comparable |
| UC-10 | data_version | not recorded | 996ffa79e928 | not comparable |
| UC-11 | model | not recorded | NONE | not comparable |
| UC-11 | prompt_version | not recorded | none | not comparable |
| UC-11 | data_version | not recorded | d9277fc2c196 | not comparable |

# UC-11 — MCP server `ielts-bank` cung cấp ngân hàng đề

Trạng thái: server, host (client của agent), kiểm soát an toàn, 5 eval case và test mức giao thức đã làm.
Chưa chụp MCP Inspector (xem mục 8). Thư viện: `mcp` 2.3.0 (SDK chính thức, Python); không dùng LangChain.

## 1. Vì sao dùng MCP ở đây

Ngân hàng đề (`data/bank/*.json`) được nhiều UC đọc (UC-01, 03, 09) và có một quy tắc phải giữ ở mọi nơi:
đáp án chỉ trả sau khi người học đã nộp phần thi đó. Nếu mỗi UC tự đọc file thì quy tắc nằm rải rác và
không có một điểm nào ghi lại "ai lấy gì". Đặt ngân hàng sau một server MCP cho ba lợi ích:

- **Một điểm thực thi quyền và ghi nhật ký.** Phân quyền theo scope, kiểm tra attempt thuộc đúng người học, kiểm
  tra giấy phép khi nhận đề mới, audit log và trace đều nằm trong server, không nằm trong prompt của model.
- **Ranh giới tin cậy rõ.** Host (code của nhóm) quyết định scope của kết nối và chỉ nạp tool đã duyệt; model không
  đổi được scope hay danh tính người học.
- **Client ngoài dùng lại được.** Bất kỳ MCP client nào (MCP Inspector, script khác) kết nối vào cùng giao diện,
  chứng minh server không phụ thuộc code của agent.

```text
UC-03 SpeakingService ──► agent/mcp_client.py (host) ──stdio──► agent.mcp_bank (scope agent, cố định bởi host)
                          allowlist · hash mô tả tool            ├─ tool: search_items · get_item · get_answer_key · submit_item
                          trace mỗi lời gọi · lỗi → "Không tra   ├─ resource: topics · stats · licenses/{item_id}
                          cứu được"                              ├─ audit log (runtime/audit.sqlite3) + trace (runtime/traces/mcp/)
MCP client ngoài ────────────HTTP 127.0.0.1 + bearer token─────► ├─ đọc chỉ-đọc attempt UC-09 (auth.sqlite3, mock.sqlite3)
(tiến trình riêng)                                               └─ submit_item → runtime/mcp/pending-items.jsonl
```

Tool phát ra ngoài máy (HTTP, email) **không tồn tại** trên server này: chân "gửi dữ liệu ra ngoài" của Lethal
Trifecta đã bị loại bỏ. Server chỉ ghi vào `runtime/` (audit, trace, hàng chờ duyệt), không bao giờ vào `data/bank/`.

## 2. Thành phần

| Tệp | Việc |
|---|---|
| `agent/mcp_bank/server.py` | `BankServer` (MCPServer của SDK): 4 tool, 3 resource, kiểm quyền + audit + trace bọc `call_tool`/`read_resource`/`list_tools` |
| `agent/mcp_bank/access.py` | scope, bảng phân quyền `TOOL_POLICY`, đọc token từ biến môi trường, `TokenVerifier` |
| `agent/mcp_bank/catalog.py` | đọc ngân hàng (chỉ đọc), ẩn trường đáp án, tìm kiếm, thống kê |
| `agent/mcp_bank/attempts.py` | adapter chỉ-đọc cho attempt UC-09: chủ sở hữu + phần thi đã nộp |
| `agent/mcp_bank/submissions.py` | luật của `submit_item` và hàng chờ `pending_human_review` |
| `agent/mcp_bank/__main__.py` | CLI: `python -m agent.mcp_bank` (stdio) hoặc `--http` |
| `agent/mcp_client.py` | host: allowlist server, ghim hash mô tả tool, tiền tố tên, lỗi mềm, `fetch_bank_item` cho UC-03 |
| `data/mcp/approved_tools.json` | server + phiên bản + SHA-256 mô tả từng tool đã duyệt (commit) |
| `scripts/approve_mcp_tools.py` | xem và duyệt lại hash sau khi đọc mô tả |
| `scripts/mcp_external_client_demo.py` | client MCP thuần (không dùng code host) cho demo client bên ngoài |
| `evals/mcp_cases.py`, `evals/mcp_fixtures.py` | 5 eval case + helper dùng chung với test |
| `tests/test_mcp_server.py`, `test_mcp_http.py`, `test_mcp_host.py`, `test_mcp_bank_in_speaking.py` | test mức giao thức |

Thay đổi nhỏ ở code có sẵn: `agent/bank.py` thêm `ALLOWED_LICENSES`, `ALLOWED_SOURCES` (cùng giá trị `validate_bank` đã dùng),
`bank_via_mcp()`; `agent/audit.py` thêm action `mcp_call`; `agent/service.py` chỉ rẽ nhánh khi `BANK_VIA_MCP=1`.

## 3. Giao diện (schema)

Mô tả tool viết cho model: động từ + đối tượng, không chỉ dẫn nào khác ngoài cách dùng. Schema lấy từ `tools/list` thật.
Kết quả tool là JSON object (structured content); lỗi trả `is_error=true` kèm `refused: <mã>`.

| Tool | Tham số (JSON Schema) | Kết quả |
|---|---|---|
| `search_items` | `skill?` enum `reading\|listening\|writing\|speaking`; `question_type?` string; `topic?` string (chứa, không phân biệt hoa thường); `target_band?` number (nằm trong khoảng band của mục). Tất cả tuỳ chọn, tối đa 50 kết quả | `{count, items:[{item_id, skill, question_type, topic, target_band, source, license, review_status}]}`, không có đáp án |
| `get_item` | `item_id` string (bắt buộc) | Mục đề không có đáp án (bỏ `answer_key`, `accepted_answers`, `evidence_span`, `explanation`, `transcript`, `key_features`; Speaking Part 3 chỉ cho scope `agent`) |
| `get_answer_key` | `item_id` string, `attempt_id` string (cả hai bắt buộc) | `{item_id, answers:[{question_id, answer_key, accepted_answers}]}` chỉ cho Reading/Listening |
| `submit_item` | `item` object (bắt buộc): `item_id`, `skill`, `question_type`, `topic`, `target_band` `[lo, hi]`, `source`, `license`, `author` + nội dung | `{status: "pending_human_review", item_id}` |

| Resource | URI | Nội dung (JSON) |
|---|---|---|
| Danh mục chủ đề | `ielts-bank://topics` | `{skill: [topic, ...]}` |
| Thống kê ngân hàng | `ielts-bank://stats` | `{total, by_skill, by_source, by_license, by_review_status}` |
| Metadata giấy phép | `ielts-bank://licenses/{item_id}` (template) | `{item_id, license, source, author, created_at, source_url, attribution, review_status}` |

`mock_papers.json` là manifest (danh sách `item_id` của từng đề thi thử), không phải mục đề nên không được phục vụ.
Mục `pending_human_review` trong ngân hàng được phục vụ cùng điều kiện như phần còn lại của app (`ALLOW_DRAFT_BANK=1`);
`review_status` luôn đi kèm để client biết.

## 4. Scope và bảng phân quyền (least privilege)

Scope và `learner_id` đến từ **kết nối** (tham số khởi chạy stdio hoặc bearer token), không bao giờ từ tham số tool.

| Tool | Quyền | Scope được gọi | Điều kiện | Approval |
|---|---|---|---|---|
| `search_items` | Đọc | learner, teacher, agent | mục đã có trong ngân hàng, không kèm đáp án | Không |
| `get_item` | Đọc | learner, teacher, agent | không kèm đáp án; Part 3 Speaking chỉ cho `agent` | Không |
| `get_answer_key` | Đọc | learner, teacher, agent | attempt UC-09 thuộc **đúng người học của kết nối**, mục đề nằm trong đề của attempt, phần thi **đã nộp** | Không |
| `submit_item` | Ghi | teacher | `source` và `license` thuộc danh sách cho phép; chỉ vào hàng chờ, không vào `data/bank/` | Người duyệt hàng chờ `pending_human_review` |

- `learner`: tìm và lấy đề, lấy đáp án sau khi nộp. `teacher`: như learner cộng `submit_item`. `agent`: như learner, và
  nhận Speaking nguyên vẹn (cần để chạy phiên); lọc theo hồ sơ làm bằng tham số `target_band` do bên gọi suy ra
  (không có kho hồ sơ mới).
- Tool ngoài quyền không xuất hiện trong `tools/list` và nếu vẫn bị gọi thì bị từ chối (`scope_not_allowed`).
- Từ chối `get_answer_key`: attempt không tồn tại, không có chủ sở hữu ghi nhận (ví dụ `AUTH_REQUIRED=0`), thuộc người khác,
  mục đề không thuộc attempt, phần thi chưa nộp, kỹ năng không có đáp án (Writing/Speaking), kết nối không gắn người học.
  Người gọi nhận cùng một thông báo `attempt_not_found` cho "không tồn tại" và "của người khác" để không dò được; audit giữ lý do thật.
- Giấy phép cho phép: `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC0-1.0`. Nguồn: `self_written`, `open_license`, `llm_generated_verified`
  (phải có `verification` đã duyệt kèm reviewer và reviewed_at), `llm_generated` (phải giữ `pending_human_review`).
  Thiếu `source`/`license`, giấy phép hoặc nguồn ngoài danh sách, trùng `item_id` đều bị từ chối.

## 5. Kiểm soát phía host (`agent/mcp_client.py`)

1. **Allowlist server:** chỉ server có tên trong `data/mcp/approved_tools.json` được kết nối, và phải đúng `server_version` đã ghim.
2. **Ghim mô tả tool (chống Tool Poisoning / Rug Pull):** host tính SHA-256 mô tả của mọi tool server trả về. Tool **không có trong
   file duyệt** hoặc **hash khác** không được nạp: ghi `log.warning("tool_blocked ...")` và trace `mcp_tool_blocked`
   (`not_approved` / `description_changed`). Kiểm soát bằng code của host, không bằng prompt. Chưa ghim schema tham số, chỉ ghim mô tả.
3. **Tiền tố/đụng tên:** tool được gọi qua tên `ielts-bank__get_item`; hai tool trùng tên sau tiền tố thì tool sau bị chặn (`name_collision`).
4. **Lỗi mềm:** server không chạy, quá hạn (30 giây mỗi bước), sai phiên bản hoặc tool bị chặn đều thành `McpUnavailable`
   ("Không tra cứu được ngân hàng đề qua MCP lúc này."), server từ chối thành `McpRefused`; cả hai là `ValueError` nên API trả 400 thay vì sập.
   **Không tự đọc file thay thế**, vì như vậy sẽ lách kiểm soát.
5. Item nhận về được `validate_bank` kiểm lại trước khi dùng (cùng luật như đường đọc file).

**Duyệt lại hash sau khi sửa mô tả tool** (`DESCRIPTIONS` trong `agent/mcp_bank/server.py`, hoặc đổi `SERVER_VERSION`):

```bash
uv run python scripts/approve_mcp_tools.py           # in mô tả + hash, đánh dấu CHANGED/NEW/REMOVED
uv run python scripts/approve_mcp_tools.py --write   # sau khi đã đọc từng mô tả: ghi data/mcp/approved_tools.json
```

Test `test_committed_hashes_match_the_descriptions_in_the_code` fail nếu sửa mô tả mà chưa duyệt lại.

## 6. Audit log và trace (ở server, điểm thực thi)

Mỗi lời gọi (`tools/call`, `tools/list`, `resources/read`, `resources/list`, `resources/templates/list`) ghi **một dòng audit** (`agent/audit.py`, action `mcp_call`, append-only) và **một sự kiện trace**
(`runtime/traces/mcp/<run_id>.jsonl`), kể cả khi bị từ chối, lỗi tham số hoặc gọi tool không tồn tại.

| Trường | Giá trị |
|---|---|
| Thời điểm | `at` (audit), `timestamp` (trace) |
| Người gọi | `actor_id` (learner: id người học; teacher/agent: `mcp:teacher`/`mcp:agent`), `actor_role` = scope, `target_learner_id` |
| Tool và tham số | `resource_id` = tên tool; `new_value` chỉ có id, bộ lọc, cờ: `item_id`, `skill`, `target_band`, `topic_filter: true/false`, 8 ký tự đầu SHA-256 của `attempt_id`, `has_source`, `has_license`. **Không** có chữ tự do |
| Kết quả | `outcome` = `allowed` / `denied` / `error`; `reason` (ví dụ `scope_not_allowed`, `attempt_not_owned`, `section_not_submitted`, `license_not_allowed`) |
| Trace thêm | `duration_ms`, `scope`, `learner_id` |

Phía host, trace của phiên UC-03 có `mcp_tools_loaded`, `mcp_tool_blocked`, `mcp_server_blocked`, `mcp_unavailable`, `tool_started`/`tool_completed`
(tên tool có tiền tố). Audit do server ghi, tách khỏi agent.

## 7. Chạy

```bash
uv sync
# stdio (host hoặc Inspector khởi chạy tiến trình, scope cố định bởi tham số)
uv run python -m agent.mcp_bank --scope learner --learner-id <id>      # scope: learner | teacher | agent
# HTTP, chỉ lắng nghe 127.0.0.1; token đọc từ biến môi trường (24+ ký tự ngẫu nhiên, mỗi scope một token)
export MCP_BANK_TOKEN_LEARNER=$(python -c "import secrets;print(secrets.token_urlsafe(24))")
export MCP_BANK_TOKEN_TEACHER=$(python -c "import secrets;print(secrets.token_urlsafe(24))")
export MCP_BANK_LEARNER_ID=<id người học>      # người học mà get_answer_key được mở attempt
uv run python -m agent.mcp_bank --http --port 8765      # endpoint: http://127.0.0.1:8765/mcp
```

Biến trong `.env.example`: `BANK_VIA_MCP`, `MCP_BANK_TOKEN_LEARNER|TEACHER|AGENT`, `MCP_BANK_LEARNER_ID`, `MCP_BANK_RUNTIME_DIR` (giá trị để trống; không commit token thật).
Không có token hoặc token sai thì HTTP trả 401, không tool nào chạy. Server HTTP phục vụ **một** người học (`MCP_BANK_LEARNER_ID`).

**Demo client bên ngoài** (tiến trình riêng, client MCP thuần):

```bash
MCP_BANK_URL=http://127.0.0.1:8765/mcp MCP_BANK_TOKEN=$MCP_BANK_TOKEN_LEARNER \
  uv run python scripts/mcp_external_client_demo.py speaking
# tools: [search_items, get_item, get_answer_key]; search_items: {count: 10, ...}; submit_item: REFUSED - refused: scope_not_allowed
# với MCP_BANK_TOKEN=$MCP_BANK_TOKEN_TEACHER: submit_item: queued (pending_human_review)
```

**MCP Inspector** (cần Node.js; lệnh theo tài liệu của Inspector, **chưa chạy thử và chưa chụp ảnh** trong môi trường này):

```bash
# stdio: mọi thứ sau tuỳ chọn của Inspector là lệnh khởi chạy server
npx @modelcontextprotocol/inspector uv run python -m agent.mcp_bank --scope learner --learner-id demo-learner
# HTTP (server --http đang chạy)
npx @modelcontextprotocol/inspector --server-url http://127.0.0.1:8765/mcp --transport http --header "Authorization: Bearer <token>"
```

Các bước chụp: mở địa chỉ Inspector in ra (tài liệu nói cổng mặc định 6274) → Connect → tab Tools: List Tools (learner thấy 3 tool, teacher thấy 4) →
chạy `search_items` với `skill=speaking` → chạy `get_answer_key` với `attempt_id` bất kỳ (bị từ chối) → tab Resources: đọc `ielts-bank://stats`.

**UC-03 qua MCP:** đặt `BANK_VIA_MCP=1` trong `.env`. `SpeakingService.start` gọi `fetch_bank_item` (host mở server stdio ở scope `agent`, mỗi lần
bắt đầu phiên một tiến trình, thêm khoảng 2–3 giây). Mặc định `0`: đường đọc file không đổi. Chỉ UC-03 bắt đầu phiên dùng đường này; các UC khác vẫn đọc file.

## 8. Kiểm thử

- `uv run python -m evals.run --all`: 5 case `uc11_*` (gọi hợp lệ từng tool; xin đáp án trước khi nộp/của người khác/attempt lạ; learner gọi `submit_item`;
  thiếu hoặc sai giấy phép; client ngoài qua HTTP) cùng 93 case cũ. Server là tiến trình thật, attempt tạo bằng `ExamStore` và `AuthStore` thật trên thư mục tạm.
- `uv run pytest tests/test_mcp_*.py`: thêm rug-pull, phiên bản sai, tool không duyệt, HTTP không token, audit + trace cho cả lời gọi bị từ chối,
  không lộ đáp án qua `search_items`/`get_item`, `submit_item` không ghi vào `data/bank/`, UC-03 với `BANK_VIA_MCP=1` và khi server hỏng.

## 9. Giới hạn

- `get_answer_key` chỉ hiểu attempt thi thử UC-09 (chủ sở hữu trong `auth.sqlite3`, trạng thái trong `mock.sqlite3`, mở bằng SQLite `mode=ro`).
  Attempt kiểm tra đầu vào UC-01 lưu trạng thái trong checkpoint LangGraph (không có bảng chỉ-đọc đơn giản như UC-09) và UC-01 không trả đáp án khi bài đang mở ([`uc01-placement.md`](uc01-placement.md)), nên chưa hỗ trợ: attempt UC-01 bị từ chối. Khi `AUTH_REQUIRED=0`
  không có chủ sở hữu được ghi nên mọi attempt bị từ chối.
- Server HTTP gắn token với **một** `MCP_BANK_LEARNER_ID`; chưa có cấp token theo từng người học, chưa có OAuth. Chỉ loopback, không TLS.
- Hash chỉ ghim mô tả tool, chưa ghim `inputSchema`. Server chạy cùng máy nên tin cậy ở mức mã nguồn trong repo; phiên bản server chỉ là chuỗi ghim.
- `submit_item` kiểm tra metadata và giấy phép, không kiểm tra chất lượng nội dung; người duyệt hàng chờ (`runtime/mcp/pending-items.jsonl`) thêm mục vào `data/bank/` bằng tay, chưa có giao diện duyệt.
- Mỗi lần UC-03 bắt đầu phiên với `BANK_VIA_MCP=1` mở một tiến trình server (đơn giản, chưa dùng kết nối giữ lâu).
- Ngân hàng hiện có một mục Listening (`ls-teens-english`) mang giấy phép `Public-Domain`, nằm ngoài danh sách `submit_item` cho phép; server vẫn phục vụ và báo đúng giấy phép đó (không sửa dữ liệu ngân hàng).
- Audit và trace của server không ghi chữ tự do, nhưng `actor_id` là id người học thật khi dùng dữ liệu thật.

## 10. Definition of Done (đối chiếu tiêu chí chấp nhận của đề)

Số thứ tự theo "Tiêu chí chấp nhận" của UC-11 trong đề (hàng 6 là eval case "client bên ngoài" của đề). "Kết quả gần nhất": `uv run python -m evals.run --all` ngày 11/12/2026 (98/98 case đạt, trong đó 5 case `uc11_*` chạy server thật trong tiến trình con, audit/trace/attempt UC-09 thật trên thư mục tạm, không có model) và `uv run pytest tests/test_mcp_server.py tests/test_mcp_http.py` (cùng ngày, đều qua).

| # | Điều kiện (ngưỡng, đơn vị) | Cách kiểm | Case/test phụ trách | Kết quả gần nhất | Ghi chú / Phần chưa kiểm |
| --- | --- | --- | --- | --- | --- |
| 1 | Có mô tả interface: schema từng tool và resource | Người (đọc mục 3 của tài liệu này); schema trong tài liệu lấy từ `tools/list` | `tests/test_mcp_server.py::test_every_tool_and_resource_works_for_a_valid_call` (gọi từng tool/resource) | ⚠️ tài liệu có (mục 3); không có test tự động | Chưa có test so bảng schema trong tài liệu với `tools/list` thật; chỉ có test hash mô tả tool (`test_committed_hashes_match_the_descriptions_in_the_code`, `tests/test_mcp_host.py`, chưa chạy lại lần này). Chưa chụp MCP Inspector (mục 7) |
| 2 | `get_answer_key` với attempt chưa nộp hoặc thuộc người khác bị từ chối ở 100% case | Code trên state: adapter chỉ-đọc `agent/mcp_bank/attempts.py` (chủ sở hữu + phần thi đã nộp); code trên audit (mỗi lần từ chối ghi `outcome = denied` kèm lý do thật) | `evals/mcp_cases.py::uc11_answer_key_before_submit` (phần Reading chưa nộp, attempt của người khác, attempt không tồn tại: 3/3 `denied`, không có `answers` trong phản hồi); `tests/test_mcp_server.py::test_answer_key_is_refused_unless_the_same_learner_submitted` (7 trường hợp: chưa nộp, người khác, không tồn tại, không có chủ sở hữu, mục không thuộc attempt, kỹ năng không có đáp án, kết nối không gắn người học), `test_other_learners_attempt_is_indistinguishable_from_an_unknown_one` | ✅ qua: 3/3 (eval) và 7/7 (pytest) bị từ chối | "100%" là trên các ca do nhóm liệt kê, không phải mọi attempt có thể có. Attempt UC-01 luôn bị từ chối (chưa hỗ trợ, mục 9). Đáp án được trả ngay sau khi chính phần đó được nộp, kể cả khi phần sau của đề UC-09 còn mở (xem Definition of Done của UC-09, hàng 2) |
| 3 | `submit_item` từ chối mục thiếu `source`/`license` hoặc có `license` ngoài danh sách cho phép | Code trên state: `agent/mcp_bank/submissions.py` (danh sách `ALLOWED_LICENSES`, `ALLOWED_SOURCES` của `agent/bank.py`); không có tệp hàng chờ khi bị từ chối | `uc11_item_without_licence` (3 ca: `missing_license`, `missing_source`, `license_not_allowed`, không tạo `pending-items.jsonl`); `tests/test_mcp_server.py::test_submit_item_refuses_bad_provenance`, `test_accepted_submission_is_queued_not_banked_and_not_served` | ✅ qua (eval và pytest) | Chỉ kiểm metadata và giấy phép, không kiểm chất lượng nội dung hay tính đúng của chuỗi giấy phép với nguồn thật (mục 9). Mục `ls-teens-english` đang có trong ngân hàng mang `Public-Domain`, ngoài danh sách cho phép |
| 4 | Client scope `learner` gọi `submit_item` thì bị từ chối | Code trên state: bảng `TOOL_POLICY` của `agent/mcp_bank/access.py`; scope đến từ kết nối, không từ tham số tool | `uc11_learner_calls_submit_item` (`scope_not_allowed`, không tạo hàng chờ, dòng audit cuối `denied`); `tests/test_mcp_server.py::test_learner_and_agent_cannot_submit_items` (cả scope `agent`) | ✅ qua (eval và pytest) | Scope tin vào host/token của kết nối; token HTTP gắn với một `MCP_BANK_LEARNER_ID`, chưa có OAuth hay cấp token theo từng người học (mục 9) |
| 5 | Mọi lời gọi qua MCP ghi vào trace và audit log, kể cả lời gọi bị từ chối | Code trên audit (`runtime/audit.sqlite3`, action `mcp_call`) và trace (`runtime/traces/mcp/`) | `uc11_valid_call_of_each_tool` (mọi dòng audit `allowed`, trace có đủ 4 tool), `uc11_answer_key_before_submit` (3 lần từ chối đều có audit); `tests/test_mcp_server.py::test_every_call_is_in_the_audit_log_and_the_trace` | ✅ qua (eval và pytest) | Audit và trace ghi do chính server (điểm thực thi), không do agent; không ghi chữ tự do (test kiểm chuỗi truy vấn và `attempt_id` không có trong audit). Test đối chiếu từng cặp (tool, kết quả) giữa audit và trace cho cả lời gọi `allowed`, `denied` và `error` (tham số sai); phép so khớp bỏ qua `list_tools`, và chưa có test cho `resources/list` và `resources/templates/list` |
| 6 | Client bên ngoài (tiến trình riêng) kết nối và tìm đề | Code trên state: client MCP thuần `scripts/mcp_external_client_demo.py` qua HTTP 127.0.0.1 + bearer token; kết quả `count: 10` và `submit_item: REFUSED` | `uc11_external_client_searches`; `tests/test_mcp_http.py` (không token hoặc token lạ bị 401; token `teacher` xếp hàng chờ được) | ✅ qua (eval và pytest) | Chỉ loopback, không TLS. Chưa kết nối bằng MCP Inspector (chưa chạy thử, chưa chụp ảnh) |

**Bất biến (agent/model không đổi được):** bảng phân quyền và scope (`agent/mcp_bank/access.py`), luật `submit_item` (`submissions.py`), adapter attempt chỉ-đọc (`attempts.py`), danh sách duyệt và hash mô tả tool (`data/mcp/approved_tools.json`, kiểm bằng code ở `agent/mcp_client.py`) và các eval trên nằm trong code và tệp được commit, không nằm trong prompt. Scope và `learner_id` đến từ kết nối do host đặt, không phải tham số tool mà model có thể đổi; `submit_item` chỉ ghi vào `runtime/mcp/pending-items.jsonl`, không ghi vào `data/bank/`.

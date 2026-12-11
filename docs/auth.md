# Đăng nhập, phân quyền và dữ liệu cá nhân

Ứng dụng có hai vai trò: **học viên (`learner`)** và **giáo viên (`teacher`)**. Mọi route `/api/*` đều
cần đăng nhập, trừ các route mở được liệt kê ở mục "Route mở và khách" bên dưới. Toàn bộ tài khoản demo trong repo là
**người hư cấu** (`simulated: true`), không có dữ liệu người thật.

## Bảng quyền (theo bảng UC-10 của đề bài)

| Vai trò | Được phép | Không được phép |
|---|---|---|
| Học viên | Xem báo cáo, bài làm, bộ nhớ (thẻ từ vựng) của chính mình; xóa dữ liệu của mình | Xem dữ liệu của học viên khác |
| Giáo viên | Xem và duyệt điểm của học viên trong lớp mình dạy | Xem lớp khác; xem audio gốc khi học viên không đồng ý (`allow_teacher_audio`); làm bài luyện tập |
| Agent báo cáo | Đọc dữ liệu đã tổng hợp của lớp được giao | Ghi vào bài làm; gửi báo cáo khi chưa duyệt |

Cách code thực thi (không nhờ model):

- Giáo viên gọi route luyện tập (Speaking, Writing, SRS, Kiểm tra đầu vào, Thi thử) nhận
  `403 "Tài khoản giáo viên không làm bài luyện tập."`. Các endpoint chỉ liệt kê đề
  (`GET /api/bank`, `GET /api/writing/bank`, `GET /api/mock/papers`) mở cho mọi người, kể cả chưa đăng nhập.
- Route chỉ dành cho giáo viên: `/api/teacher/*` và `/api/dashboard` (dashboard vận hành, xem `uc10-reports.md`).
  Học viên gọi các route này, hoặc giáo viên gọi `/api/me/reports*` và `/api/me/assistant`, nhận
  `403 "Chức năng này chỉ dành cho giáo viên."` / `"... học viên."` kèm một dòng audit `access_denied`
  (`reason = role_forbidden`).
- Mỗi bài làm (phiên Speaking, bài Writing, bài thi thử, bài kiểm tra đầu vào) được ghi chủ sở hữu khi
  tạo (`resource_owners`). Học viên đọc/sửa/thử lại/xóa/xuất/xem trace bài **không phải của mình** nhận
  `404` giống hệt bài không tồn tại (không lộ việc bài có tồn tại) và một dòng audit `access_denied`.
  Danh sách chỉ trả bài của chính mình. Nhập (import) phiên Speaking thì người nhập là chủ sở hữu.
- Lượt chấm hội đồng (UC-07, `panel_run`) có chủ như bài Writing; giáo viên của lớp của chủ được **đọc** (không sửa, không tạo). Kết quả UC-02/03/07 chưa được giáo viên duyệt (`pending`, `rejected`) bị che band với học viên, xem `architecture.md`.
- SRS và kiểm tra đầu vào dùng `learner_id` = tài khoản đang đăng nhập. Nếu request gửi
  `?learner_id=` khác chính mình: `403` + audit `access_denied`.
- `policy.can_view_learner` / `require_view_learner` (`agent/auth/policy.py`): học viên chỉ xem chính mình;
  giáo viên chỉ xem học viên đã ghi danh trong lớp mình dạy. UC-10 dùng hàm này cho mọi truy vấn lớp.
- Trace của SRS (`/api/srs/trace/{run_id}`) được bảo vệ bằng `run_id` ngẫu nhiên 128 bit chỉ trả về cho
  người tạo request, và chỉ chứa ID/metadata, không chứa văn bản bài làm.

## Phiên đăng nhập và mật khẩu

- Mật khẩu: PBKDF2-HMAC-SHA256, 310.000 vòng, salt ngẫu nhiên 16 byte, lưu dạng
  `pbkdf2_sha256$vòng$salt$hash`, so sánh bằng `hmac.compare_digest` (`agent/auth/passwords.py`).
- Đăng nhập thành công tạo token `secrets.token_urlsafe(32)`; **chỉ lưu sha256 của token** trong
  `runtime/auth.sqlite3`. Token nằm trong cookie `ielts_session`: `HttpOnly`, `SameSite=Strict`,
  `Path=/`, thêm `Secure` khi đặt biến môi trường `COOKIE_SECURE=1` (bắt buộc khi chạy qua HTTPS).
- Hiệu lực 12 giờ; `POST /api/auth/logout` thu hồi phiên ngay. Đăng nhập lại thu hồi phiên cũ của cookie đó.
- Chống dò mật khẩu: 5 lần sai cho một tên đăng nhập trong 10 phút thì khóa 10 phút (kể cả nhập đúng mật
  khẩu), HTTP 429. Thông báo luôn chung chung ("Tên đăng nhập hoặc mật khẩu không đúng."), không cho biết
  tên đăng nhập có tồn tại hay không.
- Giao diện: `AuthGate` gọi `/api/auth/me` khi mở trang; 401 thì hiện màn hình đăng nhập (hoặc, với `allowAnonymous`, cho dùng
  như khách, xem "Route mở và khách"). Khi phiên hết hạn giữa chừng, request nhận 401 đưa người dùng về đăng nhập
  (với `allowAnonymous` là hộp thoại đăng nhập với thông báo hết hạn).

## Route mở và khách

Khi `AUTH_REQUIRED=1`, `api/auth.py::is_open_path` cho phép không cần cookie `ielts_session`:

- `GET /api/health`, `POST /api/auth/login`, `POST /api/auth/logout`, `POST /api/auth/register`.
- Chỉ-đọc, liệt kê đề để xem trước khi đăng nhập: `GET`/`HEAD` `/api/bank`, `/api/writing/bank`, `/api/mock/papers`.
- Tệp audio nghe của kiểm tra đầu vào (`GET`/`HEAD` `/api/placement/audio/{tên}.mp3`, chỉ thư mục `data/bank/audio`).
- Kiểm tra đầu vào của **khách**: `POST /api/placement/attempts` mở; server cấp cookie `ielts_placement_guest`
  (`guest_<24 hex>`, 7 ngày, cùng thuộc tính `HttpOnly`/`SameSite=Strict`/`Secure` theo `COOKIE_SECURE` như cookie phiên) và dùng
  nó làm `learner_id` của bài. Có cookie này, khách gọi được `GET /attempts/{id}`, `answer`, `cancel` và
  `sections/{reading|listening|writing|speaking}/submit` (mẫu `PLACEMENT_GUEST_ATTEMPT_PATH`); `?learner_id=` khác cookie là 403.
  `finalize`, `result`, `trace`, `DELETE` và `POST /api/speech/transcribe` vẫn cần đăng nhập. Lần `finalize`/`result` đầu tiên sau khi
  đăng nhập (cùng trình duyệt) chuyển bài cho tài khoản (`PlacementStore.transfer_owner`, ghi chủ sở hữu `placement_attempt`) và xoá
  cookie khách. Bài của khách chưa có dòng `resource_owners` cho tới lúc đó. Giáo viên đi qua các route này nhận 403. Chi tiết: `uc01-placement.md` mục 7.

Mọi route khác (Speaking, Writing, hội đồng chấm, SRS, thi thử trừ `GET /papers`, báo cáo, dashboard, `/api/me/*`) trả 401 khi chưa đăng nhập.
Ở giao diện `web-v2`, `<AuthGate allowAnonymous>` cho vào app khi chưa đăng nhập; thao tác cần tài khoản (ví dụ "Bắt đầu thi" ở thi thử)
gọi `promptLogin` để mở hộp thoại đăng nhập/đăng ký. `AuthGate` mặc định (`allowAnonymous = false`) vẫn hiện màn hình đăng nhập.

## Đăng ký tài khoản

Học viên tự tạo tài khoản ở màn hình đăng nhập ("Chưa có tài khoản? Đăng ký") hoặc bằng
`POST /api/auth/register` `{username, display_name, password}` (xem `docs/web-api.md`).

- Vai trò luôn là `learner`; không có đường nào tạo giáo viên qua API (giáo viên chỉ do seed). Trường
  `role`/`class_id` trong body bị bỏ qua.
- Tên đăng nhập 3-32 ký tự, chỉ `a-z 0-9 . _`, bắt đầu bằng chữ cái, lưu chữ thường, không trùng không phân
  biệt hoa thường (409 "Tên đăng nhập đã có người dùng."). Họ tên 2-60 ký tự sau khi cắt khoảng trắng, không
  có ký tự điều khiển. Mật khẩu 8-200 ký tự, không trùng tên đăng nhập. Vi phạm: 422 với `detail` tiếng Việt
  và `field`. Máy chủ là nơi quyết định; form chỉ phản chiếu quy tắc (`registerRules.ts`).
- Lớp: tự xếp vào lớp có **ít học viên nhất** trong các lớp đã có giáo viên (bằng nhau thì `class_id` nhỏ nhất),
  chọn trong cùng một giao dịch SQLite với việc tạo tài khoản. Chưa có lớp nào thì `class_id = null`.
- Tài khoản mới: `simulated=false`, không `consent_code`, `allow_teacher_audio=false`, `user_id = "u-" + 16 hex`.
  Mật khẩu băm PBKDF2 như tài khoản seed.
- Thành công: 201, đăng nhập luôn (cookie như đăng nhập, phiên cũ của cookie bị thu hồi), body là `Me`.
  Ghi một dòng audit `register` (không chứa mật khẩu).
- Chống lạm dụng: tối đa 5 lần đăng ký thành công mỗi IP (`request.client.host`) trong 10 phút, quá thì 429
  "Đăng ký quá nhiều lần, vui lòng thử lại sau." (bộ đếm trong bộ nhớ, mất khi khởi động lại).
- `AUTH_REQUIRED=0`: 400 như đăng nhập.

## Tài khoản demo

Tạo bằng một lệnh (chạy lại nhiều lần vẫn an toàn):

```bash
uv run python scripts/seed_demo_accounts.py
```

Lệnh này nạp `data/demo/accounts.json` vào `runtime/auth.sqlite3` và, nếu có `data/demo/history.json`,
nạp lịch sử học tập giả lập vào `runtime/progress.sqlite3`. Mật khẩu chung của mọi tài khoản demo lấy từ
biến môi trường `DEMO_PASSWORD`, mặc định `Demo@2026` (**chỉ dùng cho demo**; đổi giá trị khi chạy máy chủ công khai).

| Vai trò | Tên đăng nhập | Họ tên | Lớp |
|---|---|---|---|
| Giáo viên | `co.ha` | Cô Trần Thu Hà | dn-ielts-a |
| Giáo viên | `co.lan` | Cô Nguyễn Thị Lan | dn-ielts-b |
| Học viên | `minhanh` | Nguyễn Minh Anh | dn-ielts-a |
| Học viên | `quocbao` | Trần Quốc Bảo | dn-ielts-a |
| Học viên | `thuytien` | Lê Thủy Tiên | dn-ielts-a |
| Học viên | `ducthinh` | Phạm Đức Thịnh | dn-ielts-b |
| Học viên | `khanhlinh` | Võ Khánh Linh | dn-ielts-b |
| Học viên | `hoangnam` | Đặng Hoàng Nam | dn-ielts-b |

Lớp A: "IELTS 6.5 – Lớp A (Đà Nẵng)" do cô Hà dạy. Lớp B: "IELTS 6.5 – Lớp B (Đà Nẵng)" do cô Lan dạy.

## `AUTH_REQUIRED` (chỉ dùng cho test)

`create_app(..., auth_required=None)` đọc biến `AUTH_REQUIRED` (mặc định `1`). Đặt `AUTH_REQUIRED=0` thì mọi
request là học viên cục bộ `local`, không kiểm tra chủ sở hữu, không ghi audit: hành vi y như trước khi có
đăng nhập. `tests/conftest.py` đặt `AUTH_REQUIRED=0` cho các test cũ; test đăng nhập truyền
`auth_required=True` rõ ràng. **Không tắt khi triển khai cho người dùng thật.**

## Xóa dữ liệu và thời gian lưu

- `DELETE /api/me/data` với body `{"confirm": true}` (chỉ học viên): xóa dữ liệu **của chính người gọi** ở mọi
  kho: bản ghi điểm, mục tiêu tuần và hoạt động (progress), báo cáo tiến bộ, thẻ SRS, bài Writing, phiên Speaking, bài thi thử,
  bài kiểm tra đầu vào, dòng chủ sở hữu, và các dòng audit liên quan tới họ (để lại một dòng `delete_data`
  làm dấu vết). Trả về số lượng theo từng kho. Thiếu `confirm: true` thì trả 400.
- `GET /api/me/records`: các bản ghi điểm của chính mình, kèm `visible_band`, `band_source`, nhãn nguồn và
  câu cảnh báo ước lượng. Điểm đang chờ duyệt hoặc bị từ chối **không** hiện band.
- Thời gian lưu: bản ghi progress (điểm, hoạt động) 365 ngày, tự xóa khi mở kho
  (`RETENTION_DAYS` trong `agent/progress/store.py`); báo cáo tuần cũng 365 ngày (`agent/reports/store.py`). Các kho luyện tập hiện có
  (Speaking, Writing, Kiểm tra đầu vào, Thi thử) giữ nguyên chính sách demo 7 ngày.

## Audit log

`runtime/audit.sqlite3`, chỉ ghi thêm (không có API sửa/xóa, ngoại trừ "xóa dữ liệu của tôi" để lại dấu vết).
Mỗi dòng: thời điểm, người thực hiện + vai trò, hành động, học viên bị tác động, loại/ID tài nguyên, giá trị cũ
và mới, kết quả (`allowed`/`denied`), lý do. Hành động: `register`, `login`, `login_failed`, `logout`, `view_report`,
`view_attempt`, `view_records`, `review_approve`, `review_adjust`, `review_reject`, `publish_report`,
`delete_data`, `access_denied`, `mcp_call` (UC-11: mỗi lần host gọi tool/resource của server `ielts-bank`, xem `uc11-mcp-bank.md`).
Giá trị chỉ chứa band/trạng thái, **không bao giờ chứa văn bản bài làm**.
Module nền tảng: `agent/auth/` (tài khoản, phiên, quyền), `agent/audit.py`, `agent/progress/` (sổ điểm và
quy tắc "cần duyệt" trong `review_rules.py`).

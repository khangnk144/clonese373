# CozySpeak v2 (giao diện mới)

Giao diện mới song song với `../web`: tông trắng + kem + hồng nhạt, thanh điều hướng ngang, trang chủ dạng thẻ.
v2 chỉ viết lại phần vỏ (nav, trang chủ, footer, theme); các màn hình chức năng được dùng lại từ v1 qua alias `@legacy`
(v1 không bị sửa, màu cũ được đổi sang palette mới ở bước build CSS).

## Chạy thử

1. Chạy backend (cổng 8000) như bình thường.
2. Chạy giao diện mới:

```bash
cd web-v2
npm install
npm run dev
```

3. Mở http://127.0.0.1:3001. Giao diện cũ vẫn chạy ở http://127.0.0.1:3000.

Kiểm tra kiểu và build: `npm run build`.

Quy ước thiết kế, token màu, bảng đổi màu: xem [design.md](./design.md).

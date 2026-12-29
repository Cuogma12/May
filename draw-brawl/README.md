# Nét Chiến

Game web vẽ quái và đối kháng vật lý. Giao diện tiếng Việt, màu cam san hô / xanh chanh / mực đen. Dự án nằm trong `May-Music/draw-brawl/`, chạy riêng bằng trình duyệt.

## Chạy trên máy

Cần Node.js 22.16 trở lên và npm. Mở terminal tại `draw-brawl`:

```powershell
npm ci
npm run dev
```

Mở địa chỉ Vite in trong terminal, thường là `http://127.0.0.1:5173`. Windows có thể bấm đúp `Run-NetChien.cmd` trong thư mục này. Script chỉ mở server; dừng bằng Ctrl+C.

Tại root repo May-Music có thể mở `Run-NetChien.cmd`, hoặc dùng `npm run game:setup` rồi `npm run game`. Các lệnh `game:build`, `game:test`, `game:test:e2e` cũng chạy được từ root.

## Cách chơi

1. Bảng vẽ của bạn ban đầu trống. Tự vẽ phần thân; game gắn tay/chân và dùng đúng nét vẽ đó khi đấu. Có bút, thêm mắt, tẩy, đổi màu, hoàn tác. Nút **Dùng mẫu** là tùy chọn. Tên tối đa 32 ký tự, bản vẽ tối đa 400 nét.
2. Chọn dáng đứng và một trong ba vũ khí: găng đấm nhanh, búa đánh mạnh, giáo đánh xa. Đổi dáng chỉ đổi khung vật lý, giữ bản vẽ; nút “Vẽ hộ tôi” tạo mẫu hình mới.
3. Đấu máy có đối thủ mẫu để tập; chế độ hai người bắt đầu với bảng vẽ riêng trống cho người 2. Đổi chế độ giữ riêng bản vẽ đối thủ máy và người 2.
4. Chọn đấu máy hoặc hai người cùng bàn phím, bấm **Lên sàn thôi!**.
5. Hết máu hoặc rơi khỏi sàn là thua. Sau 60 giây, ai còn nhiều máu hơn thắng; bằng nhau thì hòa.

| Điều khiển                 | Người 1                    | Người 2    |
| -------------------------- | -------------------------- | ---------- |
| Trái / phải                | A / D                      | ← / →      |
| Nhảy                       | W                          | ↑          |
| Đánh, giữ để đánh liên tục | F                          | L          |
| Tạm dừng                   | Esc hoặc nút trên màn hình | Dùng chung |

Điện thoại có nút cảm ứng cho người 1; chọn đấu máy. Hai người trên điện thoại cần bàn phím ngoài. Rời tab/mất focus tự tạm dừng và nhả input.

Lưu tối đa 12 quái trong localStorage. Bộ sưu tập hỗ trợ chọn lại, tải ảnh PNG nền trong suốt và xóa. Dữ liệu ở trình duyệt trên máy hiện tại, chưa đồng bộ thiết bị. Ứng dụng không gọi AI, không thu âm và không tải bản vẽ lên server.

Ô **Vẽ xong là cử động** xem thử đứng chờ, đi, nhảy và đánh ngay bằng bản vẽ đang chỉnh. Trong trận có nhịp bước chân, vươn tay đánh, co chân/duỗi thân lúc nhảy, nhún khi chạm đất và phản ứng trúng đòn. Đây là animation theo khung cơ thể gắn tự động; game không tự nhận diện và tách tay/chân đã vẽ bên trong một bức hình hoàn chỉnh. `animation.ts` chia sẻ các tư thế giữa Canvas preview và PixiJS.

## Kỹ thuật

- TypeScript + Vite, DOM/CSS cho giao diện, Canvas 2D cho bản vẽ.
- PixiJS cho sàn đấu, Rapier 2D WASM cho thân / tay / chân có khớp. Đấu trường và vật lý chỉ tải khi vào trận.
- Vòng lặp vật lý cố định 60 Hz. Đánh dùng vùng trúng đòn theo vị trí, hướng và thời gian hồi, không phụ thuộc tốc độ khung hình.
- Các khung nhân vật và preset được vẽ bằng code; không dùng asset game khác. Font Be Vietnam Pro và Bricolage Grotesque được đóng gói tại app, không cần gọi Google Fonts lúc chơi. Giấy phép font đi kèm các gói `@fontsource`.
- Chưa có phòng online, ghép trận, âm thanh, AI tạo hình hay nhận diện hình vẽ. Bản vẽ là ngoại hình; collider dùng ba khung có sẵn, không suy ra trọng lượng hoặc sức mạnh từ nét vẽ.
- Chế độ vẽ tự do chưa giới hạn 30 giây. Nên chốt cảm giác đánh trước khi thêm chế độ vẽ tính giờ.

## Kiểm tra

```powershell
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright chạy headless, không mở cửa sổ hoặc di chuyển chuột desktop. Có thể tái sử dụng Chromium cài sẵn bằng biến môi trường `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. Nếu đã mở dev server ở cổng 5173, đặt `NET_CHIEN_TEST_PORT=5173` để test dùng lại server và không đụng khóa Vite. Các bài test kiểm tra bảng trống mặc định, vẽ/hoàn tác, animation preview từ nét tự vẽ, chuyển chế độ, lưu/mở lại quái, xuất PNG, xử lý tên dạng HTML, trận đấu/tạm dừng/chơi lại và màn hình điện thoại. Ảnh kiểm tra nằm trong `.cache/`, không đưa vào Git. Chưa xác nhận bằng Safari trên iPhone thật.

Build tĩnh xuất ra `dist/`, có thể đưa lên hosting tĩnh sau. Không cần backend/database cho đấu máy và đấu hai người trên cùng máy. Chưa deploy.

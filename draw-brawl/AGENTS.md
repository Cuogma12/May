# Nét Chiến

- Game web nằm trong `May-Music/draw-brawl/`; thao tác tại thư mục này hoặc dùng npm script `game:*` ở root.
- Giao diện tiếng Việt, bảng màu cam san hô / xanh chanh / mực đen, không dùng theme Mây.
- Giữ mã dùng chung trong `drawing.ts`, `storage.ts`, `physics.ts`; không đưa xử lý vật lý vào UI.
- Dùng TypeScript + Vite, PixiJS và Rapier 2D. Không cần backend cho chế độ đấu máy / hai người cùng máy.
- Kiểm tra bằng `npm test`, `npm run build`, `npm run test:e2e`. Browser test phải headless, không lấy focus hoặc di chuyển chuột desktop.
- Không commit `node_modules`, `dist`, ảnh test, report hoặc bản vẽ cá nhân. Bản vẽ chỉ lưu localStorage, không gửi AI/server.

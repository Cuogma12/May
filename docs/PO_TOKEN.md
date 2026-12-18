# Thử nghiệm PO Token

Tích hợp tùy chọn `bgutil-ytdlp-pot-provider` phiên bản **2.0.2**, dùng chế độ script Node theo yêu cầu. Không mở thêm HTTP server hoặc port công khai, không dùng tài khoản/cookie Google.

## Bật trong Docker

Image chứa plugin Python, script đã biên dịch và Node dependencies. Archive upstream được cố định phiên bản và kiểm tra SHA-256 trong Dockerfile; giữ LICENSE của provider trong `/opt/bgutil/LICENSE`.

Đặt biến môi trường trên **service thử nghiệm**:

```dotenv
MAY_POT_PROVIDER_DIR=/opt/bgutil/server
MAY_YOUTUBE_PLAYER_CLIENTS=mweb
```

Để `MAY_POT_PROVIDER_DIR` trống hoặc không khai báo thì giữ cách lấy âm thanh cũ. Search dạng flat không dùng cấu hình player/token này. Lần tải âm thanh có bật thử nghiệm sẽ kiểm tra script, plugin đúng phiên bản và Node trước khi gọi nguồn.

`MAY_YOUTUBE_PLAYER_CLIENTS` chỉ nhận các giá trị trong `mweb,tv,web_safari`, ngăn giá trị cấu hình ngoài danh sách bị đưa vào extractor arguments. Không bật định dạng DRM/unplayable.

Script có thêm chi phí CPU và khởi động Node mỗi lượt, phù hợp thử cá nhân với một job tải tại một thời điểm. Cache token trong `/tmp/may-cache`; không đưa token hoặc cache vào Git.

## Kiểm tra native

```powershell
uv sync --project backend --extra dev --extra youtube
git clone --depth 1 --branch 2.0.2 https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git .cache/bgutil-ytdlp-pot-provider
```

Trong `.cache/bgutil-ytdlp-pot-provider/server`, chạy `npm ci` rồi `npx tsc`. Đặt `MAY_POT_PROVIDER_DIR` thành đường dẫn tuyệt đối của thư mục `server`, sau đó khởi động lại backend.

## Bằng chứng và giới hạn

- Native: provider 2.0.2 biên dịch được; yt-dlp nhận plugin, gọi tạo PO Token khi dùng mweb và lấy danh sách định dạng thành công trong lần thử.
- Đây chưa phải bằng chứng đã lấy/phát audio thành công trên Render.
- Log ứng dụng chỉ ghi loại lỗi và boolean `pot_provider_loaded`, `pot_requested`, `pot_retrieved`, `pot_error`. `pot_requested=true` cho biết đã yêu cầu tạo token; `pot_retrieved=true` mới cho biết yt-dlp nhận được token. Cả hai không tự chứng minh token được YouTube chấp nhận. `pot_error=true` ghi nhận dấu hiệu lỗi chạy script/tạo token mà không log nội dung thô.
- Không ghi raw stderr, token, media URL có chữ ký hoặc thông tin đăng nhập vào log.
- Nếu YouTube từ chối ngay ở player/login trước bước GVS, provider có thể đã nạp nhưng chưa được gọi. Token không bảo đảm xử lý được chặn IP.

## Kết quả Render Oregon

- Bản `17dfc90`, `mweb` + PO Token: cả ba bài Vũ/Sơn Tùng/Đen đều trả 502 `source_bot_verification`. Cả ba lượt đều có `pot_provider_loaded=True`, `pot_requested=True`.
- Bản `4db4678`, thử thêm `mweb,tv,web_safari`: bài Vũ vẫn trả 502. Log có `pot_provider_loaded=True pot_requested=True pot_retrieved=True pot_error=True`.
- Dấu hiệu `pot_retrieved=True` xác nhận yt-dlp đã nhận token ở ít nhất một bước; `pot_error=True` cho biết vẫn có lỗi ở một lượt tạo token khác. Không suy ra tất cả token/context đều thành công.
- Chưa lấy/phát/tua được audio trên cloud. Chỉ cài provider hoặc nhận được một PO Token chưa giải quyết được hạn chế nguồn trong phép thử này.
- Đã tạm dừng lại service Oregon sau khi kiểm tra. Không bật cấu hình PO Token hoặc thay service chính Singapore.

Tài liệu: [yt-dlp PO Token Guide](https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide), [BgUtils provider README](https://github.com/Brainicism/bgutil-ytdlp-pot-provider/tree/2.0.2). Provider là dự án bên thứ ba, giấy phép GPL-3.0-only; không thuộc yt-dlp.

import { useState } from 'react';
import { PlusSquare, Share, Smartphone } from 'lucide-react';
import { Dialog } from './ui';

export function InstallHelp() {
  const [open, setOpen] = useState(false);
  const standalone = matchMedia('(display-mode: standalone)').matches || (navigator as Navigator & { standalone?: boolean }).standalone;
  if (standalone) return null;
  return <>
    <button className="install-help" onClick={() => setOpen(true)}><Smartphone size={18} /><span>Thêm Mây vào màn hình chính</span></button>
    {open && <Dialog title="Mở Mây như một ứng dụng" onClose={() => setOpen(false)}>
      <p>Mở trang này bằng Safari trên iPhone rồi làm theo ba bước:</p>
      <ol className="install-steps">
        <li><Share size={20} /><span>Chạm <strong>Chia sẻ</strong> — biểu tượng ô vuông có mũi tên hướng lên. Nếu chưa thấy, mở menu dấu ba chấm.</span></li>
        <li><PlusSquare size={20} /><span>Chọn <strong>Thêm vào Màn hình chính</strong>.</span></li>
        <li><Smartphone size={20} /><span>Bật <strong>Mở dưới dạng ứng dụng web</strong> nếu có, rồi chạm <strong>Thêm</strong>.</span></li>
      </ol>
      <p className="muted">Mở bằng biểu tượng Mây vừa thêm. Nếu app hỏi lại mật khẩu, đăng nhập ngay trong app. Thư viện của Safari và app có thể được lưu riêng.</p>
    </Dialog>}
  </>;
}

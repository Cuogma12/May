import { createContext, useContext, useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { Cloud, LoaderCircle, Music2, X } from 'lucide-react';

export function Button({ children, variant = 'primary', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' }) {
  return <button type="button" className={`button button--${variant} ${className}`} {...props}>{children}</button>;
}

export function IconButton({ label, children, active, className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; active?: boolean }) {
  return <button type="button" aria-label={label} aria-pressed={active} className={`icon-button ${active ? 'is-active' : ''} ${className}`} {...props}>{children}</button>;
}

export function Brand({ compact = false }: { compact?: boolean }) {
  return <div className={`brand ${compact ? 'brand--compact' : ''}`}><Cloud strokeWidth={1.7} /><span>Mây<span className="brand-dot">.</span></span></div>;
}

export function Artwork({ src, title = '', className = '' }: { src?: string; title?: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);
  return <div className={`artwork ${className}`}>
    {src && !failed ? <img src={src} alt={title} loading="lazy" onError={() => setFailed(true)} /> : <Music2 aria-hidden="true" />}
  </div>;
}

export function Spinner({ label = 'Đang tải…' }: { label?: string }) {
  return <span className="loading" role="status"><LoaderCircle className="spin" size={22} /><span>{label}</span></span>;
}

export function EmptyState({ icon = <Music2 />, title, children, action }: { icon?: ReactNode; title: string; children?: ReactNode; action?: ReactNode }) {
  return <div className="empty-state"><span className="empty-state__icon">{icon}</span><h3>{title}</h3>{children && <p>{children}</p>}{action}</div>;
}

export function Dialog({ title, children, onClose, className = '' }: { title: string; children: ReactNode; onClose: () => void; className?: string }) {
  const ref = useRef<HTMLDialogElement>(null);
  const heading = useId();
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { dialog.close(); document.body.style.overflow = previous; };
  }, []);
  return <dialog ref={ref} aria-labelledby={heading} className={`dialog ${className}`} onCancel={onClose}
    onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="dialog__body"><header className="dialog__header"><h2 id={heading}>{title}</h2><IconButton label="Đóng" onClick={onClose}><X /></IconButton></header>{children}</section>
  </dialog>;
}

const ToastContext = createContext<(message: string) => void>(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState('');
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const toast = useRef<HTMLDivElement>(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (message) toast.current?.showPopover?.();
    else toast.current?.hidePopover?.();
  }, [message]);
  function notify(value: string) {
    clearTimeout(timer.current);
    setMessage(value);
    timer.current = setTimeout(() => setMessage(''), 4500);
  }
  return <ToastContext.Provider value={notify}>{children}<div ref={toast} popover="manual" className={`toast ${message ? 'toast--visible' : ''}`} role="status" aria-live="polite">{message}</div></ToastContext.Provider>;
}

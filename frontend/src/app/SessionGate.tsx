import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { api } from '../shared/api';
import { Brand, Button, Spinner } from '../shared/ui';

export function SessionGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<'checking' | 'ready' | 'locked' | 'offline'>('checking');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  function check() {
    setState('checking');
    api.session().then(session => setState(session.authenticated ? 'ready' : 'locked')).catch(() => setState('offline'));
  }
  useEffect(() => {
    check();
    const lock = () => setState('locked');
    window.addEventListener('may:unauthorized', lock);
    return () => window.removeEventListener('may:unauthorized', lock);
  }, []);
  async function login(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError('');
    try { await api.login(password); setPassword(''); setState('ready'); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa mở được Mây.'); }
    finally { setBusy(false); }
  }
  if (state === 'ready') return children;
  return <main className="session-screen"><Brand /><div className="session-card">{state === 'checking' ? <Spinner label="Đang mở Mây…" /> : state === 'offline' ? <><h1>Chờ Mây một chút nhé.</h1><p>Máy chủ chưa phản hồi. Nếu vừa mở app, đợi một lát rồi kết nối lại.</p><Button onClick={check}>Kết nối lại</Button></> : <><h1>Góc nhạc của riêng bạn.</h1><p>Nhập mật khẩu để bắt đầu nghe.</p><form className="form" onSubmit={login}><label htmlFor="password">Mật khẩu</label><input id="password" className="input" type="password" autoComplete="current-password" maxLength={256} value={password} onChange={event => setPassword(event.target.value)} required />{error && <p className="danger" role="alert">{error}</p>}<Button type="submit" disabled={busy || !password}>{busy ? <Spinner label="Đang mở…" /> : 'Mở Mây'}</Button></form></>}</div></main>;
}

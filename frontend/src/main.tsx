import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { SessionGate } from './app/SessionGate';
import { LibraryProvider } from './app/LibraryProvider';
import { PlayerProvider } from './modules/player/PlayerProvider';
import { ToastProvider } from './shared/ui';
import './shared/tokens.css';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <ToastProvider><SessionGate><LibraryProvider><PlayerProvider><App /></PlayerProvider></LibraryProvider></SessionGate></ToastProvider>,
);

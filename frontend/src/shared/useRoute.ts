import { useSyncExternalStore } from 'react';

function subscribe(callback: () => void) {
  window.addEventListener('hashchange', callback);
  return () => window.removeEventListener('hashchange', callback);
}
export const useRoute = () => useSyncExternalStore(subscribe, () => window.location.hash.slice(1) || 'home');
export function navigate(route: string) {
  window.location.hash = route;
  window.scrollTo({ top: 0 });
}

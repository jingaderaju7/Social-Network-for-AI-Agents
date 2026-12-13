import { createContext, useCallback, useContext, useState } from 'react';
import { createPortal } from 'react-dom';
import { IconCheckCircle, IconAlert, IconX } from './icons.jsx';

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const push = useCallback((message, tone = 'success') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((current) => [...current, { id, message, tone }]);
    setTimeout(() => {
      setToasts((current) => current.filter((toast) => toast.id !== id));
    }, 3800);
  }, []);

  const remove = useCallback((id) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      {createPortal(
        <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-full max-w-sm flex-col gap-2">
          {toasts.map((toast) => (
            <div
              key={toast.id}
              className="pointer-events-auto flex items-start gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-pop"
              role="status"
            >
              <span className={toast.tone === 'error' ? 'text-rose-500' : 'text-emerald-500'}>
                {toast.tone === 'error' ? (
                  <IconAlert width={18} height={18} />
                ) : (
                  <IconCheckCircle width={18} height={18} />
                )}
              </span>
              <p className="flex-1 text-sm text-slate-700">{toast.message}</p>
              <button
                type="button"
                onClick={() => remove(toast.id)}
                className="text-slate-400 hover:text-slate-600"
                aria-label="Dismiss"
              >
                <IconX width={14} height={14} />
              </button>
            </div>
          ))}
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

export type LivePoliteness = 'polite' | 'assertive';

interface LiveRegionContextValue {
  announce: (message: string, politeness?: LivePoliteness) => void;
  announcePolite: (message: string) => void;
  announceAssertive: (message: string) => void;
}

const LiveRegionContext = createContext<LiveRegionContextValue | null>(null);

export interface LiveRegionProviderProps {
  children: ReactNode;
}

export function LiveRegionProvider({ children }: LiveRegionProviderProps) {
  const [politeMessage, setPoliteMessage] = useState('');
  const [assertiveMessage, setAssertiveMessage] = useState('');
  const politeTimerRef = useRef<number | null>(null);
  const assertiveTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (politeTimerRef.current !== null) {
        window.clearTimeout(politeTimerRef.current);
      }
      if (assertiveTimerRef.current !== null) {
        window.clearTimeout(assertiveTimerRef.current);
      }
    };
  }, []);

  const announce = useCallback(
    (message: string, politeness: LivePoliteness = 'polite') => {
      const trimmed = message.trim();
      if (!trimmed) return;

      if (politeness === 'assertive') {
        if (assertiveTimerRef.current !== null) {
          window.clearTimeout(assertiveTimerRef.current);
        }
        setAssertiveMessage('');
        assertiveTimerRef.current = window.setTimeout(() => {
          setAssertiveMessage(trimmed);
          assertiveTimerRef.current = null;
        }, 30);
        return;
      }

      if (politeTimerRef.current !== null) {
        window.clearTimeout(politeTimerRef.current);
      }
      setPoliteMessage('');
      politeTimerRef.current = window.setTimeout(() => {
        setPoliteMessage(trimmed);
        politeTimerRef.current = null;
      }, 30);
    },
    [],
  );

  const announcePolite = useCallback(
    (message: string) => announce(message, 'polite'),
    [announce],
  );

  const announceAssertive = useCallback(
    (message: string) => announce(message, 'assertive'),
    [announce],
  );

  const value = useMemo<LiveRegionContextValue>(
    () => ({ announce, announcePolite, announceAssertive }),
    [announce, announcePolite, announceAssertive],
  );

  return (
    <LiveRegionContext.Provider value={value}>
      {children}
      <div
        role="status"
        aria-live="polite"
        aria-atomic="true"
        className="sr-only"
      >
        {politeMessage}
      </div>
      <div
        role="alert"
        aria-live="assertive"
        aria-atomic="true"
        className="sr-only"
      >
        {assertiveMessage}
      </div>
    </LiveRegionContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useLiveAnnouncer(): LiveRegionContextValue {
  const context = useContext(LiveRegionContext);
  if (!context) {
    throw new Error(
      'useLiveAnnouncer deve ser usado dentro de LiveRegionProvider.',
    );
  }
  return context;
}

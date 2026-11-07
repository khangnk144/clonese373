import React, { useState, useEffect, useCallback, useRef } from 'react';
import type { SessionView } from './types';
import { api, ApiError } from './services/api-client';
import { HeaderBar } from './components/HeaderBar';
import { HomeScreen } from './components/HomeScreen';
import { ExamRoom } from './components/ExamRoom';
import { ResultsScreen } from './components/ResultsScreen';

type Screen = 'home' | 'exam' | 'results';
const ACTIVE_KEY = 'speaking.activeSessionId';

// The only thing kept in the browser: which session to reopen after a reload.
function rememberActive(id: string | null): void {
  try {
    if (id) localStorage.setItem(ACTIVE_KEY, id);
    else localStorage.removeItem(ACTIVE_KEY);
  } catch {
    /* storage unavailable (private mode): reload simply won't reopen the session */
  }
}

function readActive(): string | null {
  try {
    return localStorage.getItem(ACTIVE_KEY);
  } catch {
    return null;
  }
}

export const App: React.FC = () => {
  const [screen, setScreen] = useState<Screen>('home');
  const [session, setSession] = useState<SessionView | null>(null);
  const [busy, setBusy] = useState(false); // an agent step is in flight
  const [draftDirty, setDraftDirty] = useState(false); // unsent answer text in the exam room
  // Id of the session currently shown (null on home). Late responses for any other id are dropped.
  const activeIdRef = useRef<string | null>(null);

  const show = useCallback((s: SessionView) => {
    setSession(s);
    rememberActive(s.part === 'completed' ? null : s.session_id);
    setScreen(s.part === 'completed' ? 'results' : 'exam');
  }, []);

  // User-initiated open (home, restore): switches the shown session.
  const openSession = useCallback(
    (s: SessionView) => {
      activeIdRef.current = s.session_id;
      setDraftDirty(false);
      show(s);
    },
    [show]
  );

  // Updates for the shown session (step results, refresh): ignored if stale.
  const updateSession = useCallback(
    (s: SessionView) => {
      if (activeIdRef.current !== s.session_id) return;
      show(s);
    },
    [show]
  );

  // Reopen the remembered session after reload (server is the source of truth).
  useEffect(() => {
    const id = readActive();
    if (!id) return;
    api
      .getSession(id)
      .then((s) => {
        if (activeIdRef.current === null) openSession(s); // user hasn't opened anything meanwhile
      })
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) rememberActive(null);
      });
  }, [openSession]);

  const goHome = () => {
    if (busy) return;
    if (screen === 'exam' && draftDirty && !window.confirm('Câu trả lời chưa gửi sẽ mất. Bạn vẫn muốn về trang chủ?'))
      return;
    activeIdRef.current = null;
    setDraftDirty(false);
    setScreen('home');
  };

  const handleDeleted = (deletedId: string) => {
    if (session?.session_id === deletedId) {
      setSession(null);
      rememberActive(null);
    }
  };

  const handleNewPractice = () => {
    rememberActive(null);
    activeIdRef.current = null;
    setSession(null);
    setScreen('home');
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#FFF5F9] text-[#5B2B3F] selection:bg-[#FFCCE1] selection:text-[#5B2B3F]">
      <HeaderBar
        currentScreen={screen}
        session={session}
        onNavigateHome={goHome}
        busy={busy}
        onRefresh={async () => {
          if (session) updateSession(await api.getSession(session.session_id));
        }}
      />

      <main className="flex-1">
        {screen === 'home' && (
          <HomeScreen onOpenSession={openSession} onDeleted={handleDeleted} />
        )}

        {screen === 'exam' && session && (
          <ExamRoom
            session={session}
            onSessionChange={updateSession}
            onBusyChange={setBusy}
            onDraftDirtyChange={setDraftDirty}
          />
        )}

        {screen === 'results' && session && (
          <ResultsScreen session={session} onNewPractice={handleNewPractice} />
        )}
      </main>

      <footer className="border-t border-[#FFE0EC] bg-white/70 py-4 px-4 text-center text-xs text-[#8B6275]">
        <div className="max-w-4xl mx-auto space-y-1">
          <p className="font-medium text-[#5B2B3F]">
            🎀 Speaking Practice (CozySpeak IELTS Mock Test) · SE373
          </p>
          <p className="text-[11px] text-[#8B6275]">
            Kết quả chỉ mang tính luyện tập, do agent đánh giá từ văn bản; không phải điểm IELTS chính thức.
          </p>
        </div>
      </footer>
    </div>
  );
};

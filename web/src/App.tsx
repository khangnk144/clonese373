import React, { useState, useEffect, useCallback, useRef } from 'react';
import type { SessionView } from './types';
import { api, ApiError } from './services/api-client';
import { AuthGate } from './components/auth/AuthGate';
import { HeaderBar } from './components/HeaderBar';
import { HomeScreen } from './components/HomeScreen';
import { HomeOverview } from './components/HomeOverview';
import { ExamRoom } from './components/ExamRoom';
import { ResultsScreen } from './components/ResultsScreen';
import { AppSidebar } from './components/AppSidebar';
import { UC01PlacementTest } from './components/usecases/UC01PlacementTest';
import { UC02WritingGrader } from './components/usecases/UC02WritingGrader';
import { VocabScreen } from './components/VocabScreen';import { UC07DualExaminerPanel } from './components/usecases/UC07DualExaminerPanel';
import { UC09LongMockTest } from './components/usecases/UC09LongMockTest';
import { UC10TeacherReports } from './components/usecases/UC10TeacherReports';
import type { UsecaseId } from './types/usecases';

type Screen = 'home' | 'exam' | 'results';
const ACTIVE_KEY = 'speaking.activeSessionId';
const SIDEBAR_KEY = 'cozyspeak.sidebarCollapsed';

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

const AppShell: React.FC = () => {
  const [screen, setScreen] = useState<Screen>('home');
  const [session, setSession] = useState<SessionView | null>(null);
  const [busy, setBusy] = useState(false); // an agent step is in flight
  const [draftDirty, setDraftDirty] = useState(false); // unsent answer text in the exam room
  const [currentUsecase, setCurrentUsecase] = useState<UsecaseId>('home');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  // Id of the session currently shown (null on home). Late responses for any other id are dropped.
  const activeIdRef = useRef<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_KEY, String(sidebarCollapsed));
    } catch {
      // Sidebar state remains usable when browser storage is unavailable.
    }
  }, [sidebarCollapsed]);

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
      setCurrentUsecase('uc03-speaking');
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

  const handleSelectUsecase = (usecase: UsecaseId) => {
    if (busy) return;
    if (usecase !== currentUsecase && currentUsecase === 'uc03-speaking' && screen === 'exam' && draftDirty) {
      if (!window.confirm('Câu trả lời chưa gửi sẽ mất. Bạn vẫn muốn chuyển trang?')) return;
      setDraftDirty(false);
    }
    setCurrentUsecase(usecase);
    setMobileMenuOpen(false);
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
    setCurrentUsecase('uc03-speaking');
  };

  return (
    <div className="min-h-screen flex bg-[#FFF5F9] text-[#5B2B3F] selection:bg-[#FFCCE1] selection:text-[#5B2B3F]">
      <AppSidebar
        currentUsecase={currentUsecase}
        onSelectUsecase={handleSelectUsecase}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((collapsed) => !collapsed)}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="min-w-0 flex-1 flex flex-col">
        <HeaderBar
          currentUsecase={currentUsecase}
          currentScreen={screen}
          session={session}
          onNavigateHome={goHome}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          busy={busy}
          onRefresh={async () => {
            if (session) updateSession(await api.getSession(session.session_id));
          }}
        />

        <main className="min-w-0 flex-1">
          {currentUsecase === 'home' && (
            <HomeOverview />
          )}

          {currentUsecase === 'uc03-speaking' && screen === 'home' && (
            <HomeScreen onOpenSession={openSession} onDeleted={handleDeleted} />
          )}

          {currentUsecase === 'uc03-speaking' && screen === 'exam' && session && (
            <ExamRoom
              session={session}
              onSessionChange={updateSession}
              onBusyChange={setBusy}
              onDraftDirtyChange={setDraftDirty}
            />
          )}

          {currentUsecase === 'uc03-speaking' && screen === 'results' && session && (
            <ResultsScreen session={session} onNewPractice={handleNewPractice} />
          )}

          {currentUsecase === 'uc01-placement' && <UC01PlacementTest />}
          {currentUsecase === 'uc02-writing' && <UC02WritingGrader />}
          {currentUsecase === 'uc06-srs' && <VocabScreen />}
          {currentUsecase === 'uc07-panel' && <UC07DualExaminerPanel />}
          {currentUsecase === 'uc09-longtest' && <UC09LongMockTest />}
          {currentUsecase === 'uc10-reports' && <UC10TeacherReports />}
        </main>

        <footer className="border-t border-[#FFE0EC] bg-white/70 py-3 px-2 text-center text-[11px] text-[#8B6275] whitespace-nowrap">
          🎀 CozySpeak — Luyện thi IELTS Thông minh cùng Giám khảo Ảo
        </footer>
      </div>
    </div>
  );
};

/** Every screen sits behind the login gate; the API also enforces it (401). */
export const App: React.FC = () => (
  <AuthGate>
    <AppShell />
  </AuthGate>
);

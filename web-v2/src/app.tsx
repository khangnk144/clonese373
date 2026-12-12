import React, { useCallback, useEffect, useRef, useState } from 'react';
import type { SessionView } from '@legacy/types';
import type { UsecaseId } from '@legacy/types/usecases';
import { api, ApiError } from '@legacy/services/api-client';
import { HomeScreen } from '@legacy/components/HomeScreen';
import { ExamRoom } from '@legacy/components/ExamRoom';
import { ResultsScreen } from '@legacy/components/ResultsScreen';
import { AuthGate, useAuth } from '@legacy/components/auth/AuthGate';
import { VocabStudio } from './components/vocab/vocab-studio';
import { UC01PlacementTest } from '@legacy/components/usecases/UC01PlacementTest';
import { WritingPracticePage } from '@legacy/components/usecases/WritingPracticePage';
import { UC09LongMockTest } from '@legacy/components/usecases/UC09LongMockTest';
import { UC10TeacherReports } from '@legacy/components/usecases/UC10TeacherReports';
import { OpsDashboard } from '@legacy/components/dashboard/OpsDashboard';
import { useNav } from './navigation/use-nav';
import { buildNav } from './navigation/nav-items';
import { TopNavBar } from './components/top-nav-bar';
import { PageContextBar } from './components/page-context-bar';
import { HomePage } from './components/home-page';
import { SiteFooter } from './components/site-footer';
import { AccountProfilePage } from './components/account-profile-page';

type Screen = 'home' | 'exam' | 'results';

// The only thing kept in the browser: which session to reopen after a reload (one slot per account).
const activeKey = (userId: string) => `speaking.activeSessionId:${userId}`;

function rememberActive(userId: string, id: string | null): void {
  try {
    if (id) localStorage.setItem(activeKey(userId), id);
    else localStorage.removeItem(activeKey(userId));
  } catch {
    /* storage unavailable (private mode): reload simply won't reopen the session */
  }
}

function readActive(userId: string): string | null {
  try {
    return localStorage.getItem(activeKey(userId));
  } catch {
    return null;
  }
}

const AppShell: React.FC = () => {
  const { user, isAuthenticated, promptLogin } = useAuth();
  const nav = useNav();
  const userId = user?.user_id ?? '';
  const [screen, setScreen] = useState<Screen>('home');
  const [session, setSession] = useState<SessionView | null>(null);
  const [busy, setBusy] = useState(false); // an agent step is in flight
  const [draftDirty, setDraftDirty] = useState(false); // unsent answer text in the exam room
  const [currentUsecase, setCurrentUsecase] = useState<UsecaseId>('home');
  const [showAccount, setShowAccount] = useState(false);
  const [writingResetKey, setWritingResetKey] = useState(0);
  // Id of the session currently shown (null on home). Late responses for any other id are dropped.
  const activeIdRef = useRef<string | null>(null);

  // A new tab should start at the top, not at the previous tab's scroll offset.
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [currentUsecase, showAccount]);

  const show = useCallback((s: SessionView) => {
    setSession(s);
    rememberActive(userId, s.part === 'completed' ? null : s.session_id);
    setScreen(s.part === 'completed' ? 'results' : 'exam');
  }, [userId]);

  // User-initiated open (home, restore): switches the shown session.
  const openSession = useCallback(
    (s: SessionView) => {
      activeIdRef.current = s.session_id;
      setDraftDirty(false);
      setShowAccount(false);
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
    if (!isAuthenticated || !userId) return;
    const id = readActive(userId);
    if (!id) return;
    api
      .getSession(id)
      .then((s) => {
        if (activeIdRef.current === null) openSession(s); // user hasn't opened anything meanwhile
      })
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) rememberActive(userId, null);
      });
  }, [isAuthenticated, openSession, userId]);

  useEffect(() => {
    if (!isAuthenticated) {
      if (showAccount) setShowAccount(false);
      if (currentUsecase === 'uc06-srs' || currentUsecase === 'uc10-reports' || currentUsecase === 'ops-dashboard') {
        setCurrentUsecase('home');
      }
    }
  }, [isAuthenticated, showAccount, currentUsecase]);

  // "Thoát" in the exam room: back to the Speaking session list.
  const goHome = () => {
    if (busy) return;
    if (screen === 'exam' && draftDirty && !window.confirm('Câu trả lời chưa gửi sẽ mất. Bạn vẫn muốn về trang chủ?'))
      return;
    rememberActive(userId, null); // left on purpose: do not reopen it on the next login/reload
    activeIdRef.current = null;
    setDraftDirty(false);
    setScreen('home');
  };

  const handleSelectUsecase = (usecase: UsecaseId) => {
    if (busy || !nav.canOpen(usecase)) return; // a role only reaches its own screens
    if (!isAuthenticated && (usecase === 'uc06-srs' || usecase === 'uc10-reports')) {
      promptLogin('Vui lòng đăng nhập hoặc đăng ký tài khoản để sử dụng tính năng này.', (loggedInUser) => {
        if (buildNav(loggedInUser.role).canOpen(usecase)) {
          setShowAccount(false);
          setCurrentUsecase(usecase);
        }
      });
      return;
    }
    if (!showAccount && usecase !== currentUsecase && currentUsecase === 'uc03-speaking' && screen === 'exam' && draftDirty) {
      if (!window.confirm('Câu trả lời chưa gửi sẽ mất. Bạn vẫn muốn chuyển trang?')) return;
      setDraftDirty(false);
    }
    if (!showAccount && usecase === 'uc02-writing' && currentUsecase === 'uc02-writing') {
      setWritingResetKey((k) => k + 1);
    }
    setShowAccount(false);
    setCurrentUsecase(usecase);
    // Reopen after a reload only while the exam room is the page being looked at.
    rememberActive(userId, usecase === 'uc03-speaking' && screen === 'exam' && session ? session.session_id : null);
  };

  const handleOpenAccount = () => {
    if (busy) return;
    if (!showAccount && currentUsecase === 'uc03-speaking' && screen === 'exam' && draftDirty) {
      if (!window.confirm('Câu trả lời chưa gửi sẽ mất. Bạn vẫn muốn chuyển trang?')) return;
      setDraftDirty(false);
    }
    setShowAccount(true);
  };

  const handleDeleted = (deletedId: string) => {
    if (session?.session_id === deletedId) {
      setSession(null);
      rememberActive(userId, null);
    }
  };

  const handleNewPractice = () => {
    rememberActive(userId, null);
    activeIdRef.current = null;
    setSession(null);
    setScreen('home');
    setCurrentUsecase('uc03-speaking');
  };

  return (
    <div className="flex min-h-screen flex-col bg-page text-ink selection:bg-blush-200 selection:text-ink">
      <TopNavBar
        currentUsecase={currentUsecase}
        busy={busy}
        onSelect={handleSelectUsecase}
        onOpenAccount={handleOpenAccount}
        examSession={currentUsecase === 'uc03-speaking' && screen === 'exam' ? session : null}
        onExit={goHome}
        onRefresh={async () => {
          if (session) updateSession(await api.getSession(session.session_id));
        }}
      />

      {!showAccount && currentUsecase !== 'home' && currentUsecase !== 'uc09-longtest' && (
        <PageContextBar
          currentUsecase={currentUsecase}
          busy={busy}
          onNavigateHome={() => handleSelectUsecase('home')}
          onNavigateGroup={() => handleSelectUsecase(currentUsecase)}
        />
      )}

      {/* legacy-screen scopes the readability overrides in legacy-compat.css to the reused v1 screens. */}
      <main className={`min-w-0 flex-1 ${showAccount || currentUsecase === 'home' ? '' : 'legacy-screen'}`}>
        {showAccount ? (
          <AccountProfilePage onNavigate={handleSelectUsecase} />
        ) : (
          <>
            {currentUsecase === 'home' && <HomePage onNavigate={handleSelectUsecase} />}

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

            {currentUsecase === 'uc01-placement' && (
              <UC01PlacementTest fullscreenOnStart zoomControls resizablePassage />
            )}
            {currentUsecase === 'uc02-writing' && <WritingPracticePage resetKey={writingResetKey} />}
            {currentUsecase === 'ops-dashboard' && <OpsDashboard />}
            {currentUsecase === 'uc06-srs' && <VocabStudio onNavigateToProgress={() => handleSelectUsecase('uc10-reports')} />}
            {currentUsecase === 'uc09-longtest' && (
              <UC09LongMockTest onNavigateHome={() => handleSelectUsecase('home')} />
            )}
            {/* Same screen id for both roles (labelled per role in the nav); UC10TeacherReports picks the teacher or learner view from useAuth(). */}
            {currentUsecase === 'uc10-reports' && <UC10TeacherReports onNavigateToPractice={() => handleSelectUsecase('uc06-srs')} />}
          </>
        )}
      </main>

      <SiteFooter busy={busy} onNavigate={handleSelectUsecase} />
    </div>
  );
};

/** Public browsing for Home & Placement; exam/practice/progress require login (see nav-items.ts). */
export const App: React.FC = () => (
  <AuthGate allowAnonymous>
    <AppShell />
  </AuthGate>
);

import React from 'react';
import { ChevronRight } from 'lucide-react';
import type { UsecaseId } from '@legacy/types/usecases';
import { useNav } from '../navigation/use-nav';

interface PageContextBarProps {
  currentUsecase: UsecaseId;
  /** An agent step is in flight: navigation is locked. */
  busy: boolean;
  onNavigateHome: () => void;
  onNavigateGroup?: () => void;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blush-600 focus-visible:ring-offset-1';

export const PageContextBar: React.FC<PageContextBarProps> = ({
  currentUsecase,
  busy,
  onNavigateHome,
  onNavigateGroup,
}) => {
  const nav = useNav();
  const group = nav.groupOfItem(currentUsecase);

  return (
    <div className="border-b border-line bg-page">
      <div className="mx-auto flex min-h-12 max-w-6xl items-center px-4 py-2 sm:px-6">
        <nav aria-label="Vị trí trang" className="min-w-0">
          <ol className="flex items-center gap-1.5 text-sm">
            <li>
              <button
                type="button"
                onClick={onNavigateHome}
                disabled={busy}
                className={`rounded text-ink-soft hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS_RING}`}
              >
                Trang chủ
              </button>
            </li>
            {group.items.length > 1 && (
              <>
                <li aria-hidden="true" className="text-ink-soft">
                  <ChevronRight className="h-3.5 w-3.5" />
                </li>
                <li>
                  {onNavigateGroup ? (
                    <button
                      type="button"
                      onClick={onNavigateGroup}
                      disabled={busy}
                      className={`rounded text-ink-soft hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS_RING}`}
                    >
                      {group.label}
                    </button>
                  ) : (
                    <span className="text-ink-soft">{group.label}</span>
                  )}
                </li>
              </>
            )}
            <li aria-hidden="true" className="text-ink-soft">
              <ChevronRight className="h-3.5 w-3.5" />
            </li>
            <li aria-current="page" className="truncate font-semibold text-ink">
              {nav.byId(currentUsecase).label}
            </li>
          </ol>
        </nav>
      </div>
    </div>
  );
};

import { useAuth } from '@legacy/components/auth/AuthGate';
import { buildNav } from './nav-items';
import type { RoleNav } from './nav-items';

/** Navigation for the active role (learner, teacher, or guest). */
export function useNav(): RoleNav {
  return buildNav(useAuth().role);
}

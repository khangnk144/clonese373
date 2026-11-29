import { useAuth } from '@legacy/components/auth/AuthGate';
import { buildNav } from './nav-items';
import type { RoleNav } from './nav-items';

/** Navigation for the logged-in role (learner or teacher). */
export function useNav(): RoleNav {
  return buildNav(useAuth().role);
}

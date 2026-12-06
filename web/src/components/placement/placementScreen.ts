import type { PlacementResultEnvelope, PlacementState } from '../../types/placement';
import { hasResult } from './usePlacementFinalize';

export type PlacementScreen = 'loading' | 'intro' | 'bank-error' | 'countdown' | 'exam' | 'finalizing' | 'result';

interface ScreenInput {
  bankError: boolean;
  booting: boolean;
  envelope: PlacementResultEnvelope | null;
  state: PlacementState | null;
  inRoom: boolean;
  counting: boolean;
}

export function pickScreen({ bankError, booting, envelope, state, inRoom, counting }: ScreenInput): PlacementScreen {
  if (bankError) return 'bank-error';
  if (booting) return 'loading';
  if (hasResult(envelope)) return 'result';
  if (!state || !inRoom) return 'intro';
  if (counting) return 'countdown';
  return state.phase === 'finalizing' ? 'finalizing' : 'exam';
}

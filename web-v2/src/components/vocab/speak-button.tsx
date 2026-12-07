import React from 'react';
import { Volume2 } from 'lucide-react';
import { TTSService } from '@legacy/services/ttsService';

interface SpeakButtonProps {
  word: string;
  size?: 'sm' | 'lg';
  tabIndex?: number;
}

// No per-button "speaking" state: TTSService drops the end callback of an utterance that a newer one
// superseded, so a per-button flag could stay stuck on. A new click simply replaces any ongoing speech.
export const SpeakButton: React.FC<SpeakButtonProps> = ({ word, size = 'sm', tabIndex }) => {
  const dims = size === 'lg' ? 'h-12 w-12' : 'h-9 w-9';
  const icon = size === 'lg' ? 'h-6 w-6' : 'h-4 w-4';
  return (
    <button
      type="button"
      tabIndex={tabIndex}
      aria-label={`Nghe phát âm ${word}`}
      onClick={(e) => {
        e.stopPropagation();
        TTSService.speak(word);
      }}
      className={`flex ${dims} shrink-0 items-center justify-center rounded-full border border-blush-200 bg-blush-50 text-blush-600 transition-colors hover:bg-blush-100 hover:text-blush-700`}
    >
      <Volume2 className={icon} aria-hidden="true" />
    </button>
  );
};

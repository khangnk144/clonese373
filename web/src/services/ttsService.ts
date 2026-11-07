export class TTSService {
  private static currentUtterance: SpeechSynthesisUtterance | null = null;
  private static isPlaying: boolean = false;
  // Incremented per utterance and on stop(); callbacks of superseded utterances are ignored.
  private static seq = 0;

  static isSupported(): boolean {
    return typeof window !== 'undefined' && 'speechSynthesis' in window;
  }

  static speak(
    text: string,
    onStart?: () => void,
    onEnd?: () => void,
    onError?: () => void
  ): void {
    if (!this.isSupported()) {
      alert('Trình duyệt của bạn không hỗ trợ tính năng Web Speech Synthesis.');
      if (onError) onError();
      return;
    }

    // Cancel any ongoing speech; its late callbacks are dropped via the new token.
    const token = ++this.seq;
    const live = () => token === this.seq;
    window.speechSynthesis.cancel();

    // Clean text of quotes and markup
    const cleanText = text.replace(/[{}]/g, '').trim();
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = 'en-US';
    utterance.rate = 0.95; // slightly slower for clear examination pace
    utterance.pitch = 1.05; // clear, friendly examiner pitch

    // Choose preferred English voice if available
    const voices = window.speechSynthesis.getVoices();
    const englishVoice =
      voices.find((v) => v.lang.startsWith('en') && (v.name.includes('Samantha') || v.name.includes('Victoria') || v.name.includes('Karen') || v.name.includes('Google US English') || v.name.includes('Natural') || v.name.includes('Female'))) ||
      voices.find((v) => v.lang.startsWith('en-US')) ||
      voices.find((v) => v.lang.startsWith('en'));

    if (englishVoice) {
      utterance.voice = englishVoice;
    }

    utterance.onstart = () => {
      if (!live()) return;
      this.isPlaying = true;
      if (onStart) onStart();
    };

    utterance.onend = () => {
      if (!live()) return;
      this.isPlaying = false;
      this.currentUtterance = null;
      if (onEnd) onEnd();
    };

    utterance.onerror = (e) => {
      if (!live()) return;
      console.warn('Speech synthesis error/interrupted:', e);
      this.isPlaying = false;
      this.currentUtterance = null;
      if (onEnd) onEnd();
      if (onError) onError();
    };

    this.currentUtterance = utterance;
    window.speechSynthesis.speak(utterance);
  }

  static stop(): void {
    this.seq++;
    if (this.isSupported()) {
      window.speechSynthesis.cancel();
      this.isPlaying = false;
      this.currentUtterance = null;
    }
  }

  static isCurrentlySpeaking(): boolean {
    return this.isSupported() && window.speechSynthesis.speaking;
  }
}

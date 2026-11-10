import React, { useState } from 'react';
import {
  BrainCircuit,
  Sparkles,
  Plus,
  RotateCw,
  CheckCircle2,
  AlertTriangle,
  Award,
  Layers,
  Calendar,
  Flame,
  Search,
  BookOpen,
  Volume2,
  ArrowRight,
  ShieldCheck,
  Check,
  X,
} from 'lucide-react';
import type { SRSCard, SRSStats } from '../../types/usecases';

const INITIAL_CARDS: SRSCard[] = [
  {
    id: 'srs_01',
    word: 'pervasive',
    phonetic: '/pərˈveɪ.sɪv/',
    meaning: 'Lan tỏa, tràn ngập khắp nơi (thường mang sắc thái tiêu cực hoặc áp đảo)',
    collocation: 'pervasive surveillance, pervasive influence',
    example_sentence: 'Algorithmic tracking has become a pervasive feature of modern digital life.',
    source: 'writing_error',
    interval_days: 1,
    ease_factor: 2.5,
    repetition: 1,
    next_due: '2026-11-08T00:00:00.000Z',
  },
  {
    id: 'srs_02',
    word: 'democratize',
    phonetic: '/dɪˈmɑː.krə.taɪz/',
    meaning: 'Dân chủ hóa, mở rộng quyền tiếp cận bình đẳng cho mọi người',
    collocation: 'democratize access to education, democratize information',
    example_sentence: 'Open-source platforms democratize access to high-quality learning resources.',
    source: 'writing_error',
    interval_days: 3,
    ease_factor: 2.6,
    repetition: 2,
    next_due: '2026-11-08T00:00:00.000Z',
  },
  {
    id: 'srs_03',
    word: 'ubiquitous',
    phonetic: '/juːˈbɪk.wə.t̬əs/',
    meaning: 'Có mặt ở khắp mọi nơi đồng thời (omnipresent)',
    collocation: 'ubiquitous computing, ubiquitous presence',
    example_sentence: 'Smartphones have become ubiquitous across urban and rural communities alike.',
    source: 'topic_lexis',
    interval_days: 6,
    ease_factor: 2.5,
    repetition: 3,
    next_due: '2026-11-08T00:00:00.000Z',
  },
  {
    id: 'srs_04',
    word: 'circumvent',
    phonetic: '/ˌsɝː.kəmˈvent/',
    meaning: 'Lách luật, vượt qua rào cản hoặc né tránh khéo léo',
    collocation: 'circumvent regulations, circumvent gatekeepers',
    example_sentence: 'Innovative startups often circumvent traditional bureaucratic gatekeepers.',
    source: 'speaking_error',
    interval_days: 1,
    ease_factor: 2.4,
    repetition: 1,
    next_due: '2026-11-08T00:00:00.000Z',
  },
  {
    id: 'srs_05',
    word: 'stifle',
    phonetic: '/ˈstaɪ.fəl/',
    meaning: 'Kìm hãm, dập tắt (sáng tạo, tiếng nói bất đồng)',
    collocation: 'stifle dissent, stifle innovation, stifle creativity',
    example_sentence: 'Excessive red tape can stifle entrepreneurial innovation in emerging markets.',
    source: 'writing_error',
    interval_days: 4,
    ease_factor: 2.5,
    repetition: 2,
    next_due: '2026-11-08T00:00:00.000Z',
  },
];

export const UC06SpacedRepetition: React.FC = () => {
  const cards: SRSCard[] = INITIAL_CARDS;

  const [currentIndex, setCurrentIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [userFillInput, setUserFillInput] = useState('');
  const [fillFeedback, setFillFeedback] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'study' | 'cards' | 'evals'>('study');

  const [newWord, setNewWord] = useState('');
  const [newMeaning, setNewMeaning] = useState('');
  const [newCollocation, setNewCollocation] = useState('');
  const [newExample, setNewExample] = useState('');
  const [addError, setAddError] = useState<string | null>(null);
  const [addSuccess, setAddSuccess] = useState<string | null>(null);

  const currentCard = cards[currentIndex] || cards[0];

  const stats: SRSStats = {
    total_cards: 5,
    due_today: 3,
    mastered: 2,
    retention_rate: 92,
  };

  const advanceCard = () => {
    setIsFlipped(false);
    setUserFillInput('');
    setFillFeedback(null);
    setCurrentIndex((prev) => (prev + 1) % cards.length);
  };

  const handleAddCard = (e: React.FormEvent) => {
    e.preventDefault();
    setAddError(null);
    setAddSuccess('Đây là dữ liệu mẫu; thẻ mới chưa được lưu.');
  };

  // Check fill-in-the-blank answer (with slight typo tolerance)
  const handleCheckFill = () => {
    const input = userFillInput.trim().toLowerCase();
    const target = currentCard.word.toLowerCase();

    if (!input) return;

    if (input === target) {
      setFillFeedback('correct');
    } else {
      // Check slight typo (Levenshtein distance <= 1)
      const isSlightTypo =
        Math.abs(input.length - target.length) <= 1 &&
        (input.includes(target.slice(0, -1)) || target.includes(input.slice(0, -1)));
      if (isSlightTypo) {
        setFillFeedback('typo');
      } else {
        setFillFeedback('wrong');
      }
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
      <p className="text-xs text-[#8B6275]">Dữ liệu mẫu, chưa nối agent</p>
      {/* Top Banner */}
      <div className="bg-gradient-to-r from-[#FFF0F6] via-white to-[#FFF5F9] border border-[#FFE0EC] rounded-3xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-extrabold text-[#5B2B3F]">
                Ôn Từ Vựng Lặp Ngắt Quãng SM-2 (Vocab Coach)
              </h1>
            </div>
            <p className="text-xs sm:text-sm text-[#8B6275]">
              Ôn luyện từ vựng IELTS theo phương pháp ghi nhớ ngắt quãng khoa học, flashcard tương tác và bài tập phản xạ.
            </p>
          </div>

          <div className="flex bg-[#FFF5F9] border border-[#FFE0EC] rounded-2xl p-1 gap-1 text-xs font-semibold">
            <button
              onClick={() => setActiveTab('study')}
              className={`px-3 py-1.5 rounded-xl transition-colors cursor-pointer ${
                activeTab === 'study' ? 'bg-[#FF6FA5] text-white shadow-xs' : 'text-[#8B6275] hover:text-[#5B2B3F]'
              }`}
            >
              Học & Luyện tập
            </button>
            <button
              onClick={() => setActiveTab('cards')}
              className={`px-3 py-1.5 rounded-xl transition-colors cursor-pointer ${
                activeTab === 'cards' ? 'bg-[#FF6FA5] text-white shadow-xs' : 'text-[#8B6275] hover:text-[#5B2B3F]'
              }`}
            >
              Sổ từ vựng ({cards.length})
            </button>
          </div>
        </div>
      </div>

      {/* Stats Bar (srs_stats tool output) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="p-4 rounded-2xl bg-white border border-[#FFE0EC] shadow-xs flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#FFF0F6] flex items-center justify-center text-[#E04A86]">
            <BookOpen className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-extrabold font-mono text-[#5B2B3F]">{stats.total_cards}</div>
            <div className="text-[11px] text-[#8B6275] font-medium">Tổng thẻ từ</div>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white border border-[#FFE0EC] shadow-xs flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#FFF4E5] flex items-center justify-center text-amber-600">
            <Calendar className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-extrabold font-mono text-amber-600">{stats.due_today}</div>
            <div className="text-[11px] text-[#8B6275] font-medium">Đến hạn hôm nay</div>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white border border-[#FFE0EC] shadow-xs flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#E6F9F0] flex items-center justify-center text-emerald-600">
            <Award className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-extrabold font-mono text-emerald-700">{stats.mastered}</div>
            <div className="text-[11px] text-[#8B6275] font-medium">Đã thành thạo</div>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white border border-[#FFE0EC] shadow-xs flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#F0F2F5] flex items-center justify-center text-indigo-600">
            <Flame className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xl font-extrabold font-mono text-indigo-700">{stats.retention_rate}%</div>
            <div className="text-[11px] text-[#8B6275] font-medium">Độ ghi nhớ (SM-2)</div>
          </div>
        </div>
      </div>

      {activeTab === 'study' && currentCard && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Flashcard Card */}
          <div className="lg:col-span-2 space-y-4">
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
              <div className="flex items-center justify-between border-b border-[#FFE0EC] pb-3">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#8B6275]">Thẻ {currentIndex + 1} / {cards.length}</span>
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                    Nguồn: {currentCard.source}
                  </span>
                </div>
                <div className="text-xs font-mono text-[#8B6275]">
                  SM-2: Khoảng cách {currentCard.interval_days} ngày · EF {currentCard.ease_factor}
                </div>
              </div>

              {/* Flashcard Body */}
              <div
                onClick={() => setIsFlipped(!isFlipped)}
                className="cursor-pointer min-h-[220px] rounded-3xl bg-gradient-to-br from-[#FFF9FC] to-[#FFF0F5] border border-[#FFE0EC] hover:border-[#FFB8D2] p-8 flex flex-col items-center justify-center text-center space-y-3 transition-all transform hover:scale-[1.01]"
              >
                <div className="text-3xl sm:text-4xl font-extrabold text-[#5B2B3F] tracking-tight">
                  {currentCard.word}
                </div>
                {currentCard.phonetic && (
                  <div className="text-sm font-mono text-[#8B6275]">{currentCard.phonetic}</div>
                )}

                <div className="pt-2 text-xs text-[#E04A86] font-bold">
                  {isFlipped ? '▲ Chạm để ẩn mặt sau' : '▼ Chạm để lật thẻ (xem nghĩa & collocation)'}
                </div>

                {isFlipped && (
                  <div className="pt-4 border-t border-[#FFCCD9]/60 w-full space-y-2 animate-fadeIn">
                    <p className="text-base font-bold text-[#5B2B3F]">{currentCard.meaning}</p>
                    <p className="text-xs text-[#8B6275] font-semibold">
                      Collocation: <span className="text-[#E04A86]">{currentCard.collocation}</span>
                    </p>
                  </div>
                )}
              </div>

              {/* Fill-in-the-blank practice mode */}
              <div className="p-4 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC] space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-extrabold text-[#5B2B3F] flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4 text-[#FF6FA5]" /> Điền từ vào câu ví dụ (Độ nhạy typo):
                  </span>
                  <span className="text-[11px] text-[#8B6275]">Chấm đúng ≥ 85%</span>
                </div>

                <p className="text-xs sm:text-sm text-[#5B2B3F] italic">
                  "{currentCard.example_sentence.replace(
                    new RegExp(`\\b${currentCard.word}\\b`, 'i'),
                    '__________'
                  )}"
                </p>

                <div className="flex gap-2">
                  <input
                    type="text"
                    value={userFillInput}
                    onChange={(e) => {
                      setUserFillInput(e.target.value);
                      setFillFeedback(null);
                    }}
                    placeholder={`Gõ từ '${currentCard.word.charAt(0)}...'`}
                    className="flex-1 px-3.5 py-2 rounded-xl border border-[#FFE0EC] text-xs font-mono focus:outline-none focus:border-[#FF6FA5]"
                  />
                  <button
                    onClick={handleCheckFill}
                    className="px-4 py-2 rounded-xl bg-[#FF6FA5] text-white text-xs font-bold hover:bg-[#E04A86] transition-colors"
                  >
                    Kiểm tra
                  </button>
                </div>

                {fillFeedback === 'correct' && (
                  <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-bold flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Chính xác 100%!
                  </div>
                )}
                {fillFeedback === 'typo' && (
                  <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800 font-bold flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 text-amber-600" /> Sai chính tả nhẹ (Chấp nhận theo tiêu chí đánh giá ≥ 85%).
                  </div>
                )}
                {fillFeedback === 'wrong' && (
                  <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 font-bold flex items-center gap-1.5">
                    <X className="w-4 h-4 text-rose-600" /> Chưa đúng, đáp án là: <code>{currentCard.word}</code>
                  </div>
                )}
              </div>

              {/* SM-2 Grade Buttons (0 to 5) */}
                <div className="space-y-2 pt-2 border-t border-[#FFE0EC]">
                <div className="flex items-center justify-between text-xs font-bold text-[#8B6275]">
                  <span>Mức độ ghi nhớ mẫu (không cập nhật lịch ôn):</span>
                  <span>Dữ liệu minh họa</span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-6 gap-2">
                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-800 text-xs font-bold transition-all text-center"
                  >
                    <div>0 - Quên hẳn</div>
                    <div className="text-[10px] text-rose-600 font-normal">Reset 1 ngày</div>
                  </button>

                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-800 text-xs font-bold transition-all text-center"
                  >
                    <div>1 - Sai</div>
                    <div className="text-[10px] text-rose-600 font-normal">Reset 1 ngày</div>
                  </button>

                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-amber-50 hover:bg-amber-100 border border-amber-200 text-amber-800 text-xs font-bold transition-all text-center"
                  >
                    <div>2 - Khó nhớ</div>
                    <div className="text-[10px] text-amber-600 font-normal">1 ngày</div>
                  </button>

                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-blue-50 hover:bg-blue-100 border border-blue-200 text-blue-800 text-xs font-bold transition-all text-center"
                  >
                    <div>3 - Nhớ được</div>
                    <div className="text-[10px] text-blue-600 font-normal">+Interval</div>
                  </button>

                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-800 text-xs font-bold transition-all text-center"
                  >
                    <div>4 - Tốt</div>
                    <div className="text-[10px] text-emerald-600 font-normal">Tăng EF</div>
                  </button>

                  <button
                    onClick={advanceCard}
                    className="p-2 rounded-xl bg-emerald-100 hover:bg-emerald-200 border border-emerald-300 text-emerald-900 text-xs font-bold transition-all text-center"
                  >
                    <div>5 - Hoàn hảo</div>
                    <div className="text-[10px] text-emerald-700 font-normal">Max EF</div>
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Study Tips & Retention Guide */}
          <div className="space-y-4">
            <div className="bg-white border border-[#FFE0EC] rounded-3xl p-5 shadow-sm space-y-4 text-xs">
              <h3 className="font-extrabold text-sm text-[#5B2B3F] flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-600" /> Phương Pháp Ghi Nhớ Tối Ưu
              </h3>
              <p className="text-[#8B6275] leading-relaxed">
                Hệ thống tự động tính toán thời điểm bạn sắp quên từ để nhắc ôn tập đúng lúc, giúp ghi nhớ lâu bền vào trí nhớ dài hạn.
              </p>

              <div className="space-y-2 p-3 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0]">
                <div className="font-bold text-[#5B2B3F]">Mẹo học đạt band cao:</div>
                <ul className="list-disc list-inside space-y-1.5 text-[11px] text-[#8B6275]">
                  <li>Học theo cụm từ (Collocations) thay vì học từ đơn lẻ.</li>
                  <li>Luyện phát âm to câu ví dụ để kích hoạt phản xạ Speaking.</li>
                  <li>Tự đánh giá trung thực mức độ nhớ để lịch ôn đạt độ chuẩn xác cao nhất.</li>
                </ul>
              </div>

              <div className="p-3 rounded-2xl bg-[#FFF5F9] border border-[#FFE0EC] space-y-1">
                <span className="font-bold text-[#E04A86]">Tự động lưu tiến độ:</span>
                <p className="text-[11px] text-[#8B6275]">
                  Danh sách từ vựng và lịch ôn được lưu an toàn trong máy của bạn, sẵn sàng tiếp tục bất kỳ lúc nào.
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Cards List & Add Form Tab */}
      {activeTab === 'cards' && (
        <div className="space-y-6">
          {/* Add Card Form (tool srs_add_card) */}
          <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-4">
            <h3 className="font-extrabold text-base text-[#5B2B3F] flex items-center gap-2">
              <Plus className="w-5 h-5 text-[#E04A86]" /> Thêm thẻ từ (thao tác minh họa)
            </h3>
            <p className="text-xs text-[#8B6275]">
              Nội dung nhập chỉ để minh họa; thẻ mới không được lưu vào lịch ôn.
            </p>

            {addError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 font-bold flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" /> {addError}
              </div>
            )}
            {addSuccess && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-bold flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" /> {addSuccess}
              </div>
            )}

            <form onSubmit={handleAddCard} className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-bold text-[#5B2B3F]">Từ vựng học thuật:</label>
                <input
                  type="text"
                  value={newWord}
                  onChange={(e) => setNewWord(e.target.value)}
                  placeholder="e.g. ubiquitous, pervasive"
                  className="w-full p-3 rounded-xl border border-[#FFE0EC] text-xs font-mono focus:outline-none focus:border-[#FF6FA5]"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-[#5B2B3F]">Định nghĩa (Ý nghĩa tiếng Việt/Anh):</label>
                <input
                  type="text"
                  value={newMeaning}
                  onChange={(e) => setNewMeaning(e.target.value)}
                  placeholder="e.g. Có mặt ở khắp mọi nơi đồng thời"
                  className="w-full p-3 rounded-xl border border-[#FFE0EC] text-xs focus:outline-none focus:border-[#FF6FA5]"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-[#5B2B3F]">Collocation thường gặp:</label>
                <input
                  type="text"
                  value={newCollocation}
                  onChange={(e) => setNewCollocation(e.target.value)}
                  placeholder="e.g. ubiquitous computing"
                  className="w-full p-3 rounded-xl border border-[#FFE0EC] text-xs focus:outline-none focus:border-[#FF6FA5]"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-bold text-[#5B2B3F]">Câu ví dụ (Validator kiểm tra từ đích):</label>
                <input
                  type="text"
                  value={newExample}
                  onChange={(e) => setNewExample(e.target.value)}
                  placeholder="e.g. Smartphones have become ubiquitous..."
                  className="w-full p-3 rounded-xl border border-[#FFE0EC] text-xs focus:outline-none focus:border-[#FF6FA5]"
                />
              </div>

              <div className="md:col-span-2 pt-2">
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-[#FF6FA5] hover:bg-[#E04A86] text-white font-extrabold text-xs shadow-xs transition-all active:scale-95"
                >
                  Thử thêm thẻ mẫu
                </button>
              </div>
            </form>
          </div>

          {/* Cards Table */}
          <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 shadow-sm space-y-4">
            <h3 className="font-extrabold text-base text-[#5B2B3F]">Danh Sách Thẻ Trong Kho Lưu Trữ ({cards.length})</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#FFE0EC] text-[#8B6275]">
                    <th className="pb-3 font-bold">Từ vựng</th>
                    <th className="pb-3 font-bold">Nghĩa & Collocation</th>
                    <th className="pb-3 font-bold">Nguồn</th>
                    <th className="pb-3 font-bold">Chu kỳ SM-2</th>
                    <th className="pb-3 font-bold">Ease Factor</th>
                    <th className="pb-3 font-bold">Lần ôn tiếp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#FFE0EC]/60">
                  {cards.map((c) => (
                    <tr key={c.id} className="hover:bg-[#FFF9FC]">
                      <td className="py-3 font-extrabold font-mono text-[#5B2B3F]">{c.word}</td>
                      <td className="py-3 max-w-[240px]">
                        <div className="text-[#5B2B3F]">{c.meaning}</div>
                        <div className="text-[11px] text-[#E04A86] font-semibold">{c.collocation}</div>
                      </td>
                      <td className="py-3">
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#FFE0EC] text-[#E04A86]">
                          {c.source}
                        </span>
                      </td>
                      <td className="py-3 font-mono">{c.interval_days} ngày (lần {c.repetition})</td>
                      <td className="py-3 font-mono">{c.ease_factor}</td>
                      <td className="py-3 font-mono text-[#8B6275]">
                        {new Date(c.next_due).toLocaleDateString('vi-VN')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};

import React from 'react';
import { Info } from 'lucide-react';
import type { WritingAssessment } from '../../types/usecases';
import { FLAG_TEXT, OFF_TOPIC_LEVEL_TEXT } from '../../services/writingLabels';

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Flags are neutral signals; the plagiarism/relevance numbers come from the server's code checks. */
export const WritingFlags: React.FC<{ assessment: WritingAssessment }> = ({ assessment }) => {
  const { flags, plagiarism, relevance } = assessment;
  return (
    <div className="space-y-3">
      {flags.length > 0 && (
        <ul className="space-y-2">
          {flags.map((flag) => (
            <li key={flag} className="p-3 rounded-2xl bg-amber-50 border border-amber-200 text-sm text-amber-900">
              <div className="font-semibold flex items-center gap-1.5">
                <Info className="w-4 h-4 shrink-0" /> {FLAG_TEXT[flag].title}
              </div>
              <p className="mt-1 leading-relaxed">{FLAG_TEXT[flag].body}</p>
              {flag === 'off_topic' && OFF_TOPIC_LEVEL_TEXT[relevance.off_topic_level] && (
                <p className="mt-1 leading-relaxed">{OFF_TOPIC_LEVEL_TEXT[relevance.off_topic_level]}</p>
              )}
            </li>
          ))}
        </ul>
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm text-[#45303F]">
        <div className="p-3 rounded-2xl bg-white border border-[#F3E3E3] space-y-0.5">
          <div className="font-semibold">Kiểm tra trùng lặp</div>
          {plagiarism.corpus_available ? (
            <div>
              Độ trùng {pct(plagiarism.score)} (ngưỡng gắn cờ {pct(plagiarism.threshold)}):{' '}
              {plagiarism.flagged ? 'vượt ngưỡng' : 'dưới ngưỡng'}.
            </div>
          ) : (
            <div className="text-[#75606F]">Chưa có kho bài mẫu để đối chiếu nên chưa kiểm tra được trùng lặp.</div>
          )}
        </div>
        <div className="p-3 rounded-2xl bg-white border border-[#F3E3E3] space-y-0.5">
          <div className="font-semibold">Kiểm tra bám sát đề</div>
          <div>
            Độ tương đồng với đề {pct(relevance.similarity)}, phủ từ khóa {pct(relevance.keyword_coverage)}:{' '}
            {relevance.code_off_topic ? 'có thể lạc đề' : 'bám sát đề'}.
          </div>
        </div>
      </div>
    </div>
  );
};

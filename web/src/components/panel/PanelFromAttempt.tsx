import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Loader2, Scale } from "lucide-react";
import type { PanelRun, PanelRunResult } from "../../types/usecases";
import { ApiError } from "../../services/api-client";
import { failedRun, panelApi } from "../../services/panel-api";
import { PANEL_STEPS } from "../../services/panelLabels";
import { PanelResultView } from "./PanelResultView";

const errorText = (e: unknown): string =>
  e instanceof ApiError ? e.detail : "Có lỗi không xác định. Hãy thử lại.";

/** Offer to regrade a finished UC-02 writing attempt with the two-examiner panel (explicit click, never automatic).
 * `held`: the UC-02 band awaits teacher review, so the server refuses a panel run (it would show a band early). */
export const PanelFromAttempt: React.FC<{
  attemptId: string;
  held?: boolean;
}> = ({ attemptId, held = false }) => {
  const [busy, setBusy] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [outcome, setOutcome] = useState<PanelRunResult | null>(null);
  const [failed, setFailed] = useState<PanelRun | null>(null);
  const [error, setError] = useState("");
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearInterval(timer.current), []);

  const run = async () => {
    if (busy) return;
    setOutcome(null);
    setFailed(null);
    setError("");
    setBusy(true);
    setElapsed(0);
    timer.current = window.setInterval(() => setElapsed((s) => s + 1), 1000);
    try {
      setOutcome(await panelApi.runFromAttempt(attemptId));
    } catch (e) {
      setError(errorText(e));
      const saved = failedRun(e);
      if (saved) setFailed(saved.run);
    } finally {
      window.clearInterval(timer.current);
      setBusy(false);
    }
  };

  const result = outcome?.run.result ?? null;

  if (held) {
    return (
      <p className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
        Bài này đang chờ giáo viên duyệt điểm nên chưa chấm lại bằng hội đồng
        được. Quay lại sau khi giáo viên duyệt nhé.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 shadow-sm space-y-3">
        <h2 className="text-base font-extrabold text-[#5B2B3F] flex items-center gap-2">
          <Scale className="w-5 h-5 text-[#E04A86]" /> Muốn một ý kiến thứ hai?
        </h2>
        <p className="text-xs sm:text-sm text-[#8B6275]">
          Hội đồng gồm 2 giám khảo agent chấm độc lập cùng bài này. Nếu điểm
          tổng lệch quá 0,5 hoặc một tiêu chí lệch từ 1,0, moderator xem cả hai
          bản chấm và chốt điểm kèm lý do; nếu vẫn thiếu cơ sở, bài được chuyển
          giáo viên duyệt. Mỗi lượt chấm gọi mô hình nhiều lần nên thường mất 1
          đến 3 phút.
        </p>
        {!outcome && (
          <button
            type="button"
            onClick={() => void run()}
            disabled={busy}
            className="px-6 py-3 rounded-2xl bg-[#FF6FA5] hover:bg-[#E04A86] disabled:opacity-60 disabled:cursor-not-allowed text-white font-extrabold text-sm shadow-md flex items-center gap-2"
          >
            {busy ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Scale className="w-4 h-4" />
            )}
            {busy
              ? "Hội đồng đang chấm..."
              : "Chấm lại bằng hội đồng (2 giám khảo + moderator)"}
          </button>
        )}
        {busy && (
          <div
            className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2"
            role="status"
          >
            <p className="text-xs font-bold text-[#5B2B3F]">
              Đã chạy {elapsed} giây (thường mất 1 đến 3 phút)
            </p>
            <ol className="list-decimal list-inside text-xs text-[#8B6275] space-y-0.5">
              {PANEL_STEPS.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
          </div>
        )}
      </div>

      {error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 space-y-1">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />{" "}
            <span>{error}</span>
          </div>
          {failed && (
            <p className="text-[#8B6275]">
              Bài làm đã được lưu (mã lượt chấm {failed.run_id.slice(0, 8)}).
              Bấm chấm lại để thử lần nữa.
            </p>
          )}
        </div>
      )}

      {outcome && result && (
        <PanelResultView
          key={outcome.run.run_id}
          run={outcome.run}
          result={result}
          events={outcome.events}
        />
      )}
    </div>
  );
};

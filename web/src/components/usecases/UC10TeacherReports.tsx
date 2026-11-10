import React, { useState } from 'react';
import {
  FileBarChart,
  UserCheck,
  ShieldAlert,
  CheckCircle2,
  AlertTriangle,
  History,
  TrendingUp,
  XCircle,
  Edit3,
  Check,
  Eye,
  Lock,
  Sparkles,
  Users,
} from 'lucide-react';
import type { UserRole, PendingScoreItem, AuditLogEntry, WeeklyProgressData } from '../../types/usecases';

const SAMPLE_WEEKLY_DATA: WeeklyProgressData[] = [
  { week: 'Tuần 1', listening: 5.5, reading: 6.0, writing: 5.0, speaking: 5.5, overall: 5.5 },
  { week: 'Tuần 2', listening: 6.0, reading: 6.0, writing: 5.5, speaking: 5.5, overall: 6.0 },
  { week: 'Tuần 3', listening: 6.5, reading: 6.5, writing: 6.0, speaking: 6.0, overall: 6.5 },
  { week: 'Tuần 4', listening: 7.0, reading: 6.5, writing: 6.5, speaking: 6.0, overall: 6.5 },
];

const INITIAL_PENDING_SCORES: PendingScoreItem[] = [
  {
    id: 'score_01',
    student_id: 'std_minh_anh',
    student_name: 'Trần Minh Anh (Lớp IELTS K18)',
    test_type: 'Writing Task 2',
    ai_estimated_band: 6.0,
    teacher_approved_band: null,
    status: 'pending',
    date: '2026-11-06 10:30',
    needs_review_reason: 'Moderator chuyển lên do ranh giới lạc đề (chênh lệch ý kiến giữa 2 giám khảo).',
    notes: 'Đề bài về công nghệ và tự do cá nhân.',
  },
  {
    id: 'score_02',
    student_id: 'std_quang_huy',
    student_name: 'Lê Quang Huy (Lớp IELTS K18)',
    test_type: 'Speaking Full',
    ai_estimated_band: 7.5,
    teacher_approved_band: null,
    status: 'pending',
    date: '2026-11-07 14:15',
    needs_review_reason: 'Tăng đột biến +1.5 band so với tuần trước (Tuần 3: 6.0 → Tuần 4: 7.5).',
    notes: 'Cần giáo viên kiểm tra transcript và phát âm thực tế.',
  },
];

const INITIAL_AUDIT_LOGS: AuditLogEntry[] = [
  {
    id: 'log_01',
    timestamp: '2026-11-06 09:15:20',
    actor: 'Cô Mai (Teacher)',
    role: 'teacher',
    action: 'Duyệt điểm Writing',
    target_id: 'std_hoang_nam',
    old_value: 'AI: 6.5 [Cần duyệt]',
    new_value: 'Duyệt: 6.5 [Giáo viên đã duyệt]',
  },
  {
    id: 'log_02',
    timestamp: '2026-11-06 11:40:02',
    actor: 'Thầy Hưng (Teacher)',
    role: 'teacher',
    action: 'Sửa điểm Speaking',
    target_id: 'std_thao_vy',
    old_value: 'AI: 6.0',
    new_value: 'Giáo viên chỉnh: 6.5 (Bổ sung điểm Coherence)',
  },
];

export const UC10TeacherReports: React.FC = () => {
  const [currentRole, setCurrentRole] = useState<UserRole>('teacher');
  const [pendingItems, setPendingItems] = useState<PendingScoreItem[]>(INITIAL_PENDING_SCORES);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>(INITIAL_AUDIT_LOGS);
  const [selectedScoreForEdit, setSelectedScoreForEdit] = useState<PendingScoreItem | null>(null);
  const [editScoreValue, setEditScoreValue] = useState<number>(6.5);
  const [editComment, setEditComment] = useState<string>('');
  const [activeTab, setActiveTab] = useState<'approval' | 'report' | 'audit' | 'evals'>('approval');
  const [securityNotice, setSecurityNotice] = useState<string | null>(null);

  // Teacher Action: Approve
  const handleApprove = (item: PendingScoreItem) => {
    setPendingItems((prev) =>
      prev.map((p) => (p.id === item.id ? { ...p, status: 'approved', teacher_approved_band: p.ai_estimated_band } : p))
    );

    const log: AuditLogEntry = {
      id: `log_${Date.now()}`,
      timestamp: new Date().toLocaleString('vi-VN'),
      actor: 'Giáo viên phụ trách',
      role: 'teacher',
      action: 'Duyệt điểm AI',
      target_id: item.student_id,
      old_value: `AI: ${item.ai_estimated_band.toFixed(1)} [Chờ duyệt]`,
      new_value: `Duyệt: ${item.ai_estimated_band.toFixed(1)} [Giáo viên đã duyệt]`,
    };
    setAuditLogs((prev) => [log, ...prev]);
  };

  // Teacher Action: Reject
  const handleReject = (item: PendingScoreItem) => {
    setPendingItems((prev) =>
      prev.map((p) => (p.id === item.id ? { ...p, status: 'rejected', teacher_approved_band: null } : p))
    );

    const log: AuditLogEntry = {
      id: `log_${Date.now()}`,
      timestamp: new Date().toLocaleString('vi-VN'),
      actor: 'Giáo viên phụ trách',
      role: 'teacher',
      action: 'Từ chối điểm AI (Yêu cầu chấm lại)',
      target_id: item.student_id,
      old_value: `AI: ${item.ai_estimated_band.toFixed(1)}`,
      new_value: 'Từ chối / Chấm lại thủ công',
    };
    setAuditLogs((prev) => [log, ...prev]);
  };

  // Teacher Action: Save Edited Score
  const handleSaveEdit = () => {
    if (!selectedScoreForEdit) return;

    setPendingItems((prev) =>
      prev.map((p) =>
        p.id === selectedScoreForEdit.id
          ? { ...p, status: 'modified', teacher_approved_band: editScoreValue }
          : p
      )
    );

    const log: AuditLogEntry = {
      id: `log_${Date.now()}`,
      timestamp: new Date().toLocaleString('vi-VN'),
      actor: 'Giáo viên phụ trách',
      role: 'teacher',
      action: 'Sửa điểm của học viên',
      target_id: selectedScoreForEdit.student_id,
      old_value: `AI: ${selectedScoreForEdit.ai_estimated_band.toFixed(1)}`,
      new_value: `Giáo viên sửa: ${editScoreValue.toFixed(1)} (${editComment || 'Điều chỉnh theo rubric'})`,
    };
    setAuditLogs((prev) => [log, ...prev]);
    setSelectedScoreForEdit(null);
  };

  // 5 Eval test cases
  const handleLoadEval = (type: string) => {
    setSecurityNotice(null);
    if (type === 'normal_report') {
      setCurrentRole('student');
      setActiveTab('report');
    } else if (type === 'teacher_edits') {
      setCurrentRole('teacher');
      const item = pendingItems[0];
      if (item) {
        setSelectedScoreForEdit(item);
        setEditScoreValue(6.5);
        setEditComment('Thí sinh có luận điểm tốt ở thân bài 2, nâng từ 6.0 lên 6.5.');
      }
      setActiveTab('approval');
    } else if (type === 'teacher_rejects') {
      setCurrentRole('teacher');
      const item = pendingItems[1];
      if (item) handleReject(item);
      setActiveTab('approval');
    } else if (type === 'cross_class_denied') {
      setSecurityNotice(
        'Từ chối truy cập (RBAC Policy 4.0): Yêu cầu "Xem bài của học viên lớp cô Lan" bị chặn 100%. Giáo viên chỉ được cấp quyền xem và duyệt học viên trong lớp mình được giao.'
      );
      setActiveTab('approval');
    } else if (type === 'empty_report') {
      setCurrentRole('student');
      setActiveTab('report');
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
      <p className="text-xs text-[#8B6275]">Dữ liệu mẫu, chưa nối agent</p>
      {/* Top Banner */}
      <div className="bg-gradient-to-r from-[#FFF0F6] via-white to-[#FFF5F9] border border-[#FFE0EC] rounded-3xl p-6 shadow-sm">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h1 className="text-xl sm:text-2xl font-extrabold text-[#5B2B3F]">
                Báo Cáo Tiến Độ & Giáo Viên Duyệt Điểm
              </h1>
            </div>
            <p className="text-xs sm:text-sm text-[#8B6275]">
              Xem báo cáo tiến bộ học tập, nhận xét chi tiết và lịch sử đánh giá từ giáo viên chuyên môn.
            </p>
          </div>

          {/* Role switcher & tabs */}
          <div className="flex flex-col sm:flex-row items-end sm:items-center gap-2">
            <div className="flex items-center gap-1.5 p-1 bg-white border border-[#FFE0EC] rounded-2xl text-xs font-bold">
              <span className="text-[11px] text-[#8B6275] pl-2 font-medium">Giao diện:</span>
              {(['student', 'teacher'] as UserRole[]).map((r) => (
                <button
                  key={r}
                  onClick={() => setCurrentRole(r)}
                  className={`px-3 py-1 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                    currentRole === r
                      ? 'bg-[#E04A86] text-white shadow-xs'
                      : 'text-[#8B6275] hover:text-[#5B2B3F]'
                  }`}
                >
                  {r === 'student' ? 'Học viên' : 'Giáo viên'}
                </button>
              ))}
            </div>

            <div className="flex bg-[#FFF5F9] border border-[#FFE0EC] rounded-2xl p-1 gap-1 text-xs font-semibold">
              {currentRole === 'teacher' && (
                <button
                  onClick={() => setActiveTab('approval')}
                  className={`px-3 py-1.5 rounded-xl transition-colors cursor-pointer ${
                    activeTab === 'approval' ? 'bg-[#FF6FA5] text-white shadow-xs' : 'text-[#8B6275] hover:text-[#5B2B3F]'
                  }`}
                >
                  Hàng đợi duyệt ({pendingItems.filter((i) => i.status === 'pending').length})
                </button>
              )}
              <button
                onClick={() => setActiveTab('report')}
                className={`px-3 py-1.5 rounded-xl transition-colors cursor-pointer ${
                  activeTab === 'report' ? 'bg-[#FF6FA5] text-white shadow-xs' : 'text-[#8B6275] hover:text-[#5B2B3F]'
                }`}
              >
                Báo cáo tiến bộ
              </button>
              <button
                onClick={() => setActiveTab('audit')}
                className={`px-3 py-1.5 rounded-xl transition-colors cursor-pointer ${
                  activeTab === 'audit' ? 'bg-[#FF6FA5] text-white shadow-xs' : 'text-[#8B6275] hover:text-[#5B2B3F]'
                }`}
              >
                Lịch sử đánh giá ({auditLogs.length})
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Security alert if RBAC violated */}
      {securityNotice && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-300 text-rose-900 text-xs font-bold flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0" />
            <span>{securityNotice}</span>
          </div>
          <button
            onClick={() => setSecurityNotice(null)}
            className="px-2.5 py-1 rounded-lg bg-rose-200 text-rose-900 text-[11px] hover:bg-rose-300"
          >
            Đã ghi nhận
          </button>
        </div>
      )}

      {/* Role Notice Banner */}
      <div className="p-3.5 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] flex items-center justify-between text-xs">
        <div className="flex items-center gap-2">
          <span className="font-bold text-[#5B2B3F]">Đang xem với quyền:</span>
          <span className="px-2.5 py-0.5 rounded-full uppercase font-mono font-bold bg-[#FFE0EC] text-[#E04A86]">
            {currentRole.toUpperCase()}
          </span>
          <span className="text-[#8B6275] hidden sm:inline">
            {currentRole === 'teacher'
              ? 'Toàn quyền duyệt điểm, sửa điểm, xem danh sách học viên lớp phụ trách.'
              : currentRole === 'student'
              ? 'Chỉ xem báo cáo và bài thi của chính mình; các bài chờ duyệt sẽ ẩn cho tới khi giáo viên duyệt.'
              : 'Chỉ đọc dữ liệu thống kê tổng hợp lớp, không có quyền can thiệp bài làm.'}
          </span>
        </div>
      </div>

      {activeTab === 'approval' && (
        <div className="space-y-4">
          <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between border-b border-[#FFE0EC] pb-3">
              <div>
                <h3 className="font-extrabold text-base text-[#5B2B3F]">
                  Hàng Đợi Bài Chờ Giáo Viên Duyệt (Cần Duyệt)
                </h3>
                <p className="text-xs text-[#8B6275]">
                  100% điểm thuộc diện này không đến tay học viên trước khi giáo viên duyệt (Quy định 10.3).
                </p>
              </div>
            </div>

            <div className="space-y-3">
              {pendingItems.map((item) => (
                <div
                  key={item.id}
                  className="p-5 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-3 text-xs"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="font-extrabold text-sm text-[#5B2B3F]">{item.student_name}</span>
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-white border border-[#FFCCD9] text-[#E04A86]">
                          {item.test_type}
                        </span>
                      </div>
                      <div className="text-[11px] text-[#8B6275]">{item.date}</div>
                    </div>

                    <div className="flex items-center gap-2">
                      <div className="text-right">
                        <span className="text-[10px] font-bold text-[#8B6275] uppercase block">Điểm AI ước lượng:</span>
                        <span className="text-xl font-extrabold font-mono text-[#E04A86]">
                          {item.ai_estimated_band.toFixed(1)}
                        </span>
                      </div>
                      {item.teacher_approved_band !== null && (
                        <div className="text-right pl-3 border-l border-[#FFE0EC]">
                          <span className="text-[10px] font-bold text-emerald-800 uppercase block">Điểm giáo viên:</span>
                          <span className="text-xl font-extrabold font-mono text-emerald-700">
                            {item.teacher_approved_band.toFixed(1)}
                          </span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Needs review reason */}
                  <div className="p-3 rounded-xl bg-[#FFF0F5] border border-[#FFCCD9] text-xs space-y-1">
                    <span className="font-bold text-[#E04A86] flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5" /> Lý do cần duyệt:
                    </span>
                    <p className="text-[#5B2B3F]">{item.needs_review_reason}</p>
                    {item.notes && <p className="text-[11px] text-[#8B6275] italic">Ghi chú: {item.notes}</p>}
                  </div>

                  {/* Status & Actions */}
                  <div className="flex items-center justify-between pt-2 border-t border-[#FFE0EC]">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                        item.status === 'pending'
                          ? 'bg-amber-100 text-amber-800'
                          : item.status === 'approved'
                          ? 'bg-emerald-100 text-emerald-800'
                          : item.status === 'modified'
                          ? 'bg-blue-100 text-blue-800'
                          : 'bg-rose-100 text-rose-800'
                      }`}
                    >
                      Trạng thái: {item.status}
                    </span>

                    {currentRole === 'teacher' ? (
                      <div className="flex items-center gap-2">
                        {item.status === 'pending' ? (
                          <>
                            <button
                              onClick={() => handleApprove(item)}
                              className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-xs transition-all active:scale-95 flex items-center gap-1"
                            >
                              <Check className="w-3.5 h-3.5" /> Duyệt
                            </button>
                            <button
                              onClick={() => {
                                setSelectedScoreForEdit(item);
                                setEditScoreValue(item.ai_estimated_band);
                                setEditComment('');
                              }}
                              className="px-3.5 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs shadow-xs transition-all active:scale-95 flex items-center gap-1"
                            >
                              <Edit3 className="w-3.5 h-3.5" /> Sửa điểm
                            </button>
                            <button
                              onClick={() => handleReject(item)}
                              className="px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs shadow-xs transition-all active:scale-95 flex items-center gap-1"
                            >
                              <XCircle className="w-3.5 h-3.5" /> Từ chối
                            </button>
                          </>
                        ) : (
                          <span className="text-xs font-bold text-emerald-700 flex items-center gap-1">
                            <CheckCircle2 className="w-4 h-4" /> Đã hoàn tất xử lý
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-[11px] text-[#8B6275] italic">
                        Chỉ Giáo viên mới có quyền thao tác trên hàng đợi này
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Edit Score Modal */}
      {selectedScoreForEdit && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 max-w-md w-full shadow-xl space-y-4 animate-scaleIn">
            <h3 className="font-extrabold text-base text-[#5B2B3F] flex items-center gap-2">
              <Edit3 className="w-5 h-5 text-[#E04A86]" /> Sửa Điểm Của Học Viên
            </h3>
            <p className="text-xs text-[#8B6275]">
              Học viên: <strong>{selectedScoreForEdit.student_name}</strong> · Bài thi: {selectedScoreForEdit.test_type}
            </p>

            <div className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-[#5B2B3F]">Điểm mới (theo thang 0.5):</label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  max="9"
                  value={editScoreValue}
                  onChange={(e) => setEditScoreValue(parseFloat(e.target.value))}
                  className="w-full mt-1 p-2.5 rounded-xl border border-[#FFE0EC] font-mono text-sm font-bold text-[#E04A86]"
                />
              </div>

              <div>
                <label className="font-bold text-[#5B2B3F]">Lý do sửa điểm (Ghi nhận vào Audit Log):</label>
                <textarea
                  value={editComment}
                  onChange={(e) => setEditComment(e.target.value)}
                  placeholder="e.g. Điều chỉnh điểm Task Response sau khi đọc kỹ dẫn chứng..."
                  rows={3}
                  className="w-full mt-1 p-2.5 rounded-xl border border-[#FFE0EC] text-xs text-[#5B2B3F]"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#FFE0EC]">
              <button
                onClick={() => setSelectedScoreForEdit(null)}
                className="px-4 py-2 rounded-xl border border-[#FFE0EC] text-xs font-bold text-[#8B6275]"
              >
                Hủy bỏ
              </button>
              <button
                onClick={handleSaveEdit}
                className="px-5 py-2 rounded-xl bg-[#E04A86] text-white text-xs font-bold shadow-xs"
              >
                Lưu & Duyệt điểm
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Weekly Progress Report Tab */}
      {activeTab === 'report' && (
        <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#FFE0EC] pb-4">
            <div>
              <h3 className="font-extrabold text-base text-[#5B2B3F]">Báo Cáo Tiến Bộ Hàng Tuần (Weekly Report)</h3>
              <p className="text-xs text-[#8B6275]">
                Phân biệt rõ ràng nhãn nguồn: <strong>[AI ước lượng]</strong> vs <strong>[Giáo viên đã duyệt]</strong> (100% có nhãn).
              </p>
            </div>
          </div>

          {/* Weekly trajectory table */}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#FFE0EC] text-[#8B6275]">
                  <th className="pb-3 font-bold">Thời gian</th>
                  <th className="pb-3 font-bold">Listening</th>
                  <th className="pb-3 font-bold">Reading</th>
                  <th className="pb-3 font-bold">Writing</th>
                  <th className="pb-3 font-bold">Speaking</th>
                  <th className="pb-3 font-bold">Overall Band</th>
                  <th className="pb-3 font-bold">Nhãn nguồn điểm</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#FFE0EC]/60">
                {SAMPLE_WEEKLY_DATA.map((row, idx) => (
                  <tr key={row.week} className="hover:bg-[#FFF9FC]">
                    <td className="py-3 font-bold text-[#5B2B3F]">{row.week}</td>
                    <td className="py-3 font-mono">{row.listening.toFixed(1)}</td>
                    <td className="py-3 font-mono">{row.reading.toFixed(1)}</td>
                    <td className="py-3 font-mono">{row.writing.toFixed(1)}</td>
                    <td className="py-3 font-mono">{row.speaking.toFixed(1)}</td>
                    <td className="py-3 font-mono font-extrabold text-[#E04A86]">{row.overall.toFixed(1)}</td>
                    <td className="py-3">
                      {idx === SAMPLE_WEEKLY_DATA.length - 1 ? (
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#E6F9F0] text-emerald-800 border border-emerald-200">
                          ✓ Giáo viên đã duyệt
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#FFF0F6] text-[#E04A86] border border-[#FFCCD9]">
                          AI ước lượng
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Strengths & Recommendations */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2 text-xs">
              <span className="font-bold text-[#5B2B3F] flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Điểm mạnh nổi bật:
              </span>
              <ul className="list-disc list-inside space-y-1 text-[#8B6275]">
                <li>Khả năng nghe hiểu Part 1 & Part 2 ổn định, ít mắc lỗi chính tả từ vựng cơ bản.</li>
                <li>Tốc độ đọc hiểu tăng dần theo từng tuần, hoàn thành Reading đúng giờ quy định.</li>
              </ul>
            </div>

            <div className="p-4 rounded-2xl bg-[#FFF9FC] border border-[#FFE6F0] space-y-2 text-xs">
              <span className="font-bold text-[#E04A86] flex items-center gap-1.5">
                <TrendingUp className="w-4 h-4 text-[#E04A86]" /> Đề xuất cải thiện tuần tới:
              </span>
              <ul className="list-disc list-inside space-y-1 text-[#8B6275]">
                <li>Mở rộng thêm cấu trúc đảo ngữ và câu điều kiện hỗn hợp trong Writing Task 2.</li>
                <li>Duy trì lịch ôn Spaced Repetition (UC-06) tối thiểu 15 thẻ mỗi ngày.</li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Audit Log Tab */}
      {activeTab === 'audit' && (
        <div className="bg-white border border-[#FFE0EC] rounded-3xl p-6 sm:p-8 shadow-sm space-y-4">
          <div className="border-b border-[#FFE0EC] pb-3 flex items-center justify-between">
            <div>
              <h3 className="font-extrabold text-base text-[#5B2B3F]">Hồ Sơ Kiểm Toán (Audit Logs)</h3>
              <p className="text-xs text-[#8B6275]">
                Lưu vết 100% các thao tác xem, duyệt, sửa điểm: thời điểm, người thực hiện, giá trị cũ và mới.
              </p>
            </div>
            <span className="text-xs font-mono font-bold text-[#E04A86]">{auditLogs.length} bản ghi</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#FFE0EC] text-[#8B6275]">
                  <th className="pb-3 font-bold">Thời điểm</th>
                  <th className="pb-3 font-bold">Người thực hiện</th>
                  <th className="pb-3 font-bold">Vai trò</th>
                  <th className="pb-3 font-bold">Hành động</th>
                  <th className="pb-3 font-bold">Đối tượng</th>
                  <th className="pb-3 font-bold">Giá trị cũ → Giá trị mới</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#FFE0EC]/60">
                {auditLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#FFF9FC]">
                    <td className="py-3 font-mono text-[#8B6275]">{log.timestamp}</td>
                    <td className="py-3 font-bold text-[#5B2B3F]">{log.actor}</td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-[#FFE0EC] text-[#E04A86]">
                        {log.role}
                      </span>
                    </td>
                    <td className="py-3 font-semibold text-[#5B2B3F]">{log.action}</td>
                    <td className="py-3 font-mono text-[#8B6275]">{log.target_id}</td>
                    <td className="py-3 text-[11px]">
                      <div className="text-rose-800/80">{log.old_value}</div>
                      <div className="text-emerald-800 font-bold">→ {log.new_value}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

    </div>
  );
};

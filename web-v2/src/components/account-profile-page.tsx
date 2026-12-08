import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Award, BarChart3, BookOpen, Camera, CheckCircle2, Clock, FileCheck2, Image as ImageIcon, Loader2, RefreshCw, Sparkles, X } from 'lucide-react';
import { useAuth } from '@legacy/components/auth/AuthGate';
import { authApi } from '@legacy/services/auth-api';
import type { BandSource, MyRecord } from '@legacy/services/auth-api';
import { api, ApiError } from '@legacy/services/api-client';
import type { SrsStats } from '@legacy/types';
import type { UsecaseId } from '@legacy/types/usecases';
import { formatTime, SKILL_NAMES, taskLabel } from '@legacy/components/reports/report-labels';
import { ROLE_LABEL, RoleChip } from './account-badge';
import { COVER_PRESETS, loadProfileMedia, resizeImageToDataUrl, saveProfileMedia, type ProfileMedia } from './profile-media';

type ProfileTab = 'results' | 'stats';
type UcFilter = 'all' | 'uc01' | 'uc09' | 'uc02' | 'uc07' | 'uc03';

const UC_LABELS: Record<string, string> = {
  uc01: 'Kiểm tra đầu vào',
  uc02: 'Luyện Writing',
  uc03: 'Speaking Mock Test',
  uc07: 'Hội đồng chấm Writing',
  uc09: 'Thi thử 4 kỹ năng',
};

const SOURCE_BADGE: Record<BandSource, { text: string; cls: string }> = {
  ai_estimate: { text: 'AI ước lượng', cls: 'bg-blush-50 text-blush-700 border-blush-200' },
  teacher_approved: { text: 'Giáo viên đã duyệt', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  teacher_adjusted: { text: 'Giáo viên điều chỉnh', cls: 'bg-sky-50 text-sky-700 border-sky-200' },
  pending_review: { text: 'Chờ giáo viên duyệt', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  rejected: { text: 'Đã từ chối', cls: 'bg-red-50 text-red-700 border-red-200' },
};

const FILTER_TABS: [UcFilter, string][] = [
  ['all', 'Tất cả đề đã làm'],
  ['uc09', 'Thi thử 4 kỹ năng'],
  ['uc01', 'Kiểm tra đầu vào'],
  ['uc02', 'Writing'],
  ['uc07', 'Hội đồng chấm'],
  ['uc03', 'Speaking'],
];

const SKILLS: MyRecord['skill'][] = ['listening', 'reading', 'writing', 'speaking'];

interface AccountProfilePageProps {
  onNavigate: (usecase: UsecaseId) => void;
}

export const AccountProfilePage: React.FC<AccountProfilePageProps> = ({ onNavigate }) => {
  const { user, role } = useAuth();
  const [tab, setTab] = useState<ProfileTab>('results');
  const [filter, setFilter] = useState<UcFilter>('all');
  const [records, setRecords] = useState<MyRecord[]>([]);
  const [disclaimer, setDisclaimer] = useState<string>('');
  const [srs, setSrs] = useState<SrsStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const userId = user?.user_id ?? '';
  const [media, setMedia] = useState<ProfileMedia>(() => loadProfileMedia(userId));
  const [showCoverPicker, setShowCoverPicker] = useState(false);
  const avatarInputRef = useRef<HTMLInputElement>(null);
  const coverInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setMedia(loadProfileMedia(userId));
  }, [userId]);

  const updateMedia = (patch: Partial<ProfileMedia>) => {
    const next = { ...media, ...patch };
    if (!userId || !saveProfileMedia(userId, next)) {
      setError('Bộ nhớ trình duyệt đã đầy, hãy chọn ảnh có dung lượng nhỏ hơn.');
      return;
    }
    setError(null);
    setMedia(next);
  };

  const handleAvatarFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    try {
      const dataUrl = await resizeImageToDataUrl(file, 320, 320);
      updateMedia({ avatarUrl: dataUrl });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được ảnh đại diện.');
    }
  };

  const handleCoverFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    try {
      const dataUrl = await resizeImageToDataUrl(file, 1400, 480);
      updateMedia({ coverUrl: dataUrl });
      setShowCoverPicker(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được ảnh nền.');
    }
  };

  const fetchProfileData = useCallback(
    (silent = false) => {
      if (silent) setRefreshing(true);
      else setLoading(true);
      return Promise.all([
        authApi.myRecords(),
        role === 'learner' ? api.srsStats().catch(() => null) : Promise.resolve(null),
      ])
        .then(([mine, srsStats]) => {
          setRecords(mine.records);
          setDisclaimer(mine.estimate_disclaimer);
          setSrs(srsStats);
          setError(null);
        })
        .catch((err) => {
          setError(err instanceof ApiError ? err.detail : 'Không tải được dữ liệu kết quả.');
        })
        .finally(() => {
          setLoading(false);
          setRefreshing(false);
        });
    },
    [role],
  );

  useEffect(() => {
    void fetchProfileData(false);
    const onFocus = () => {
      void fetchProfileData(true);
    };
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, [fetchProfileData]);

  const sorted = useMemo(
    () => [...records].sort((a, b) => b.created_at - a.created_at),
    [records],
  );

  const filtered = useMemo(
    () => (filter === 'all' ? sorted : sorted.filter((r) => r.uc === filter)),
    [sorted, filter],
  );

  const summary = useMemo(() => {
    const scored = sorted.filter((r) => typeof r.visible_band === 'number');
    const avg =
      scored.length > 0
        ? (scored.reduce((sum, r) => sum + (r.visible_band ?? 0), 0) / scored.length).toFixed(1)
        : null;
    const pendingCount = sorted.filter((r) => r.review_status === 'pending').length;
    const approvedCount = sorted.filter(
      (r) => r.review_status === 'approved' || r.review_status === 'adjusted',
    ).length;
    return { total: sorted.length, avg, pendingCount, approvedCount };
  }, [sorted]);

  const bySkill = useMemo(() => {
    return SKILLS.map((skill) => {
      const items = sorted.filter((r) => r.skill === skill);
      const scored = items.filter((r) => typeof r.visible_band === 'number');
      const latest = scored[0]?.visible_band ?? null;
      const best = scored.length > 0 ? Math.max(...scored.map((r) => r.visible_band ?? 0)) : null;
      return { skill, count: items.length, latest, best };
    });
  }, [sorted]);

  if (!user || !role) return null;

  const initial = user.display_name.trim().split(/\s+/).pop()?.charAt(0).toUpperCase() ?? '?';
  const activePreset = COVER_PRESETS.find((p) => p.id === media.coverPreset) ?? COVER_PRESETS[0];
  const srsReviewed = srs ? (srs.reviewed ?? Math.max(0, srs.total - srs.new)) : 0;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <input
        ref={avatarInputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => void handleAvatarFile(e)}
      />
      <input
        ref={coverInputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => void handleCoverFile(e)}
      />

      {/* Study4-style profile header: customizable cover banner + avatar + name */}
      <section className="overflow-hidden rounded-3xl border border-line bg-surface shadow-sm">
        <div
          className={`relative h-32 w-full sm:h-40 ${media.coverUrl ? 'bg-cover bg-center' : activePreset.className}`}
          style={media.coverUrl ? { backgroundImage: `url("${media.coverUrl}")` } : undefined}
        >
          <div className="absolute right-3 top-3 flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowCoverPicker((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/60 bg-white/85 px-3 py-1.5 text-xs font-semibold text-ink shadow-sm backdrop-blur transition-colors hover:bg-white"
            >
              <ImageIcon className="h-3.5 w-3.5 text-blush-600" aria-hidden="true" />
              Đổi ảnh nền
            </button>
          </div>
          {showCoverPicker && (
            <div className="absolute right-3 top-12 z-20 w-64 rounded-2xl border border-line bg-surface p-3 shadow-lg">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-bold text-ink">Chọn ảnh nền</span>
                <button
                  type="button"
                  onClick={() => setShowCoverPicker(false)}
                  aria-label="Đóng"
                  className="rounded-lg p-1 text-ink-soft hover:bg-page"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="grid grid-cols-2 gap-1.5">
                {COVER_PRESETS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => {
                      updateMedia({ coverUrl: undefined, coverPreset: p.id });
                      setShowCoverPicker(false);
                    }}
                    className={`rounded-lg border px-2 py-1.5 text-left text-xs font-medium ${
                      !media.coverUrl && activePreset.id === p.id
                        ? 'border-blush-600 ring-1 ring-blush-600'
                        : 'border-line'
                    }`}
                  >
                    <span className={`mb-1 block h-4 w-full rounded ${p.className}`} />
                    {p.label}
                  </button>
                ))}
              </div>
              <div className="mt-2.5 flex gap-1.5 border-t border-line pt-2.5">
                <button
                  type="button"
                  onClick={() => coverInputRef.current?.click()}
                  className="flex-1 rounded-lg bg-blush-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-blush-700"
                >
                  Tải ảnh lên
                </button>
                {media.coverUrl && (
                  <button
                    type="button"
                    onClick={() => {
                      updateMedia({ coverUrl: undefined });
                      setShowCoverPicker(false);
                    }}
                    className="rounded-lg border border-line px-2.5 py-1.5 text-xs font-semibold text-ink-soft hover:bg-page"
                  >
                    Mặc định
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
        <div className="px-6 pb-6 text-center">
          <div className="relative -mt-12 inline-block">
            <div className="inline-flex h-24 w-24 items-center justify-center overflow-hidden rounded-full border-4 border-surface bg-blush-600 font-display text-3xl font-extrabold text-white shadow-md">
              {media.avatarUrl ? (
                <img src={media.avatarUrl} alt={user.display_name} className="h-full w-full object-cover" />
              ) : (
                initial
              )}
            </div>
            <button
              type="button"
              onClick={() => avatarInputRef.current?.click()}
              title="Đổi ảnh đại diện"
              aria-label="Đổi ảnh đại diện"
              className="absolute bottom-0 right-0 flex h-8 w-8 items-center justify-center rounded-full border-2 border-surface bg-surface text-ink shadow hover:bg-blush-50 hover:text-blush-700"
            >
              <Camera className="h-4 w-4" aria-hidden="true" />
            </button>
            {media.avatarUrl && (
              <button
                type="button"
                onClick={() => updateMedia({ avatarUrl: undefined })}
                title="Xoá ảnh đại diện"
                aria-label="Xoá ảnh đại diện"
                className="absolute -right-1 top-0 flex h-6 w-6 items-center justify-center rounded-full border border-line bg-surface text-ink-soft shadow-sm hover:text-red-600"
              >
                <X className="h-3 w-3" aria-hidden="true" />
              </button>
            )}
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            <h1 className="font-display text-2xl font-bold text-ink">{user.display_name}</h1>
            <RoleChip role={role} />
          </div>
          <p className="mt-1 text-sm text-ink-soft">
            @{user.username}
            {user.classes.length > 0 && ` · Lớp: ${user.classes.map((c) => c.name).join(', ')}`}
          </p>

          {/* Study4-style profile tabs */}
          <div className="mt-6 flex justify-center gap-6 border-t border-line pt-3">
            <button
              type="button"
              onClick={() => setTab('results')}
              className={`border-b-2 pb-2 text-sm font-semibold transition-colors ${
                tab === 'results'
                  ? 'border-blush-600 text-blush-700'
                  : 'border-transparent text-ink-soft hover:text-ink'
              }`}
            >
              Kết quả luyện thi
            </button>
            <button
              type="button"
              onClick={() => setTab('stats')}
              className={`border-b-2 pb-2 text-sm font-semibold transition-colors ${
                tab === 'stats'
                  ? 'border-blush-600 text-blush-700'
                  : 'border-transparent text-ink-soft hover:text-ink'
              }`}
            >
              Thống kê kỹ năng
            </button>
          </div>
        </div>
      </section>

      {role === 'teacher' ? (
        <section className="mt-6 rounded-2xl border border-line bg-surface p-6 text-center">
          <p className="text-sm text-ink-soft">
            Bạn đang đăng nhập với vai trò <strong className="text-ink">{ROLE_LABEL[role]}</strong>.
          </p>
          <button
            type="button"
            onClick={() => onNavigate('uc10-reports')}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-blush-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-blush-700"
          >
            <BarChart3 className="h-4 w-4" aria-hidden="true" />
            Mở Báo cáo &amp; duyệt điểm
          </button>
        </section>
      ) : (
        <div className="mt-6 space-y-6">
          {/* Summary metrics row */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-ink-soft">
                <FileCheck2 className="h-4 w-4 text-blush-600" aria-hidden="true" />
                Bài đã làm
              </div>
              <p className="mt-1.5 font-display text-2xl font-bold text-ink">{summary.total}</p>
            </div>
            <div className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-ink-soft">
                <Award className="h-4 w-4 text-blush-600" aria-hidden="true" />
                Band TB ước lượng
              </div>
              <p className="mt-1.5 font-display text-2xl font-bold text-ink">
                {summary.avg ?? '—'}
              </p>
            </div>
            <div className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-ink-soft">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                Giáo viên đã duyệt
              </div>
              <p className="mt-1.5 font-display text-2xl font-bold text-ink">
                {summary.approvedCount}
                {summary.pendingCount > 0 && (
                  <span className="ml-1.5 text-xs font-normal text-amber-700">
                    ({summary.pendingCount} chờ duyệt)
                  </span>
                )}
              </p>
            </div>
            <div className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-ink-soft">
                <BookOpen className="h-4 w-4 text-blush-600" aria-hidden="true" />
                Từ vựng đã ôn tập
              </div>
              <p className="mt-1.5 font-display text-2xl font-bold text-ink">
                {srs ? `${srsReviewed}/${srs.total}` : '—'}
              </p>
              {srs && (
                <p className="mt-0.5 text-xs text-ink-soft">
                  Đã thuộc: {srs.mature} · Hôm nay: {srs.reviews_today}
                </p>
              )}
            </div>
          </div>

          {error && (
            <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </p>
          )}

          {loading ? (
            <div role="status" className="flex items-center gap-2 rounded-2xl border border-line bg-surface p-8 text-sm text-ink-soft">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Đang tải kết quả luyện thi…
            </div>
          ) : tab === 'results' ? (
            <section className="space-y-4 rounded-2xl border border-line bg-surface p-5 sm:p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-display text-lg font-bold text-ink">Danh sách đề &amp; bài đã làm</h2>
                  {disclaimer && (
                    <p className="mt-0.5 text-xs text-ink-soft">{disclaimer}</p>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void fetchProfileData(true)}
                    disabled={refreshing}
                    className="inline-flex items-center gap-1.5 rounded-full border border-line bg-page px-3 py-1.5 text-xs font-semibold text-ink hover:bg-blush-50 disabled:opacity-60"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 text-blush-600 ${refreshing ? 'animate-spin' : ''}`} aria-hidden="true" />
                    Làm mới
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('uc10-reports')}
                    className="inline-flex items-center gap-1.5 rounded-full border border-line bg-page px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-blush-50"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-blush-600" aria-hidden="true" />
                    Báo cáo tiến bộ tuần
                  </button>
                </div>
              </div>

              {/* Filter pills */}
              <div className="flex flex-wrap gap-2">
                {FILTER_TABS.map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setFilter(id)}
                    className={`rounded-full px-3.5 py-1 text-xs font-semibold transition-colors ${
                      filter === id
                        ? 'bg-blush-600 text-white'
                        : 'border border-line bg-page text-ink-soft hover:bg-blush-50 hover:text-ink'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {filtered.length === 0 ? (
                <div className="rounded-xl border border-dashed border-line bg-page p-8 text-center">
                  <p className="text-sm text-ink-soft">Chưa có kết quả nào trong mục này.</p>
                  <button
                    type="button"
                    onClick={() => onNavigate('uc09-longtest')}
                    className="mt-3 rounded-xl bg-blush-600 px-4 py-2 text-xs font-bold text-white hover:bg-blush-700"
                  >
                    Làm đề thi thử ngay
                  </button>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-line text-xs font-semibold uppercase tracking-wide text-ink-soft">
                        <th className="py-2.5 pr-4">Bài thi / Hoạt động</th>
                        <th className="py-2.5 pr-4">Kỹ năng</th>
                        <th className="py-2.5 pr-4">Ngày làm</th>
                        <th className="py-2.5 pr-4">Trạng thái</th>
                        <th className="py-2.5 text-right">Band</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {filtered.map((r) => {
                        const badge = SOURCE_BADGE[r.band_source];
                        return (
                          <tr key={r.record_id} className="hover:bg-page/60">
                            <td className="py-3 pr-4">
                              <span className="font-semibold text-ink">
                                {UC_LABELS[r.uc] ?? r.uc.toUpperCase()}
                              </span>
                              {r.task && (
                                <span className="ml-1.5 text-xs text-ink-soft">· {taskLabel(r.task)}</span>
                              )}
                              {r.teacher_note && (
                                <p className="mt-0.5 text-xs text-ink-soft">Giáo viên: {r.teacher_note}</p>
                              )}
                            </td>
                            <td className="py-3 pr-4 text-ink">{SKILL_NAMES[r.skill]}</td>
                            <td className="py-3 pr-4 text-xs text-ink-soft">
                              <span className="inline-flex items-center gap-1">
                                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                                {formatTime(r.created_at)}
                              </span>
                            </td>
                            <td className="py-3 pr-4">
                              <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.cls}`}>
                                {badge.text}
                              </span>
                            </td>
                            <td className="py-3 text-right font-display text-base font-bold text-blush-700">
                              {r.visible_band !== null ? r.visible_band.toFixed(1) : '—'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : (
            <section className="space-y-4 rounded-2xl border border-line bg-surface p-5 sm:p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-display text-lg font-bold text-ink">Thống kê theo từng kỹ năng</h2>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => onNavigate('uc06-srs')}
                    className="rounded-full border border-line bg-page px-3.5 py-1.5 text-xs font-semibold text-ink hover:bg-blush-50"
                  >
                    Ôn tập từ vựng
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('uc10-reports')}
                    className="rounded-full bg-blush-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blush-700"
                  >
                    Xem báo cáo chi tiết
                  </button>
                </div>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                {bySkill.map((s) => (
                  <div key={s.skill} className="rounded-2xl border border-line bg-page p-4">
                    <div className="flex items-center justify-between">
                      <h3 className="font-display text-base font-bold text-ink">{SKILL_NAMES[s.skill]}</h3>
                      <span className="text-xs font-semibold text-ink-soft">{s.count} lượt làm</span>
                    </div>
                    <div className="mt-3 flex items-baseline gap-6 text-sm">
                      <div>
                        <span className="block text-xs text-ink-soft">Gần nhất</span>
                        <span className="font-display text-xl font-bold text-blush-700">
                          {s.latest !== null ? s.latest.toFixed(1) : '—'}
                        </span>
                      </div>
                      <div>
                        <span className="block text-xs text-ink-soft">Cao nhất</span>
                        <span className="font-display text-xl font-bold text-ink">
                          {s.best !== null ? s.best.toFixed(1) : '—'}
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
};

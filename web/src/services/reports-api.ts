import { jsonPost, request } from './api-client';
import type {
  AssistantAnswer,
  AuditEntryView,
  ClassOverview,
  ReportSummary,
  ReviewDecision,
  ReviewQueue,
  ReviewResult,
  StoredReport,
  TeacherWeekView,
} from '../types/reports';

const key = (k: string) => encodeURIComponent(k);

export interface ReviewInput {
  decision: ReviewDecision;
  teacher_band?: number;
  note?: string;
}

/** UC-10. Every number, label and permission is decided by the server; the UI only shows it. */
export const reportsApi = {
  // Teacher (own classes only; another class answers 404).
  teacherClasses: () => request<{ estimate_disclaimer: string; classes: ClassOverview[] }>('/api/teacher/classes'),
  teacherReviews: () => request<ReviewQueue>('/api/teacher/reviews'),
  review: (recordId: string, input: ReviewInput) =>
    request<ReviewResult>(`/api/teacher/reviews/${key(recordId)}`, jsonPost(input)),
  learnerWeek: (learnerId: string, week?: string) =>
    request<TeacherWeekView>(
      `/api/teacher/learners/${key(learnerId)}/reports${week ? `?week=${key(week)}` : ''}`
    ),
  startReport: (learnerId: string, week?: string) =>
    request<{ created: boolean; report: StoredReport }>(
      `/api/teacher/learners/${key(learnerId)}/reports`,
      jsonPost({ week: week ?? null })
    ),
  publish: (reportId: string) =>
    request<{ report: StoredReport; already_published: boolean }>(
      `/api/teacher/reports/${key(reportId)}/publish`,
      jsonPost()
    ),
  audit: (limit = 100) => request<{ entries: AuditEntryView[] }>(`/api/teacher/audit?limit=${limit}`),
  askTeacher: (question: string) => request<AssistantAnswer>('/api/teacher/assistant', jsonPost({ question })),

  // Learner (own published reports only).
  myReports: () => request<{ estimate_disclaimer: string; reports: ReportSummary[] }>('/api/me/reports'),
  myReport: (reportId: string) => request<StoredReport>(`/api/me/reports/${key(reportId)}`),
  askMe: (question: string) => request<AssistantAnswer>('/api/me/assistant', jsonPost({ question })),
};

import React from 'react';
import { useAuth } from '../auth/AuthGate';
import { LearnerProgress } from '../reports/LearnerProgress';
import { TeacherReports } from '../reports/TeacherReports';

/** UC-10. One screen id for both roles: the signed-in role decides the view (the server enforces it). */
export const UC10TeacherReports: React.FC<{ onNavigateToPractice: () => void }> = ({ onNavigateToPractice }) => {
  const { role } = useAuth();
  return role === 'teacher' ? <TeacherReports /> : <LearnerProgress onNavigateToPractice={onNavigateToPractice} />;
};

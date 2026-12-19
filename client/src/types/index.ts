// client/src/types/index.ts

// Backend'den (Django) giriş yapınca dönecek cevabın tipi
export interface AuthResponse {
  access: string;   // Erişim anahtarı
  refresh: string;  // Yenileme anahtarı
}

// Giriş formundan göndereceğimiz verilerin tipi
export interface LoginCredentials {
  username: string; // Django varsayılan olarak 'username' bekler
  password: string;
}

// İleride kullanıcı bilgilerini de buraya ekleyeceğiz
export interface User {
  id: number;
  username: string;
  email: string;
  first_name?: string;
  last_name?: string;
}

export interface RegisterCredentials {
  username: string;
  email: string;
  password: string;
}
export interface Recommendation {
  researcher_id: number; full_name: string; department_name: string;
  score: number; match_score?: number; match_reasons: string[]; is_complementary: boolean;
}
export interface Notice {
  notification_id: number; id?: number; request_id: number; title: string; message: string;
  sender_name: string; sender_title?: string; sender_bio?: string;
  project_name: string; project_id?: number; status: string;
  request_message?: string; rejection_note?: string; response_message?: string; created_at?: string;
  is_read?: boolean; is_actionable?: boolean; can_respond?: boolean;
}
export interface MemberRecord { researcher_id: number; full_name: string; role?: string }
export interface ProjectRecord {
  project_id: number; title: string; pi: number; pi_name?: string;
  summary?: string; requirements?: string; phase: string; status?: string;
  start_date?: string; end_date?: string; created_at?: string; estimated_budget?: string;
  analysis_status?: string; analysis_error?: string;
  members?: MemberRecord[]; funding?: { agency_name: string; amount: string }[];
}
export interface ResearcherProfile {
  researcher_id: number; full_name: string; email?: string; title: string | null; bio: string | null;
  department: number | null; department_name: string; role: string;
  skills: Record<string, number>; suggestions: Recommendation[]; notifications: Notice[];
  is_analyzing: boolean; analysis_status: string; analysis_error: string;
}

import type { Notice } from '@/types';
export interface NotificationFeed {
  researcher_id?: number;
  notifications: Notice[];
  unread_count: number;
  message_unread_count: number;
}
export interface CommunicationsContext {
  realtimeConnected: boolean;
  feed: NotificationFeed | null;
  refreshFeed: () => void;
}
export interface DirectMessage {
  id: number; sender_id: number; recipient_id: number;
  body: string; client_id: string; created_at: string; read_at: string | null;
}
export interface MessageThread {
  peer_id: number; full_name: string; last_message: string;
  last_message_id: number; last_created_at: string; unread_count: number;
}

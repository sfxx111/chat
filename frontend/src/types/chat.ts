export type MessageRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  status?: string;
}

export interface AuthUser {
  id: string;
  username: string;
  display_name: string;
  programming_language: "java" | "python" | "javascript" | "typescript" | "go" | "cpp" | null;
  response_language: "zh-CN" | "en";
}

export interface UserPreferences {
  language: "zh-CN" | "en";
  programming_language: "auto" | "java" | "python" | "javascript" | "typescript" | "go" | "cpp";
  detail_level: "concise" | "balanced" | "detailed";
  expertise: "beginner" | "intermediate" | "expert";
  user_context: string;
  custom_instructions: string;
}

export type ChatStatus =
  | "idle"
  | "generating"
  | "reconnecting"
  | "completed"
  | "stopped"
  | "error";

export type ChatTaskStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface ChatTaskCreated {
  task_id: string;
  conversation_id: string;
  assistant_message_id: string;
  status: ChatTaskStatus;
}

export interface ChatTaskSnapshot {
  task_id: string;
  status: ChatTaskStatus;
  content: string;
  last_event_id: number;
  error: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  preview: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: Array<ChatMessage & { status: string; created_at: string }>;
}

export interface ModelListResponse {
  models: string[];
  default: string | null;
}

export type InterviewType = "online" | "onsite" | "phone" | "other";
export type InterviewStatus = "scheduled" | "completed" | "cancelled";

export interface InterviewItem {
  id: string;
  company: string;
  role: string;
  interview_at: string;
  interview_type: InterviewType;
  status: InterviewStatus;
  notes: string;
  created_at: string;
  updated_at: string;
}

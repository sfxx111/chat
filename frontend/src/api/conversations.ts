import type { ConversationDetail, ConversationSummary } from "../types/chat";


export async function fetchConversations(): Promise<ConversationSummary[]> {
  const response = await fetch("/api/conversations");
  if (!response.ok) throw new Error("历史会话加载失败");
  return response.json() as Promise<ConversationSummary[]>;
}


export async function fetchConversation(id: string): Promise<ConversationDetail> {
  const response = await fetch(`/api/conversations/${id}`);
  if (!response.ok) throw new Error("会话内容加载失败");
  return response.json() as Promise<ConversationDetail>;
}


export async function deleteConversation(id: string): Promise<void> {
  const response = await fetch(`/api/conversations/${id}`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) {
    throw new Error("删除会话失败");
  }
}

import type { ChatTaskCreated, ChatTaskSnapshot, UserPreferences } from "../types/chat";


async function errorMessage(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as
    | { detail?: string }
    | null;
  return body?.detail ?? `请求失败：${response.status}`;
}


export async function createChatTask(
  message: string,
  model: string,
  conversationId: string | null,
  preferences: UserPreferences,
  signal: AbortSignal,
): Promise<ChatTaskCreated> {
  const response = await fetch("/api/chat/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      model,
      conversation_id: conversationId,
      preferences,
    }),
    signal,
  });
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json() as Promise<ChatTaskCreated>;
}


export async function fetchChatTask(
  taskId: string,
  signal: AbortSignal,
): Promise<ChatTaskSnapshot> {
  const response = await fetch(`/api/chat/tasks/${taskId}`, { signal });
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json() as Promise<ChatTaskSnapshot>;
}


export async function openChatTaskStream(
  taskId: string,
  afterEventId: number,
  signal: AbortSignal,
): Promise<Response> {
  const response = await fetch(
    `/api/chat/tasks/${taskId}/stream?after=${afterEventId}`,
    { signal },
  );
  if (!response.ok) throw new Error(await errorMessage(response));
  return response;
}


export async function cancelChatTask(taskId: string): Promise<void> {
  const response = await fetch(`/api/chat/tasks/${taskId}`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) {
    throw new Error(await errorMessage(response));
  }
}

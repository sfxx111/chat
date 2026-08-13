import type { AuthUser } from "../types/chat";


async function authError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as { detail?: string } | null;
  return body?.detail ?? "登录失败";
}


export async function login(username: string, password: string): Promise<AuthUser> {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!response.ok) throw new Error(await authError(response));
  return response.json() as Promise<AuthUser>;
}


export async function fetchCurrentUser(): Promise<AuthUser | null> {
  const response = await fetch("/api/auth/me");
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("登录状态检查失败");
  return response.json() as Promise<AuthUser>;
}


export async function logout(): Promise<void> {
  await fetch("/api/auth/logout", { method: "POST" });
}


export async function updateResponseLanguage(
  responseLanguage: AuthUser["response_language"],
): Promise<AuthUser> {
  const response = await fetch("/api/auth/preferences", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ response_language: responseLanguage }),
  });
  if (!response.ok) throw new Error("回答语言保存失败");
  return response.json() as Promise<AuthUser>;
}

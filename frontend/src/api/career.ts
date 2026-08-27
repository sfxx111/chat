import type { InterviewItem, InterviewStatus, InterviewType } from "../types/chat";


export interface InterviewInput {
  company: string;
  role: string;
  interview_at: string;
  interview_type: InterviewType;
  notes: string;
}


export async function fetchInterviews(): Promise<InterviewItem[]> {
  const response = await fetch("/api/career/interviews");
  if (!response.ok) throw new Error("项目节点加载失败");
  return response.json() as Promise<InterviewItem[]>;
}


export async function createInterview(input: InterviewInput): Promise<InterviewItem> {
  const response = await fetch("/api/career/interviews", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!response.ok) throw new Error("项目节点保存失败");
  return response.json() as Promise<InterviewItem>;
}


export async function updateInterviewStatus(
  id: string,
  status: InterviewStatus,
  notes?: string,
): Promise<InterviewItem> {
  const response = await fetch(`/api/career/interviews/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, notes }),
  });
  if (!response.ok) throw new Error("项目节点更新失败");
  return response.json() as Promise<InterviewItem>;
}


export async function deleteInterview(id: string): Promise<void> {
  const response = await fetch(`/api/career/interviews/${id}`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) throw new Error("项目节点删除失败");
}

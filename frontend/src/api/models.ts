import type { ModelListResponse } from "../types/chat";


export async function fetchModels(): Promise<ModelListResponse> {
  const response = await fetch("/api/models");

  if (!response.ok) {
    throw new Error(`模型列表请求失败：${response.status}`);
  }

  return response.json() as Promise<ModelListResponse>;
}

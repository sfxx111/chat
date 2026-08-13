export interface SseEvent<T = Record<string, unknown>> {
  id: number | null;
  event: string;
  data: T;
}


export function parseSseEvent(eventText: string): SseEvent | null {
  let eventId: number | null = null;
  let eventName = "message";
  const dataLines: string[] = [];

  for (const line of eventText.split(/\r?\n/)) {
    if (line.startsWith("id:")) {
      const parsed = Number.parseInt(line.slice(3).trim(), 10);
      eventId = Number.isNaN(parsed) ? null : parsed;
    } else if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) {
    return null;
  }

  return {
    id: eventId,
    event: eventName,
    data: JSON.parse(dataLines.join("\n")) as Record<string, unknown>,
  };
}


interface ReadSseOptions {
  signal: AbortSignal;
  onMessage: (content: string) => void;
  onEventId: (eventId: number) => void;
}

export interface StreamResult {
  status: "completed" | "failed";
  error?: string;
}


export async function readChatStream(
  response: Response,
  options: ReadSseOptions,
): Promise<StreamResult> {
  if (!response.body) {
    throw new Error("当前浏览器不支持流式响应");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let terminalResult: StreamResult | null = null;

  while (true) {
    options.signal.throwIfAborted();
    const { value, done } = await reader.read();

    if (done) {
      buffer += decoder.decode();
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const eventTexts = buffer.split(/\r?\n\r?\n/);
    buffer = eventTexts.pop() ?? "";

    for (const eventText of eventTexts) {
      const event = parseSseEvent(eventText);
      if (!event) continue;
      if (event.id !== null) options.onEventId(event.id);

      if (event.event === "message") {
        const content = event.data.content;
        if (typeof content === "string") {
          options.onMessage(content);
        }
      } else if (event.event === "done") {
        terminalResult = { status: "completed" };
      } else if (event.event === "error") {
        const message = event.data.message;
        terminalResult = {
          status: "failed",
          error: typeof message === "string" ? message : "生成过程中发生错误",
        };
      }
    }
  }

  if (terminalResult) return terminalResult;
  throw new Error("连接意外结束，准备重新连接");
}

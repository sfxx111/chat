import { useCallback, useEffect, useRef, useState } from "react";

import {
  cancelChatTask,
  createChatTask,
  fetchChatTask,
  openChatTaskStream,
} from "../api/chatTasks";
import { fetchConversation } from "../api/conversations";
import { readChatStream } from "../lib/sse";
import type { ChatMessage, ChatStatus, UserPreferences } from "../types/chat";


const MAX_RECONNECT_ATTEMPTS = 8;


function newMessage(role: ChatMessage["role"], content: string): ChatMessage {
  return { id: crypto.randomUUID(), role, content };
}


function wait(milliseconds: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timeout = window.setTimeout(resolve, milliseconds);
    signal.addEventListener(
      "abort",
      () => {
        window.clearTimeout(timeout);
        reject(new DOMException("Aborted", "AbortError"));
      },
      { once: true },
    );
  });
}


export function useChatStream() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [status, setStatus] = useState<ChatStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [historyVersion, setHistoryVersion] = useState(0);
  const controllerRef = useRef<AbortController | null>(null);
  const taskIdRef = useRef<string | null>(null);
  const lastRequestRef = useRef<{
    message: string;
    model: string;
    preferences: UserPreferences;
  } | null>(null);
  const typewriterQueueRef = useRef("");
  const typewriterTargetRef = useRef<string | null>(null);
  const animationRef = useRef<number | null>(null);
  const drainResolversRef = useRef<Array<() => void>>([]);

  const resolveDrains = useCallback(() => {
    if (typewriterQueueRef.current) return;
    const resolvers = drainResolversRef.current.splice(0);
    resolvers.forEach((resolve) => resolve());
  }, []);

  const animateTypewriter = useCallback(() => {
    const queue = typewriterQueueRef.current;
    const targetId = typewriterTargetRef.current;
    if (!queue || !targetId) {
      animationRef.current = null;
      resolveDrains();
      return;
    }

    const count = queue.length > 240 ? 16 : queue.length > 80 ? 6 : 2;
    const visible = queue.slice(0, count);
    typewriterQueueRef.current = queue.slice(count);
    setMessages((current) =>
      current.map((item) =>
        item.id === targetId ? { ...item, content: item.content + visible } : item,
      ),
    );
    animationRef.current = requestAnimationFrame(animateTypewriter);
  }, [resolveDrains]);

  const enqueueText = useCallback(
    (content: string) => {
      typewriterQueueRef.current += content;
      if (animationRef.current === null) {
        animationRef.current = requestAnimationFrame(animateTypewriter);
      }
    },
    [animateTypewriter],
  );

  const waitForTypewriter = useCallback(() => {
    if (!typewriterQueueRef.current && animationRef.current === null) {
      return Promise.resolve();
    }
    return new Promise<void>((resolve) => drainResolversRef.current.push(resolve));
  }, []);

  const flushTypewriter = useCallback(() => {
    const content = typewriterQueueRef.current;
    const targetId = typewriterTargetRef.current;
    typewriterQueueRef.current = "";
    if (content && targetId) {
      setMessages((current) =>
        current.map((item) =>
          item.id === targetId ? { ...item, content: item.content + content } : item,
        ),
      );
    }
    resolveDrains();
  }, [resolveDrains]);

  const runRequest = useCallback(async (
    message: string,
    model: string,
    preferences: UserPreferences,
    replaceFailedAssistant = false,
  ) => {
    const userMessage = newMessage("user", message);
    const assistantMessage = newMessage("assistant", "");
    setMessages((current) => {
      if (replaceFailedAssistant && current.at(-1)?.role === "assistant") {
        return [...current.slice(0, -1), assistantMessage];
      }
      return [...current, userMessage, assistantMessage];
    });
    setStatus("generating");
    setError(null);

    typewriterTargetRef.current = assistantMessage.id;
    typewriterQueueRef.current = "";
    lastRequestRef.current = { message, model, preferences };
    const controller = new AbortController();
    controllerRef.current = controller;
    let receivedContent = "";
    let lastEventId = 0;

    try {
      const created = await createChatTask(
        message,
        model,
        conversationId,
        preferences,
        controller.signal,
      );
      taskIdRef.current = created.task_id;
      setConversationId(created.conversation_id);

      let reconnectAttempt = 0;
      while (true) {
        try {
          const response = await openChatTaskStream(
            created.task_id,
            lastEventId,
            controller.signal,
          );
          const result = await readChatStream(response, {
            signal: controller.signal,
            onEventId: (eventId) => {
              lastEventId = Math.max(lastEventId, eventId);
            },
            onMessage: (content) => {
              receivedContent += content;
              enqueueText(content);
            },
          });

          if (result.status === "failed") {
            throw new Error(result.error ?? "生成过程中发生错误");
          }
          await waitForTypewriter();
          setStatus("completed");
          setHistoryVersion((current) => current + 1);
          break;
        } catch (streamError) {
          if (controller.signal.aborted) throw streamError;

          let snapshot = null;
          try {
            snapshot = await fetchChatTask(created.task_id, controller.signal);
          } catch (snapshotError) {
            if (controller.signal.aborted) throw snapshotError;
          }

          if (snapshot) {
            if (snapshot.content.startsWith(receivedContent)) {
              const missing = snapshot.content.slice(receivedContent.length);
              if (missing) {
                receivedContent += missing;
                enqueueText(missing);
              }
              lastEventId = Math.max(lastEventId, snapshot.last_event_id);
            }

            if (snapshot.status === "completed") {
              await waitForTypewriter();
              setStatus("completed");
              setHistoryVersion((current) => current + 1);
              break;
            }
            if (snapshot.status === "failed" || snapshot.status === "cancelled") {
              throw new Error(snapshot.error ?? "生成任务失败");
            }
          }
          if (reconnectAttempt >= MAX_RECONNECT_ATTEMPTS) {
            throw new Error("网络持续不可用，请稍后重新生成");
          }

          setStatus("reconnecting");
          const delay = Math.min(500 * 2 ** reconnectAttempt, 8000);
          reconnectAttempt += 1;
          await wait(delay, controller.signal);
          setStatus("generating");
        }
      }
    } catch (caughtError) {
      flushTypewriter();
      if (controller.signal.aborted) {
        setStatus("stopped");
      } else {
        setError(caughtError instanceof Error ? caughtError.message : "未知错误");
        setStatus("error");
        setHistoryVersion((current) => current + 1);
      }
    } finally {
      controllerRef.current = null;
      taskIdRef.current = null;
    }
  }, [conversationId, enqueueText, flushTypewriter, waitForTypewriter]);

  const sendMessage = useCallback(
    (message: string, model: string, preferences: UserPreferences) =>
      runRequest(message, model, preferences),
    [runRequest],
  );

  const retryGeneration = useCallback(() => {
    const request = lastRequestRef.current;
    if (request && !controllerRef.current) {
      runRequest(request.message, request.model, request.preferences, true);
    }
  }, [runRequest]);

  const stopGeneration = useCallback(() => {
    const taskId = taskIdRef.current;
    controllerRef.current?.abort();
    flushTypewriter();
    if (taskId) void cancelChatTask(taskId);
  }, [flushTypewriter]);

  const newConversation = useCallback(() => {
    if (controllerRef.current) return;
    setMessages([]);
    setConversationId(null);
    setStatus("idle");
    setError(null);
    lastRequestRef.current = null;
  }, []);

  const loadConversation = useCallback(async (id: string) => {
    if (controllerRef.current) return;
    setError(null);
    try {
      const conversation = await fetchConversation(id);
      setMessages(conversation.messages.map(({ id, role, content, status }) => ({
        id,
        role,
        content,
        status,
      })));
      setConversationId(id);
      setStatus("idle");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "会话加载失败");
      setStatus("error");
    }
  }, []);

  useEffect(() => () => {
    controllerRef.current?.abort();
    if (animationRef.current !== null) cancelAnimationFrame(animationRef.current);
  }, []);

  return {
    messages,
    status,
    error,
    conversationId,
    historyVersion,
    isGenerating: status === "generating" || status === "reconnecting",
    canRetry: status === "error" && lastRequestRef.current !== null,
    sendMessage,
    retryGeneration,
    stopGeneration,
    newConversation,
    loadConversation,
  };
}

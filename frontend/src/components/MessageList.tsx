import { useCallback, useLayoutEffect, useMemo, useRef, useState } from "react";

import type { ChatMessage } from "../types/chat";
import { BrandMark } from "./BrandMark";


interface MessageListProps {
  messages: ChatMessage[];
  isGenerating: boolean;
}


const GAP = 28;
const OVERSCAN = 600;
const VIRTUALIZE_AFTER = 30;


function estimateHeight(message: ChatMessage): number {
  const approximateLines = Math.max(1, Math.ceil(message.content.length / 72));
  return message.role === "user" ? 42 + Math.max(0, approximateLines - 1) * 22 : Math.max(40, approximateLines * 29);
}


export function MessageList({ messages, isGenerating }: MessageListProps) {
  const scrollRef = useRef<HTMLElement>(null);
  const itemObserversRef = useRef(new Map<string, ResizeObserver>());
  const heightsRef = useRef(new Map<string, number>());
  const followOutputRef = useRef(true);
  const frameRef = useRef<number | null>(null);
  const [scrollState, setScrollState] = useState({ top: 0, height: 0 });
  const [measurementVersion, setMeasurementVersion] = useState(0);
  const virtualized = messages.length > VIRTUALIZE_AFTER;

  const layout = useMemo(() => {
    let offset = 0;
    return messages.map((message, index) => {
      const height = heightsRef.current.get(message.id) ?? estimateHeight(message);
      const item = { message, index, start: offset, height };
      offset += height + GAP;
      return item;
    });
  }, [messages, measurementVersion]);

  const totalHeight = layout.length === 0 ? 0 : layout.at(-1)!.start + layout.at(-1)!.height;
  const visibleItems = virtualized
    ? layout.filter(({ start, height }) => {
        const viewportStart = Math.max(0, scrollState.top);
        const viewportEnd = viewportStart + scrollState.height;
        return start + height >= viewportStart - OVERSCAN && start <= viewportEnd + OVERSCAN;
      })
    : layout;

  const measureItem = useCallback((id: string, node: HTMLElement | null) => {
    itemObserversRef.current.get(id)?.disconnect();
    itemObserversRef.current.delete(id);
    if (!node) return;

    const observer = new ResizeObserver(([entry]) => {
      const height = entry.borderBoxSize?.[0]?.blockSize ?? entry.contentRect.height;
      if (Math.abs((heightsRef.current.get(id) ?? 0) - height) < 0.5) return;
      heightsRef.current.set(id, height);
      setMeasurementVersion((current) => current + 1);
    });
    observer.observe(node);
    itemObserversRef.current.set(id, observer);
  }, []);

  const updateScrollState = useCallback(() => {
    const element = scrollRef.current;
    if (!element) return;
    const distanceFromBottom = element.scrollHeight - element.scrollTop - element.clientHeight;
    followOutputRef.current = distanceFromBottom < 80;
    setScrollState({ top: element.scrollTop, height: element.clientHeight });
  }, []);

  const handleScroll = useCallback(() => {
    if (frameRef.current !== null) return;
    frameRef.current = requestAnimationFrame(() => {
      frameRef.current = null;
      updateScrollState();
    });
  }, [updateScrollState]);

  const firstMessageId = messages[0]?.id;
  useLayoutEffect(() => {
    followOutputRef.current = true;
  }, [firstMessageId]);

  const lastMessage = messages.at(-1);
  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    if (followOutputRef.current) element.scrollTop = element.scrollHeight;
    updateScrollState();
  }, [messages.length, lastMessage?.content.length, measurementVersion, updateScrollState]);

  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    const resizeObserver = new ResizeObserver(updateScrollState);
    resizeObserver.observe(element);
    updateScrollState();
    return () => {
      resizeObserver.disconnect();
      itemObserversRef.current.forEach((observer) => observer.disconnect());
      itemObserversRef.current.clear();
      if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
    };
  }, [updateScrollState]);

  if (messages.length === 0) {
    return (
      <section className="conversation" ref={scrollRef}>
        <div className="empty-state">
          <BrandMark size="large" />
          <h2>有什么我能帮你的吗？</h2>
          <p>问问题、写代码，或者一起构建你的 Agent</p>
        </div>
      </section>
    );
  }

  return (
    <section className="conversation" ref={scrollRef} onScroll={handleScroll}>
      <div
        className={`message-list${virtualized ? " message-list-virtual" : ""}`}
        style={virtualized ? { height: totalHeight } : undefined}
        aria-live="polite"
      >
        {visibleItems.map(({ message, index, start }) => {
          const isPending =
            isGenerating &&
            message.role === "assistant" &&
            message.content.length === 0 &&
            index === messages.length - 1;

          return (
            <article
              className={`message message-${message.role}`}
              key={message.id}
              ref={(node) => measureItem(message.id, node)}
              style={virtualized ? { transform: `translateY(${start}px)` } : undefined}
            >
              {message.role === "assistant" && <BrandMark />}
              <div className="message-content">
                {isPending ? <span className="typing-indicator">正在思考</span> : message.content}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

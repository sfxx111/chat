import { FormEvent, KeyboardEvent, useState } from "react";
import { Paperclip, Plus, Send, Sparkles, Square } from "lucide-react";


interface ChatComposerProps {
  disabled: boolean;
  isGenerating: boolean;
  onSend: (message: string) => void;
  onStop: () => void;
}


export function ChatComposer({
  disabled,
  isGenerating,
  onSend,
  onStop,
}: ChatComposerProps) {
  const [message, setMessage] = useState("");

  function submit() {
    const trimmed = message.trim();
    if (!trimmed || disabled || isGenerating) return;
    onSend(trimmed);
    setMessage("");
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    submit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form className="composer" onSubmit={handleSubmit}>
      <textarea
        value={message}
        maxLength={4000}
        disabled={disabled || isGenerating}
        placeholder="发消息或输入问题"
        aria-label="输入消息"
        onChange={(event) => setMessage(event.target.value)}
        onKeyDown={handleKeyDown}
      />

      <div className="composer-tools" aria-hidden="true">
        <span><Plus size={17} /></span>
        <span><Paperclip size={16} /></span>
        <span className="composer-mode"><Sparkles size={15} /> 深度思考</span>
      </div>

      {isGenerating ? (
        <button
          className="icon-button stop-button"
          type="button"
          title="停止生成"
          aria-label="停止生成"
          onClick={onStop}
        >
          <Square size={18} fill="currentColor" />
        </button>
      ) : (
        <button
          className="icon-button send-button"
          type="submit"
          title="发送"
          aria-label="发送"
          disabled={disabled || !message.trim()}
        >
          <Send size={19} />
        </button>
      )}
    </form>
  );
}

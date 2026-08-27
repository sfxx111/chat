import { useEffect, useMemo, useState } from "react";
import { Menu, RotateCcw } from "lucide-react";

import { fetchCurrentUser, login, logout, updateResponseLanguage } from "./api/auth";
import { fetchInterviews } from "./api/career";
import { deleteConversation, fetchConversations } from "./api/conversations";
import { fetchModels } from "./api/models";
import { ChatComposer } from "./components/ChatComposer";
import { GrowthPanel } from "./components/GrowthPanel";
import { LanguageSelector } from "./components/LanguageSelector";
import { LoginScreen } from "./components/LoginScreen";
import { MessageList } from "./components/MessageList";
import { ModelSelector } from "./components/ModelSelector";
import { Sidebar } from "./components/Sidebar";
import { useChatStream } from "./hooks/useChatStream";
import type { AuthUser, ChatStatus, ConversationSummary, InterviewItem, UserPreferences } from "./types/chat";


const DEFAULT_PREFERENCES: UserPreferences = {
  language: "zh-CN",
  programming_language: "auto",
  detail_level: "balanced",
  expertise: "intermediate",
  user_context: "",
  custom_instructions: "",
};

const statusLabels: Record<ChatStatus, string> = {
  idle: "AI 生成内容仅供参考",
  generating: "正在生成回答",
  reconnecting: "连接中断，正在恢复",
  completed: "回答已完成",
  stopped: "已停止生成",
  error: "生成失败",
};


interface WorkspaceProps {
  user: AuthUser;
  onLogout: () => void;
}


function Workspace({ user, onLogout }: WorkspaceProps) {
  const [models, setModels] = useState<string[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [modelError, setModelError] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [interviews, setInterviews] = useState<InterviewItem[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [preferences, setPreferences] = useState<UserPreferences>({
    ...DEFAULT_PREFERENCES,
    language: user.response_language,
  });
  const chat = useChatStream();

  useEffect(() => {
    fetchModels()
      .then((result) => {
        setModels(result.models);
        setSelectedModel(result.default ?? result.models[0] ?? "");
      })
      .catch((error: unknown) => {
        setModelError(error instanceof Error ? error.message : "模型列表加载失败");
      });
  }, []);

  useEffect(() => {
    fetchConversations().then(setConversations).catch(() => setConversations([]));
  }, [chat.historyVersion]);

  useEffect(() => {
    fetchInterviews().then(setInterviews).catch(() => setInterviews([]));
  }, []);

  const statusText = useMemo(() => {
    if (modelError) return modelError;
    if (chat.error) return chat.error;
    return statusLabels[chat.status];
  }, [chat.error, chat.status, modelError]);

  async function handleDelete(id: string) {
    await deleteConversation(id);
    if (chat.conversationId === id) chat.newConversation();
    setConversations((current) => current.filter((item) => item.id !== id));
  }

  return (
    <div className="app-shell">
      <Sidebar
        conversations={conversations}
        activeId={chat.conversationId}
        open={sidebarOpen}
        disabled={chat.isGenerating}
        onClose={() => setSidebarOpen(false)}
        onNew={() => {
          chat.newConversation();
          setSidebarOpen(false);
        }}
        onSelect={(id) => {
          void chat.loadConversation(id);
          setSidebarOpen(false);
        }}
        onDelete={(id) => void handleDelete(id)}
        user={user}
        onLogout={onLogout}
      />
      {sidebarOpen && <button className="sidebar-scrim" aria-label="关闭侧栏" onClick={() => setSidebarOpen(false)} />}

      <main className="workspace-layout">
        <section className="chat-workspace">
          <header className="chat-header">
            <button className="quiet-icon mobile-menu" type="button" title="打开侧栏" onClick={() => setSidebarOpen(true)}>
              <Menu size={19} />
            </button>
            <div className="chat-title">
              <strong>{chat.conversationId ? "当前对话" : "新对话"}</strong>
              <span>{statusText}</span>
            </div>
            <div className="header-actions">
              <LanguageSelector
                value={preferences.language}
                disabled={chat.isGenerating}
                onChange={(language) => {
                  setPreferences((current) => ({ ...current, language }));
                  void updateResponseLanguage(language).catch(() => {
                    setPreferences((current) => ({ ...current, language: user.response_language }));
                  });
                }}
              />
              <ModelSelector
                models={models}
                value={selectedModel}
                disabled={chat.isGenerating || models.length === 0}
                onChange={setSelectedModel}
              />
            </div>
          </header>

          <MessageList messages={chat.messages} isGenerating={chat.isGenerating} />

          <section className="composer-dock">
            <div className="composer-status">
              <span className={`status-dot status-${chat.status}`} aria-hidden="true" />
              <span>{statusText}</span>
              {chat.canRetry && (
                <button className="retry-button" type="button" onClick={chat.retryGeneration}>
                  <RotateCcw size={14} /> 重新生成
                </button>
              )}
            </div>
            <ChatComposer
              disabled={!selectedModel || Boolean(modelError)}
              isGenerating={chat.isGenerating}
              onSend={(message) => chat.sendMessage(message, selectedModel, preferences)}
              onStop={chat.stopGeneration}
            />
            <p className="composer-note">AI 生成内容仅供研发参考，请核查关键结论</p>
          </section>
        </section>
        <GrowthPanel
          disabled={chat.isGenerating || !selectedModel || Boolean(modelError)}
          interviews={interviews}
          onInterviewsChange={setInterviews}
          onPrompt={(message) => chat.sendMessage(message, selectedModel, preferences)}
        />
      </main>
    </div>
  );
}


export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [loginPending, setLoginPending] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  useEffect(() => {
    fetchCurrentUser()
      .then(setUser)
      .catch((error: unknown) => setLoginError(error instanceof Error ? error.message : "登录状态检查失败"))
      .finally(() => setCheckingSession(false));
  }, []);

  async function handleLogin(username: string, password: string) {
    setLoginPending(true);
    setLoginError(null);
    try {
      setUser(await login(username, password));
    } catch (error) {
      setLoginError(error instanceof Error ? error.message : "登录失败");
    } finally {
      setLoginPending(false);
    }
  }

  async function handleLogout() {
    await logout();
    setUser(null);
  }

  if (checkingSession) return <div className="session-loading">正在检查登录状态</div>;
  if (!user) {
    return <LoginScreen loading={loginPending} error={loginError} onLogin={(username, password) => void handleLogin(username, password)} />;
  }
  return <Workspace user={user} onLogout={() => void handleLogout()} />;
}

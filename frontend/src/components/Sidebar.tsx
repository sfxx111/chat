import { LogOut, MessageCircle, MoreHorizontal, PanelLeftClose, Plus, Trash2 } from "lucide-react";

import type { AuthUser, ConversationSummary } from "../types/chat";
import { BrandMark } from "./BrandMark";


interface SidebarProps {
  conversations: ConversationSummary[];
  activeId: string | null;
  open: boolean;
  disabled: boolean;
  onClose: () => void;
  onNew: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  user: AuthUser;
  onLogout: () => void;
}


export function Sidebar({
  conversations,
  activeId,
  open,
  disabled,
  onClose,
  onNew,
  onSelect,
  onDelete,
  user,
  onLogout,
}: SidebarProps) {
  return (
    <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
      <div className="sidebar-brand">
        <BrandMark />
        <div>
          <strong>研效 AI</strong>
          <span>AI Dev Assistant</span>
        </div>
        <button className="quiet-icon sidebar-close" type="button" title="收起侧栏" onClick={onClose}>
          <PanelLeftClose size={18} />
        </button>
      </div>

      <button className="new-chat-button" type="button" disabled={disabled} onClick={onNew}>
        <Plus size={17} />
        新对话
      </button>

      <div className="history-heading">
        <span>最近对话</span>
        <MoreHorizontal size={16} aria-hidden="true" />
      </div>

      <nav className="history-list" aria-label="历史会话">
        {conversations.length === 0 ? (
          <p className="history-empty">还没有历史对话</p>
        ) : (
          conversations.map((conversation) => (
            <div
              className={`history-item ${conversation.id === activeId ? "history-item-active" : ""}`}
              key={conversation.id}
            >
              <button
                className="history-select"
                type="button"
                disabled={disabled}
                onClick={() => onSelect(conversation.id)}
              >
                <MessageCircle size={15} />
                <span>{conversation.title}</span>
              </button>
              <button
                className="history-delete"
                type="button"
                title="删除对话"
                aria-label={`删除 ${conversation.title}`}
                disabled={disabled}
                onClick={() => onDelete(conversation.id)}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))
        )}
      </nav>

      <div className="sidebar-profile">
        <span className="profile-avatar">{user.display_name.slice(0, 1)}</span>
        <div>
          <strong>{user.display_name}</strong>
          <span>@{user.username}</span>
        </div>
        <button className="quiet-icon profile-logout" type="button" title="退出登录" aria-label="退出登录" disabled={disabled} onClick={onLogout}>
          <LogOut size={16} />
        </button>
      </div>
    </aside>
  );
}

import { CalendarClock, CheckCircle2, ClipboardList, FileText, Trash2, Wand2 } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";

import { createInterview, deleteInterview, updateInterviewStatus } from "../api/career";
import type { InterviewItem, InterviewType } from "../types/chat";


interface GrowthPanelProps {
  disabled: boolean;
  interviews: InterviewItem[];
  onInterviewsChange: (interviews: InterviewItem[]) => void;
  onPrompt: (message: string) => void;
}


const interviewTypeLabels: Record<InterviewType, string> = {
  online: "线上同步",
  onsite: "现场评审",
  phone: "语音沟通",
  other: "其他协作",
};


function formatDateTime(value: string) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}


function buildReminderText(interview: InterviewItem) {
  return `请基于 ${interview.company} 项目的 ${interview.role} 研发节点生成一份推进清单。
节点时间：${interview.interview_at}
协作形式：${interviewTypeLabels[interview.interview_type]}
补充信息：${interview.notes || "暂无"}
请包含当前目标、待办拆解、风险点、依赖信息、交付物和下一次同步前的检查项。`;
}


export function GrowthPanel({
  disabled,
  interviews,
  onInterviewsChange,
  onPrompt,
}: GrowthPanelProps) {
  const [projectGoal, setProjectGoal] = useState("");
  const [projectNotes, setProjectNotes] = useState("");
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [interviewAt, setInterviewAt] = useState("");
  const [interviewType, setInterviewType] = useState<InterviewType>("online");
  const [interviewNotes, setInterviewNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nextInterview = useMemo(
    () =>
      interviews.find(
        (item) => item.status === "scheduled" && new Date(item.interview_at).getTime() >= Date.now(),
      ),
    [interviews],
  );

  function sendTemplate(kind: "tasks" | "progress" | "solution" | "docs") {
    const goal = projectGoal.trim() || "我的研发项目";
    const notes = projectNotes.trim() || "暂无补充";
    const templates = {
      tasks: `研发目标：${goal}\n项目背景：${notes}\n请帮我拆解成可执行的研发任务清单，按优先级、依赖关系和交付物排序，并给出下一阶段计划。`,
      progress: `研发进展：${notes}\n项目目标：${goal}\n请帮我做一次进度复盘，整理已完成、未完成、风险、阻塞、依赖和下一步行动。`,
      solution: `研发需求/技术问题：${goal}\n已有信息：${notes}\n请帮我整理技术方案，包含方案对比、推荐选型、接口/模块设计、风险和验证方式。`,
      docs: `项目文档或知识背景：${notes}\n当前问题：${goal}\n请基于这些信息进行文档沉淀和智能问答，输出结论、依据、待确认点和可复用知识条目。`,
    };
    onPrompt(templates[kind]);
  }

  async function handleCreateInterview(event: FormEvent) {
    event.preventDefault();
    if (!company.trim() || !role.trim() || !interviewAt) return;
    setSaving(true);
    setError(null);
    try {
      const created = await createInterview({
        company: company.trim(),
        role: role.trim(),
        interview_at: interviewAt,
        interview_type: interviewType,
        notes: interviewNotes.trim(),
      });
      onInterviewsChange([created, ...interviews]);
      setCompany("");
      setRole("");
      setInterviewAt("");
      setInterviewNotes("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function markCompleted(item: InterviewItem) {
    const updated = await updateInterviewStatus(item.id, "completed", item.notes);
    onInterviewsChange(interviews.map((current) => (current.id === item.id ? updated : current)));
  }

  async function removeInterview(id: string) {
    await deleteInterview(id);
    onInterviewsChange(interviews.filter((item) => item.id !== id));
  }

  return (
    <aside className="growth-panel">
      <section className="growth-section">
        <div className="growth-heading">
          <Wand2 size={16} />
          <strong>研发助手</strong>
        </div>
        <textarea
          value={projectGoal}
          disabled={disabled}
          placeholder="研发目标、技术问题或知识库问题"
          onChange={(event) => setProjectGoal(event.target.value)}
        />
        <textarea
          value={projectNotes}
          disabled={disabled}
          placeholder="需求背景、进度、技术栈、接口信息或文档摘要"
          onChange={(event) => setProjectNotes(event.target.value)}
        />
        <div className="growth-actions">
          <button type="button" disabled={disabled} onClick={() => sendTemplate("tasks")}>
            <ClipboardList size={14} /> 任务拆解
          </button>
          <button type="button" disabled={disabled} onClick={() => sendTemplate("progress")}>
            <CheckCircle2 size={14} /> 进度复盘
          </button>
          <button type="button" disabled={disabled} onClick={() => sendTemplate("solution")}>
            <FileText size={14} /> 技术方案
          </button>
          <button type="button" disabled={disabled} onClick={() => sendTemplate("docs")}>
            <Wand2 size={14} /> 文档问答
          </button>
        </div>
      </section>

      <section className="growth-section">
        <div className="growth-heading">
          <CalendarClock size={16} />
          <strong>项目节点</strong>
        </div>
        {nextInterview && (
          <button
            className="next-interview"
            type="button"
            disabled={disabled}
            onClick={() => onPrompt(buildReminderText(nextInterview))}
          >
            <span>{nextInterview.company}</span>
            <small>{formatDateTime(nextInterview.interview_at)} · 生成推进清单</small>
          </button>
        )}
        <form className="interview-form" onSubmit={handleCreateInterview}>
          <input value={company} disabled={saving} placeholder="项目/模块" onChange={(event) => setCompany(event.target.value)} />
          <input value={role} disabled={saving} placeholder="节点目标" onChange={(event) => setRole(event.target.value)} />
          <input value={interviewAt} disabled={saving} type="datetime-local" onChange={(event) => setInterviewAt(event.target.value)} />
          <select value={interviewType} disabled={saving} onChange={(event) => setInterviewType(event.target.value as InterviewType)}>
            <option value="online">线上同步</option>
            <option value="onsite">现场评审</option>
            <option value="phone">语音沟通</option>
            <option value="other">其他协作</option>
          </select>
          <textarea value={interviewNotes} disabled={saving} placeholder="需求、风险、负责人、依赖或交付物" onChange={(event) => setInterviewNotes(event.target.value)} />
          {error && <p className="growth-error">{error}</p>}
          <button type="submit" disabled={saving || !company.trim() || !role.trim() || !interviewAt}>保存节点</button>
        </form>
        <div className="interview-list">
          {interviews.slice(0, 4).map((item) => (
            <article className="interview-item" key={item.id}>
              <div>
                <strong>{item.company}</strong>
                <span>{item.role} · {formatDateTime(item.interview_at)}</span>
              </div>
              <button type="button" title="标记完成" onClick={() => void markCompleted(item)}>
                <CheckCircle2 size={14} />
              </button>
              <button type="button" title="删除" onClick={() => void removeInterview(item.id)}>
                <Trash2 size={14} />
              </button>
            </article>
          ))}
        </div>
      </section>
    </aside>
  );
}

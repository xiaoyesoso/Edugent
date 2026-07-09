import { useState, useRef, useEffect } from "react";
import type { KeyboardEvent } from "react";
import { apiStream } from "@/api/client";
import { Markdown } from "@/components/Markdown";

type Role = "student" | "teacher";
type Scenario = "self_study" | "teacher_prep";

interface Message {
  role: "user" | "agent";
  content: string;
  steps?: { step: string; content: string }[];
  traceId?: string;
  loading?: boolean;
}

const STEP_LABELS: Record<string, string> = {
  restate: "题目重述",
  thinking: "解题思路",
  steps: "详细步骤",
  answer: "最终答案",
  review: "知识点回顾",
};

interface Capability {
  id: string;
  icon: string;
  title: string;
  desc: string;
  prompt: string;
}

interface CapabilityGroup {
  label: string;
  scenario: Scenario;
  capabilities: Capability[];
}

const CAPABILITY_GROUPS: Record<Role, CapabilityGroup> = {
  student: {
    label: "学生自学",
    scenario: "self_study",
    capabilities: [
      {
        id: "explain",
        icon: "📚",
        title: "知识讲解",
        desc: "讲解概念、定理、公式",
        prompt: "请调用 knowledge_query 工具查询「一元二次方程」的知识点，然后基于查询结果帮我讲解定义和求解方法，并用 LaTeX 写出公式。",
      },
      {
        id: "diagnose",
        icon: "🔍",
        title: "学习诊断",
        desc: "分析薄弱点，定位知识漏洞",
        prompt: "请对我进行初中数学学习诊断，找出我可能的薄弱知识点并给出建议。",
      },
      {
        id: "recommend",
        icon: "📝",
        title: "智能推题",
        desc: "基于知识点推荐分层练习",
        prompt: "请调用 question_bank_search 工具查询关于「二次函数」的中等难度题目，推荐其中 3 道并说明推荐理由。",
      },
      {
        id: "tutor",
        icon: "💡",
        title: "逐步讲题",
        desc: "讲解错题，引导式提问",
        prompt: "请调用 question_bank_search 工具查询与「解方程 2x + 5 = 13」相关的题目，然后逐步讲解这道题，引导我思考。",
      },
      {
        id: "visualize",
        icon: "📊",
        title: "教学可视化",
        desc: "函数图像、几何图形、统计图表",
        prompt: "请调用 python_execute 工具计算 y = x² - 4x + 3 的顶点、与 x 轴交点，并用 matplotlib 画出函数图像（保存为 base64 或输出坐标描述）。",
      },
      {
        id: "similar",
        icon: "🧩",
        title: "相似题练习",
        desc: "举一反三，巩固同类问题",
        prompt: "请调用 question_bank_search 工具查询「鸡兔同笼」或类似应用题，然后出一道相似练习题并给出解答。",
      },
    ],
  },
  teacher: {
    label: "教师备课",
    scenario: "teacher_prep",
    capabilities: [
      {
        id: "keypoints",
        icon: "🎯",
        title: "提取教学重难点",
        desc: "分析课时目标与重难点",
        prompt: "请调用 knowledge_query 工具查询「一元二次方程」知识点，再结合 lesson_keypoints 相关信息，分析这一课时的教学目标、重点和难点。",
      },
      {
        id: "illustration",
        icon: "🖼️",
        title: "教材配图建议",
        desc: "为知识点推荐配图方向",
        prompt: "请调用 knowledge_query 工具查询「二次函数」知识点，然后推荐 2~3 种课堂配图或可视化方式，必要时可调用 python_execute 生成示例图像。",
      },
      {
        id: "question_struct",
        icon: "📐",
        title: "题目结构化",
        desc: "拆解题目知识点与难度",
        prompt: "请调用 knowledge_query 和 question_bank_search 工具，对「解方程 2x + 5 = 13」进行结构化拆解，列出知识点、难度、易错点。",
      },
      {
        id: "class_profile",
        icon: "👥",
        title: "班级画像分析",
        desc: "基于学情数据生成班级画像",
        prompt: "请调用 class_profile_query 工具查询 class_001 的班级画像，再结合假设的测验数据给出教学建议。",
      },
      {
        id: "differentiated",
        icon: "🎚️",
        title: "分层练习设计",
        desc: "为不同水平学生设计练习",
        prompt: "请调用 question_bank_search 工具分别查询「一元二次方程」基础、中等、提高三个难度的题目，每难度选 2 道组成分层练习。",
      },
      {
        id: "resource",
        icon: "📂",
        title: "备课资源推荐",
        desc: "推荐教案、课件、例题资源",
        prompt: "请调用 knowledge_query 和 question_bank_search 工具，推荐适合「一元二次方程」教学的导入例题、课堂练习和课后作业。",
      },
    ],
  },
};

const HOT_QUESTIONS: Record<Role, string[]> = {
  student: [
    "二次函数图像性质",
    "推荐一元二次方程练习题",
    "解方程 2x + 5 = 13",
  ],
  teacher: [
    "一元二次方程重难点",
    "设计二次函数分层练习",
    "班级方程测验学情分析",
  ],
};

export default function Chat() {
  const [role, setRole] = useState<Role>("student");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const scenario = CAPABILITY_GROUPS[role].scenario;
  const capabilities = CAPABILITY_GROUPS[role].capabilities;

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // 组件卸载时取消正在进行的请求
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, []);

  // 输入框高度自适应
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  function applyPrompt(prompt: string) {
    setInput(prompt);
    if (textareaRef.current) {
      textareaRef.current.focus();
      // 让输入框高度自适应
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
    }
  }

  async function handleSend() {
    const userMsg = input.trim();
    if (!userMsg || sending) return;
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    setSending(true);

    // 取消上一个可能未完成的请求
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    // 添加用户消息 + Agent 占位消息
    setMessages(prev => [...prev,
      { role: "user", content: userMsg },
      { role: "agent", content: "", steps: [], loading: true },
    ]);

    try {
      const result = await apiStream(
        "/api/v1/agent/invoke/stream",
        { task: userMsg, scenario },
        (data) => {
          setMessages(prev => {
            const updated = [...prev];
            const lastIndex = updated.length - 1;
            const last = updated[lastIndex];
            if (last.role !== "agent") return prev;
            const updatedLast = { ...last };
            if (data.type === "delta" && typeof data.content === "string") {
              // 真实 Agent 流式 token：累加到主内容
              updatedLast.content = (updatedLast.content || "") + data.content;
            } else if (data.step && data.content) {
              // fake 模式等阶梯式输出：追加到步骤列表
              updatedLast.steps = [...(last.steps || []), { step: data.step, content: data.content }];
              if (data.step === "answer") {
                updatedLast.content = data.content;
              }
            }
            if (data.trace_id) {
              updatedLast.traceId = data.trace_id;
            }
            if (data.type === "done") {
              updatedLast.loading = false;
            }
            updated[lastIndex] = updatedLast;
            return updated;
          });
        },
        controller.signal,
      );

      // 如果流被浏览器/代理标记为 abort，但数据已到达，不显示错误
      if (result.aborted && !result.received) {
        throw new Error("stream aborted before receiving data");
      }

      // 标记完成
      setMessages(prev => {
        const updated = [...prev];
        const lastIndex = updated.length - 1;
        const last = updated[lastIndex];
        if (last.role === "agent") {
          const updatedLast = { ...last };
          updatedLast.loading = false;
          // 如果没有 answer 段，用所有步骤内容拼接作为 content
          if (!updatedLast.content && updatedLast.steps) {
            updatedLast.content = updatedLast.steps.map(s => s.content).join("\n\n");
          }
          updated[lastIndex] = updatedLast;
        }
        return updated;
      });
    } catch {
      setMessages(prev => {
        const updated = [...prev];
        const lastIndex = updated.length - 1;
        const last = updated[lastIndex];
        if (last.role === "agent") {
          const updatedLast = { ...last };
          updatedLast.loading = false;
          if (!updatedLast.content) {
            updatedLast.content = "抱歉，连接中断，请重试。";
          }
          updated[lastIndex] = updatedLast;
        }
        return updated;
      });
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setSending(false);
    }
  }

  function handleKeyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  }

  return (
    <div className="flex h-[calc(100vh-57px)] flex-col bg-gray-50">
      {/* 角色切换 */}
      <div className="border-b border-gray-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center gap-2 px-4 py-2">
          <span className="text-xs text-gray-400">当前角色：</span>
          {(["student", "teacher"] as Role[]).map((r) => (
            <button
              key={r}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                role === r
                  ? "bg-indigo-600 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
              onClick={() => {
                setRole(r);
                setInput("");
                if (textareaRef.current) textareaRef.current.style.height = "auto";
              }}
            >
              {r === "student" ? "🎒 学生" : "👩‍🏫 教师"}
            </button>
          ))}
        </div>
      </div>

      {/* 消息列表 */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        <div className="mx-auto min-h-full max-w-3xl px-4 py-6">
          {messages.length === 0 ? (
            <div className="flex min-h-[60vh] flex-col items-center justify-center py-8 text-center text-gray-500">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-600 text-3xl text-white shadow-lg">
                {role === "student" ? "🎒" : "👩‍🏫"}
              </div>
              <h1 className="mb-2 text-xl font-semibold text-gray-900">
                {role === "student" ? "DeepAgents 学习助手" : "DeepAgents 备课助手"}
              </h1>
              <p className="mb-8 text-sm">
                {role === "student"
                  ? "选择下面的学习场景，或直接输入你的问题"
                  : "选择下面的备课场景，或直接输入备课需求"}
              </p>

              {/* 能力卡片 */}
              <div className="grid w-full max-w-2xl grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {capabilities.map((cap) => (
                  <button
                    key={cap.id}
                    className="flex flex-col items-start rounded-xl border border-gray-200 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50 hover:shadow-md"
                    onClick={() => applyPrompt(cap.prompt)}
                  >
                    <span className="mb-2 text-2xl">{cap.icon}</span>
                    <span className="mb-1 text-sm font-semibold text-gray-900">{cap.title}</span>
                    <span className="text-xs leading-relaxed text-gray-500">{cap.desc}</span>
                  </button>
                ))}
              </div>

              {/* 底部示例 */}
              <div className="mt-8 flex flex-wrap items-center justify-center gap-2">
                <span className="text-xs text-gray-400">热门问题：</span>
                {HOT_QUESTIONS[role].map((q, i) => (
                  <button
                    key={i}
                    className="rounded-full border border-gray-200 bg-white px-3 py-1 text-xs text-gray-600 transition hover:border-indigo-300 hover:text-indigo-600"
                    onClick={() => applyPrompt(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-5">
              {messages.map((msg, i) => (
                <div
                  key={i}
                  className={`flex items-end gap-3 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
                >
                  {/* 头像 */}
                  <div className={`flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full text-sm ${
                    msg.role === "user"
                      ? "bg-indigo-600 text-white"
                      : "bg-white text-lg shadow-sm"
                  }`}>
                    {msg.role === "user" ? "我" : "🤖"}
                  </div>

                  {/* 气泡 */}
                  <div className={`max-w-[80%] rounded-2xl px-4 py-3 shadow-sm ${
                    msg.role === "user"
                      ? "bg-indigo-600 text-white"
                      : "bg-white text-gray-800"
                  }`}>
                    {msg.role === "user" ? (
                      <p className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</p>
                    ) : (
                      <div className="space-y-2">
                        {/* Planning 步骤（可折叠，仅 fake 模式有内容时显示） */}
                        {msg.steps && msg.steps.length > 0 && (
                          <details className="rounded-lg bg-gray-50 p-2.5">
                            <summary className="cursor-pointer text-xs font-medium text-gray-500">
                              Agent 思考过程（{msg.steps.length} 步）
                            </summary>
                            <div className="mt-2 space-y-1.5">
                              {msg.steps.map((s, j) => (
                                <div key={j} className="text-xs">
                                  <span className="font-medium text-indigo-600">{STEP_LABELS[s.step] || s.step}：</span>
                                  <span className="text-gray-600">{s.content}</span>
                                </div>
                              ))}
                            </div>
                          </details>
                        )}

                        {/* 主内容 */}
                        {msg.content && (
                          <div className={msg.loading ? "text-gray-800" : "text-gray-800"}>
                            <Markdown text={msg.content} />
                          </div>
                        )}

                        {/* Loading 指示器 */}
                        {msg.loading && (
                          <div className="flex items-center gap-1 pt-1">
                            <span className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-400 [animation-delay:0s]" />
                            <span className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-400 [animation-delay:0.2s]" />
                            <span className="h-2 w-2 animate-pulse-dot rounded-full bg-indigo-400 [animation-delay:0.4s]" />
                          </div>
                        )}

                        {/* 底部信息 */}
                        {!msg.loading && (
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-gray-100 pt-2 text-[11px] text-gray-400">
                            <span>本内容由 AI 生成，仅供参考</span>
                            {msg.traceId && (
                              <span className="font-mono">trace: {msg.traceId.slice(0, 8)}</span>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 输入区 */}
      <div className="border-t border-gray-200 bg-white">
        <div className="mx-auto max-w-3xl px-4 py-4">
          {/* 快捷能力条（对话中显示） */}
          {messages.length > 0 && (
            <div className="mb-2 flex flex-wrap gap-2">
              {capabilities.map((cap) => (
                <button
                  key={cap.id}
                  className="flex items-center gap-1 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 text-xs text-gray-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                  onClick={() => applyPrompt(cap.prompt)}
                  disabled={sending}
                >
                  <span>{cap.icon}</span>
                  <span>{cap.title}</span>
                </button>
              ))}
            </div>
          )}

          <div className="flex items-end gap-2 rounded-2xl border border-gray-200 bg-gray-50 p-2 shadow-sm focus-within:border-indigo-300 focus-within:bg-white focus-within:ring-2 focus-within:ring-indigo-100">
            <textarea
              ref={textareaRef}
              className="max-h-40 flex-1 resize-none bg-transparent px-3 py-2 text-sm leading-relaxed text-gray-800 placeholder:text-gray-400 focus:outline-none"
              rows={1}
              placeholder="输入你的问题，Shift + Enter 换行..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={sending}
            />
            {sending ? (
              <button
                className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-rose-500 text-white transition hover:bg-rose-600"
                onClick={() => {
                  abortRef.current?.abort();
                }}
                aria-label="停止生成"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="currentColor" stroke="none">
                  <rect x="6" y="6" width="12" height="12" rx="2" />
                </svg>
              </button>
            ) : (
              <button
                className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:opacity-50"
                onClick={() => void handleSend()}
                disabled={!input.trim()}
                aria-label="发送"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="22" y1="2" x2="11" y2="13" />
                  <polygon points="22 2 15 22 11 13 2 9 22 2" />
                </svg>
              </button>
            )}
          </div>
          <p className="mt-2 text-center text-[11px] text-gray-400">
            AI 输出可能存在错误，请结合教材核对重要知识点
          </p>
        </div>
      </div>
    </div>
  );
}

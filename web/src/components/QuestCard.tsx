import { useEffect, useState } from "react";
import { apiFetch } from "@/api/client";
import { AgentPod } from "./AgentPod";

export interface QuestTask {
  id: string;
  title: string;
  description: string;
  action: string;
  default_prompt: string;
}

export interface QuestData {
  knowledge_point: string;
  subject: string;
  grade: string;
  goals: string[];
  tasks: QuestTask[];
  rewards: string[];
  agent_hint: string;
}

interface QuestCardProps {
  knowledgePoint: string;
  onClose: () => void;
  onComplete?: (rewards: string[]) => void;
}

export function QuestCard({ knowledgePoint, onClose, onComplete }: QuestCardProps) {
  const [quest, setQuest] = useState<QuestData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeTask, setActiveTask] = useState<string | null>(null);
  const [podOpen, setPodOpen] = useState(false);
  const [completedTasks, setCompletedTasks] = useState<Set<string>>(new Set());

  useEffect(() => {
    setLoading(true);
    setError("");
    apiFetch<QuestData>(`/api/v1/agent/quest/${encodeURIComponent(knowledgePoint)}`)
      .then((data) => {
        setQuest(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "加载失败");
        setLoading(false);
      });
  }, [knowledgePoint]);

  const startTask = (task: QuestTask) => {
    setActiveTask(task.id);
    setPodOpen(true);
  };

  const markTaskDone = (taskId: string) => {
    setCompletedTasks((prev) => {
      const next = new Set(prev);
      next.add(taskId);
      return next;
    });
  };

  const allDone = quest && quest.tasks.length > 0 && quest.tasks.every((t) => completedTasks.has(t.id));

  return (
    <>
      <div className="fixed inset-0 z-40 bg-black/30" onClick={onClose} />
      <div className="fixed right-0 top-0 z-50 h-full w-full max-w-md transform overflow-y-auto bg-white shadow-2xl transition-transform">
        <div className="p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-xl font-bold text-gray-900">{knowledgePoint}</h2>
              <p className="text-xs text-gray-500">{quest?.subject} · {quest?.grade}</p>
            </div>
            <button
              className="text-2xl leading-none text-gray-400 hover:text-gray-600"
              onClick={onClose}
              aria-label="关闭"
            >
              ×
            </button>
          </div>

          {loading && <div className="py-10 text-center text-gray-400">加载任务卡...</div>}
          {error && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-600">{error}</div>}

          {!loading && !error && quest && (
            <>
              {/* Agent 伙伴提示 */}
              <div className="mb-5 flex gap-3 rounded-2xl bg-indigo-50 p-4">
                <div className="text-3xl">🤖</div>
                <div>
                  <div className="text-sm font-semibold text-indigo-900">AI 学伴</div>
                  <div className="text-sm text-indigo-700">{quest.agent_hint}</div>
                  <button
                    className="mt-2 rounded-full bg-indigo-600 px-3 py-1 text-xs font-medium text-white transition hover:bg-indigo-700"
                    onClick={() => setPodOpen(true)}
                  >
                    求助 Agent
                  </button>
                </div>
              </div>

              {/* 学习目标 */}
              <div className="mb-5">
                <h3 className="mb-2 text-sm font-bold text-gray-700">🎯 学习目标</h3>
                <ul className="space-y-2">
                  {quest.goals.map((goal, i) => (
                    <li key={i} className="flex items-start gap-2 rounded-xl bg-gray-50 p-2 text-sm text-gray-700">
                      <span className="text-indigo-500">☑</span>
                      {goal}
                    </li>
                  ))}
                </ul>
              </div>

              {/* 任务列表 */}
              <div className="mb-5">
                <h3 className="mb-2 text-sm font-bold text-gray-700">📋 任务列表</h3>
                <div className="space-y-2">
                  {quest.tasks.map((task, idx) => {
                    const done = completedTasks.has(task.id);
                    const isActive = activeTask === task.id;
                    return (
                      <div
                        key={task.id}
                        className={`rounded-xl border p-3 transition ${
                          done
                            ? "border-green-200 bg-green-50"
                            : isActive
                            ? "border-indigo-300 bg-indigo-50"
                            : "border-gray-200 bg-white"
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <div className="text-sm font-semibold text-gray-900">
                            <span className="mr-1 text-gray-400">{idx + 1}.</span>
                            {done && <span className="mr-1 text-green-500">✓</span>}
                            {task.title}
                          </div>
                          {!done && (
                            <button
                              className="rounded-full bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white transition hover:bg-indigo-700"
                              onClick={() => startTask(task)}
                            >
                              开始
                            </button>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-gray-500">{task.description}</p>
                        {isActive && podOpen && (
                          <div className="mt-3 h-80">
                            <AgentPod
                              initialPrompt={task.default_prompt}
                              placeholder={`关于 ${quest.knowledge_point} 的问题...`}
                              onSend={() => markTaskDone(task.id)}
                            />
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 奖励 */}
              <div className="mb-5 rounded-2xl bg-gradient-to-r from-yellow-50 to-orange-50 p-4">
                <h3 className="mb-2 text-sm font-bold text-yellow-800">🏆 完成奖励</h3>
                <div className="flex flex-wrap gap-2">
                  {quest.rewards.map((reward, i) => (
                    <span key={i} className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-yellow-700 shadow-sm">
                      {reward}
                    </span>
                  ))}
                </div>
              </div>

              {/* 完成按钮 */}
              {allDone ? (
                <button
                  className="w-full rounded-xl bg-green-600 py-2.5 text-sm font-bold text-white transition hover:bg-green-700"
                  onClick={() => {
                    onComplete?.(quest.rewards);
                    onClose();
                  }}
                >
                  🎉 本关完成，领取奖励！
                </button>
              ) : (
                <div className="rounded-xl bg-gray-100 py-2.5 text-center text-sm text-gray-500">
                  完成全部任务即可领取奖励
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}

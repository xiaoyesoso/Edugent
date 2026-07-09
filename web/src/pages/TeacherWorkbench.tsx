import { useState } from "react";
import { useAuth } from "@/hooks/useAuth";
import { AgentPod } from "@/components/AgentPod";

const QUICK_ACTIONS = [
  { id: "keypoints", title: "提取重难点", icon: "🎯", prompt: "请调用 knowledge_query 工具查询「一元二次方程」知识点，并分析这一课时的教学目标、重点和难点。" },
  { id: "questions", title: "分层练习", icon: "📐", prompt: "请调用 question_bank_search 工具分别查询「一元二次方程」基础、中等、提高三个难度的题目，每难度选 2 道。" },
  { id: "class", title: "班级画像", icon: "👥", prompt: "请调用 class_profile_query 工具查询 class_001 的班级画像，并给出教学建议。" },
  { id: "visual", title: "配图建议", icon: "🖼️", prompt: "请调用 knowledge_query 工具查询「二次函数」知识点，然后推荐 2~3 种课堂配图或可视化方式。" },
];

export default function TeacherWorkbench() {
  const { user, logout } = useAuth();
  const [activePrompt, setActivePrompt] = useState<string>("");

  return (
    <div className="min-h-[calc(100vh-57px)] bg-gray-50 p-4 md:p-6">
      <div className="mx-auto max-w-5xl">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">👩‍🏫 教师备课工作台</h1>
            <p className="text-sm text-gray-500">欢迎，{user?.username}！让 Agent 帮你高效备课。</p>
          </div>
          <button
            className="rounded-xl border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-600 transition hover:bg-gray-50"
            onClick={logout}
          >
            退出登录
          </button>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* 左侧快捷入口 */}
          <div className="space-y-4 lg:col-span-1">
            <h2 className="text-sm font-bold text-gray-700">备课快捷入口</h2>
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
              {QUICK_ACTIONS.map((action) => (
                <button
                  key={action.id}
                  className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50"
                  onClick={() => setActivePrompt(action.prompt)}
                >
                  <span className="text-2xl">{action.icon}</span>
                  <span className="font-medium text-gray-800">{action.title}</span>
                </button>
              ))}
            </div>

            <div className="rounded-2xl border border-indigo-100 bg-indigo-50 p-4">
              <h3 className="mb-2 text-sm font-semibold text-indigo-900">今日班级概览</h3>
              <div className="space-y-2 text-sm text-indigo-700">
                <div className="flex justify-between"><span>班级平均分</span><span className="font-bold">72.5</span></div>
                <div className="flex justify-between"><span>薄弱知识点</span><span className="font-bold">一元二次方程</span></div>
                <div className="flex justify-between"><span>共性错误</span><span className="font-bold">配方符号</span></div>
              </div>
            </div>
          </div>

          {/* 右侧 Agent 助手 */}
          <div className="lg:col-span-2">
            <div className="h-[600px] rounded-2xl border border-gray-200 bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-sm font-bold text-gray-700">🤖 AI 备课助手</h2>
              <div className="h-[calc(100%-2rem)]">
                <AgentPod
                  initialPrompt={activePrompt || undefined}
                  placeholder="输入备课需求，例如：帮我设计一元二次方程的导入例题"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

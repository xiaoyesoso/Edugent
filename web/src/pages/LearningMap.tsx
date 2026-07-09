import { useState } from "react";
import { AchievementBar } from "@/components/AchievementBar";
import { QuestCard } from "@/components/QuestCard";
import { useLocalProgress } from "@/hooks/useLocalProgress";

interface MapNode {
  id: string;
  x: number;
  y: number;
  icon: string;
  stars: number;
}

const NODES: MapNode[] = [
  { id: "一元一次方程", x: 20, y: 75, icon: "🧮", stars: 1 },
  { id: "一元二次方程", x: 50, y: 50, icon: "📐", stars: 2 },
  { id: "二次函数", x: 80, y: 25, icon: "📈", stars: 3 },
];

export default function LearningMap() {
  const { progress, completeNode, loaded } = useLocalProgress();
  const [selectedNode, setSelectedNode] = useState<string | null>(null);

  if (!loaded) return null;

  const statusOf = (id: string) => progress.nodes[id] || "locked";

  return (
    <div className="relative min-h-[calc(100vh-57px)] overflow-hidden bg-gradient-to-b from-sky-100 via-blue-50 to-indigo-100">
      {/* 顶部状态栏 */}
      <div className="absolute left-0 right-0 top-0 z-10 flex items-center justify-between px-4 py-3">
        <div className="rounded-2xl bg-white/80 px-4 py-2 text-sm font-semibold text-indigo-900 shadow-sm backdrop-blur">
          🗺️ 数学冒险岛
        </div>
        <AchievementBar progress={progress} />
      </div>

      {/* 标题 */}
      <div className="pointer-events-none absolute left-0 right-0 top-20 text-center">
        <h1 className="text-2xl font-bold text-indigo-900">开启你的数学冒险</h1>
        <p className="text-sm text-indigo-700">点击发光的关卡，和 AI 学伴一起闯关</p>
      </div>

      {/* 地图 SVG 路径 */}
      <svg className="absolute inset-0 h-full w-full" preserveAspectRatio="none">
        <path
          d="M 20 75 Q 35 62 50 50 T 80 25"
          fill="none"
          stroke="#fbbf24"
          strokeWidth="6"
          strokeDasharray="12 8"
          strokeLinecap="round"
        />
      </svg>

      {/* 岛屿/节点 */}
      {NODES.map((node) => {
        const status = statusOf(node.id);
        const unlocked = status !== "locked";
        return (
          <button
            key={node.id}
            className="absolute transform -translate-x-1/2 -translate-y-1/2 transition hover:scale-110 focus:outline-none"
            style={{ left: `${node.x}%`, top: `${node.y}%` }}
            onClick={() => unlocked && setSelectedNode(node.id)}
            disabled={!unlocked}
          >
            <div
              className={`flex h-20 w-20 flex-col items-center justify-center rounded-full border-4 shadow-lg ${
                status === "completed"
                  ? "border-yellow-400 bg-yellow-100"
                  : status === "in_progress"
                  ? "border-indigo-400 bg-white ring-4 ring-indigo-200"
                  : unlocked
                  ? "border-green-400 bg-white"
                  : "border-gray-300 bg-gray-200"
              }`}
            >
              <span className="text-2xl">{status === "completed" ? "⭐" : unlocked ? node.icon : "🔒"}</span>
              <span className="mt-0.5 text-[10px] font-bold text-gray-700">{node.id}</span>
            </div>
            <div className="mt-1 flex justify-center gap-0.5">
              {Array.from({ length: node.stars }).map((_, i) => (
                <span key={i} className={`text-xs ${status === "completed" ? "text-yellow-500" : "text-gray-300"}`}>
                  ★
                </span>
              ))}
            </div>
            {status === "in_progress" && (
              <div className="absolute -right-2 -top-2 text-2xl animate-bounce">🤖</div>
            )}
          </button>
        );
      })}

      {/* 任务卡抽屉 */}
      {selectedNode && (
        <QuestCard
          knowledgePoint={selectedNode}
          onClose={() => setSelectedNode(null)}
          onComplete={(rewards) => completeNode(selectedNode, rewards)}
        />
      )}
    </div>
  );
}

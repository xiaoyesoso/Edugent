import { useState } from "react";
import type { ProgressState } from "@/hooks/useLocalProgress";
import { BadgeWall } from "./BadgeWall";

interface AchievementBarProps {
  progress: ProgressState;
}

const BADGE_DEFINITIONS = [
  { id: "新手报到", icon: "🌱", desc: "首次进入 DeepAgents" },
  { id: "首关通关", icon: "🥇", desc: "完成第一个知识点关卡" },
  { id: "连续 3 天学习", icon: "🔥", desc: "连续学习 3 天" },
  { id: "错题攻克", icon: "🛡️", desc: "在 Agent 帮助下弄懂一道错题" },
  { id: "推题全对", icon: "💯", desc: "一次练习全部答对" },
  { id: "函数绘图大师", icon: "📈", desc: "用 Python 工具画出函数图像" },
  { id: "方程小能手", icon: "🧮", desc: "完成一元一次方程关卡" },
  { id: "二次方程通关者", icon: "🏆", desc: "完成一元二次方程关卡" },
];

export function AchievementBar({ progress }: AchievementBarProps) {
  const [showWall, setShowWall] = useState(false);

  return (
    <>
      <div className="flex items-center gap-4 rounded-2xl border border-indigo-100 bg-gradient-to-r from-indigo-50 to-purple-50 px-4 py-2 shadow-sm">
        <div className="flex items-center gap-1.5">
          <span className="text-lg">⚡</span>
          <span className="text-sm font-bold text-indigo-700">{progress.energy}</span>
        </div>
        <div className="h-4 w-px bg-indigo-200" />
        <div className="flex items-center gap-1.5">
          <span className="text-lg">🏅</span>
          <span className="text-sm font-bold text-purple-700">{progress.level}</span>
        </div>
        <div className="h-4 w-px bg-indigo-200" />
        <div className="flex items-center gap-1.5">
          <span className="text-lg">🔥</span>
          <span className="text-sm font-bold text-orange-600">{progress.streak} 天</span>
        </div>
        <div className="h-4 w-px bg-indigo-200" />
        <button
          className="flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-medium text-indigo-600 shadow-sm transition hover:bg-indigo-100"
          onClick={() => setShowWall(true)}
        >
          <span>🏆</span>
          <span>徽章 {progress.badges.length}/{BADGE_DEFINITIONS.length}</span>
        </button>
      </div>
      {showWall && (
        <BadgeWall
          badges={progress.badges}
          definitions={BADGE_DEFINITIONS}
          onClose={() => setShowWall(false)}
        />
      )}
    </>
  );
}

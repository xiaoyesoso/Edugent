import { useEffect, useState } from "react";

export type NodeStatus = "locked" | "unlocked" | "in_progress" | "completed";

export interface ProgressState {
  nodes: Record<string, NodeStatus>;
  energy: number;
  level: string;
  streak: number;
  badges: string[];
}

const STORAGE_KEY = "deepagents_progress";

const DEFAULT_PROGRESS: ProgressState = {
  nodes: {
    "一元一次方程": "unlocked",
    "一元二次方程": "locked",
    "二次函数": "locked",
  },
  energy: 120,
  level: "学童 Lv.2",
  streak: 3,
  badges: ["新手报到"],
};

export function useLocalProgress() {
  const [progress, setProgress] = useState<ProgressState>(DEFAULT_PROGRESS);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      try {
        const parsed = JSON.parse(raw) as ProgressState;
        setProgress({ ...DEFAULT_PROGRESS, ...parsed });
      } catch {}
    }
    setLoaded(true);
  }, []);

  useEffect(() => {
    if (loaded) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(progress));
    }
  }, [progress, loaded]);

  const completeNode = (nodeId: string, rewards?: string[]) => {
    setProgress((prev) => {
      const nodes: Record<string, NodeStatus> = { ...prev.nodes, [nodeId]: "completed" };
      const nodeIds = Object.keys(nodes);
      const idx = nodeIds.indexOf(nodeId);
      if (idx >= 0 && idx < nodeIds.length - 1) {
        const next = nodeIds[idx + 1];
        if (nodes[next] === "locked") {
          nodes[next] = "unlocked";
        }
      }
      const energyGain = rewards?.find((r) => r.includes("能量"))
        ? parseInt(rewards.find((r) => r.includes("能量"))!.match(/\d+/)?.[0] || "10", 10)
        : 10;
      const newBadges = [...prev.badges];
      rewards?.forEach((r) => {
        const m = r.match(/徽章[：:]\s*(.+)/);
        if (m && !newBadges.includes(m[1])) {
          newBadges.push(m[1]);
        }
      });
      return {
        ...prev,
        nodes,
        energy: prev.energy + energyGain,
        badges: newBadges,
      };
    });
  };

  const setNodeStatus = (nodeId: string, status: NodeStatus) => {
    setProgress((prev) => ({
      ...prev,
      nodes: { ...prev.nodes, [nodeId]: status },
    }));
  };

  return { progress, setProgress, completeNode, setNodeStatus, loaded };
}

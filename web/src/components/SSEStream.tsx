import { useState, useCallback, useEffect } from "react";
import { apiStream } from "@/api/client";

const STEP_LABELS: Record<string, string> = {
  restate: "题目重述",
  thinking: "解题思路",
  steps: "详细步骤",
  answer: "最终答案",
  review: "知识点回顾",
};

interface Segment {
  step: string;
  content: string;
}

export function SSEStream({ path, body }: { path: string; body: any }) {
  const [segments, setSegments] = useState<Segment[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = useCallback(async () => {
    setSegments([]);
    setLoading(true);
    setError(null);
    try {
      await apiStream(path, body, (data: any) => {
        setSegments((prev) => [...prev, { step: data.step, content: data.content }]);
      });
    } catch {
      setError("连接中断");
    }
    setLoading(false);
  }, [path, body]);

  useEffect(() => {
    void start();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="space-y-3">
      {segments.map((seg, i) => (
        <div key={i} className="rounded border border-gray-200 p-3">
          <div className="mb-1 text-xs font-medium text-blue-600">
            {STEP_LABELS[seg.step] ?? seg.step}
          </div>
          <div className="whitespace-pre-wrap text-sm">{seg.content}</div>
        </div>
      ))}
      {loading && <div className="text-sm text-gray-400">正在生成...</div>}
      {error && (
        <div className="text-sm text-red-500">
          {error}{" "}
          <button onClick={start} className="ml-2 underline">
            重新连接
          </button>
        </div>
      )}
    </div>
  );
}

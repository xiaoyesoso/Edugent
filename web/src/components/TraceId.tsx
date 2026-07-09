import { useState, useEffect } from "react";

export function TraceId({ traceId }: { traceId?: string }) {
  const [id, setId] = useState(traceId || "");
  useEffect(() => { if (traceId) setId(traceId); }, [traceId]);
  if (!id) return null;
  return (
    <div className="fixed bottom-2 right-2 text-xs text-gray-400 bg-white/80 px-2 py-1 rounded">
      Trace: {id.slice(0, 8)}
    </div>
  );
}

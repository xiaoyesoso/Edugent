import type { ReactNode } from "react";

interface AgentOutputProps {
  label?: string;
  children: ReactNode;
}

export function AgentOutput({ label = "Agent 输出", children }: AgentOutputProps) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
      <div className="mb-3 border-b border-gray-100 pb-2 text-sm font-semibold text-gray-700">
        {label}
      </div>
      <div>{children}</div>
    </div>
  );
}

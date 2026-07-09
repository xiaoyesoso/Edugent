import { useState, useRef, useEffect } from "react";
import type { KeyboardEvent } from "react";
import { apiStream } from "@/api/client";
import { Markdown } from "./Markdown";

interface Message {
  role: "user" | "agent";
  content: string;
  traceId?: string;
  loading?: boolean;
}

interface AgentPodProps {
  initialPrompt?: string;
  placeholder?: string;
  onSend?: (text: string) => void;
}

export function AgentPod({ initialPrompt, placeholder, onSend }: AgentPodProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (initialPrompt && messages.length === 0) {
      void sendMessage(initialPrompt);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialPrompt]);

  async function sendMessage(text: string) {
    if (!text.trim() || sending) return;
    setInput("");
    setSending(true);
    onSend?.(text);

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setMessages((prev) => [...prev, { role: "user", content: text }, { role: "agent", content: "", loading: true }]);

    try {
      const result = await apiStream(
        "/api/v1/agent/invoke/stream",
        { task: text, scenario: "self_study" },
        (data) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last.role !== "agent") return prev;
            const next = { ...last };
            if (data.type === "delta" && typeof data.content === "string") {
              next.content = (next.content || "") + data.content;
            } else if (data.step && data.content) {
              next.content = data.step === "answer" ? data.content : (next.content || "") + "\n\n" + data.content;
            }
            if (data.trace_id) next.traceId = data.trace_id;
            if (data.type === "done") next.loading = false;
            updated[updated.length - 1] = next;
            return updated;
          });
        },
        controller.signal,
      );

      if (result.aborted && !result.received) {
        throw new Error("stream aborted before receiving data");
      }

      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.role === "agent") {
          updated[updated.length - 1] = { ...last, loading: false };
        }
        return updated;
      });
    } catch {
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.role === "agent") {
          updated[updated.length - 1] = { ...last, loading: false, content: last.content || "抱歉，连接中断，请重试。" };
        }
        return updated;
      });
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setSending(false);
    }
  }

  function handleKeyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void sendMessage(input);
    }
  }

  return (
    <div className="flex h-full flex-col rounded-2xl border border-indigo-100 bg-white shadow-sm">
      <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-3">
        {messages.length === 0 && (
          <div className="py-8 text-center text-sm text-gray-400">
            <div className="mb-2 text-3xl">🤖</div>
            我是你的 AI 学伴，有问题随时问我！
          </div>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex items-end gap-2 ${msg.role === "user" ? "flex-row-reverse" : ""}`}
          >
            <div className={`flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full text-xs ${
              msg.role === "user" ? "bg-indigo-600 text-white" : "bg-indigo-50 text-lg"
            }`}>
              {msg.role === "user" ? "我" : "🤖"}
            </div>
            <div className={`max-w-[85%] rounded-xl px-3 py-2 text-sm ${
              msg.role === "user" ? "bg-indigo-600 text-white" : "bg-gray-50 text-gray-800"
            }`}>
              {msg.role === "user" ? (
                <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
              ) : (
                <>
                  {msg.content ? <Markdown text={msg.content} className="prose-xs" /> : null}
                  {msg.loading && (
                    <div className="mt-1 flex items-center gap-1">
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:0s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:0.15s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:0.3s]" />
                    </div>
                  )}
                  {msg.traceId && !msg.loading && (
                    <div className="mt-1 text-[10px] text-gray-400">trace: {msg.traceId.slice(0, 8)}</div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="border-t border-gray-100 p-2">
        <div className="flex items-end gap-2 rounded-xl border border-gray-200 bg-gray-50 p-1.5">
          <textarea
            ref={textareaRef}
            className="max-h-24 flex-1 resize-none bg-transparent px-2 py-1 text-sm leading-relaxed text-gray-800 placeholder:text-gray-400 focus:outline-none"
            rows={1}
            placeholder={placeholder || "问 Agent..."}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={sending}
          />
          {sending ? (
            <button
              className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-rose-500 text-white"
              onClick={() => abortRef.current?.abort()}
              aria-label="停止"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>
            </button>
          ) : (
            <button
              className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white disabled:opacity-50"
              onClick={() => void sendMessage(input)}
              disabled={!input.trim()}
              aria-label="发送"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="22" y1="2" x2="11" y2="13" /><polygon points="22 2 15 22 11 13 2 9 22 2" /></svg>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

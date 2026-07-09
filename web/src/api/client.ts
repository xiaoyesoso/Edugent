// 类型化 API client，所有请求注入 X-Trace-Id 和 Authorization Token
const BACKEND_URL = ""; // 同源，走 Vite proxy
const TOKEN_KEY = "deepagents_token";

function getTraceId(): string {
  return crypto.randomUUID();
}

function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-Trace-Id": getTraceId(),
  };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

function handleUnauthorized(response: Response): void {
  if (response.status === 401) {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem("deepagents_user");
    if (typeof window !== "undefined" && window.location.pathname !== "/login") {
      window.location.href = "/login";
    }
  }
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BACKEND_URL}${path}`, {
    ...options,
    headers: {
      ...getAuthHeaders(),
      ...(options.headers as Record<string, string> | undefined),
    },
  });
  handleUnauthorized(response);
  if (!response.ok) {
    throw new Error(`API ${path} failed: ${response.status}`);
  }
  return response.json();
}

export interface StreamResult {
  /** 是否至少成功消费了一个 SSE 事件 */
  received: boolean;
  /** 是否因 AbortSignal 被取消 */
  aborted: boolean;
}

export async function apiStream(
  path: string,
  body: any,
  onChunk: (data: any) => void,
  signal?: AbortSignal,
): Promise<StreamResult> {
  let received = false;

  try {
    const response = await fetch(`${BACKEND_URL}${path}`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify(body),
      signal,
    });

    handleUnauthorized(response);

    if (!response.ok) {
      throw new Error(`Stream ${path} failed: ${response.status}`);
    }

    const reader = response.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              received = true;
              onChunk(data);
            } catch {}
          }
        }
      }
    } finally {
      reader.releaseLock();
    }

    // 处理流末尾未以换行结尾的残留 data 行
    const remaining = buffer.trim();
    if (remaining.startsWith("data: ")) {
      try {
        const data = JSON.parse(remaining.slice(6));
        received = true;
        onChunk(data);
      } catch {}
    }

    return { received, aborted: false };
  } catch (err) {
    const isAbort = err instanceof DOMException && err.name === "AbortError";
    // 已经收到过数据，即使最后被浏览器标记为 abort，也视为正常结束
    if (isAbort && received) {
      return { received, aborted: true };
    }
    throw err;
  }
}

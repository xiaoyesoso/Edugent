import { useEffect, useState } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth, type UserRole } from "@/hooks/useAuth";

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, login, register } = useAuth();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("student");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user) {
      navigate(user.role === "teacher" ? "/teacher" : "/quest", { replace: true });
    }
  }, [user, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);

    if (mode === "register") {
      const res = await register(username, password, role);
      if (res.ok) {
        setSuccess("注册成功，请登录");
        setMode("login");
      } else {
        setError(res.error || "注册失败");
      }
    } else {
      const res = await login(username, password);
      if (res.ok) {
        const from = (location.state as { from?: string })?.from;
        navigate(from && from !== "/login" ? from : res.role === "teacher" ? "/teacher" : "/quest", {
          replace: true,
        });
      } else {
        setError(res.error || "登录失败");
      }
    }
    setSubmitting(false);
  };

  return (
    <div className="flex min-h-[calc(100vh-57px)] items-center justify-center bg-gradient-to-br from-indigo-50 to-purple-50 p-4">
      <div className="w-full max-w-md rounded-3xl bg-white p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="mb-2 text-4xl">🎓</div>
          <h1 className="text-2xl font-bold text-gray-900">
            {mode === "login" ? "欢迎回到 DeepAgents" : "注册新账号"}
          </h1>
          <p className="text-sm text-gray-500">
            {mode === "login" ? "登录后继续你的学习冒险" : "选择你的身份，开启 AI 学习之旅"}
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-xl bg-rose-50 px-4 py-2 text-sm text-rose-600">
            {error}
          </div>
        )}
        {success && (
          <div className="mb-4 rounded-xl bg-green-50 px-4 py-2 text-sm text-green-600">
            {success}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">用户名</label>
            <input
              type="text"
              className="w-full rounded-xl border border-gray-200 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              placeholder="请输入用户名"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">密码</label>
            <input
              type="password"
              className="w-full rounded-xl border border-gray-200 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              placeholder="至少 6 位"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
            />
          </div>

          {mode === "register" && (
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">身份</label>
              <div className="flex gap-3">
                <button
                  type="button"
                  className={`flex-1 rounded-xl border px-4 py-2.5 text-sm font-medium transition ${
                    role === "student"
                      ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                      : "border-gray-200 bg-white text-gray-600 hover:bg-gray-50"
                  }`}
                  onClick={() => setRole("student")}
                >
                  🎒 学生
                </button>
                <button
                  type="button"
                  className={`flex-1 rounded-xl border px-4 py-2.5 text-sm font-medium transition ${
                    role === "teacher"
                      ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                      : "border-gray-200 bg-white text-gray-600 hover:bg-gray-50"
                  }`}
                  onClick={() => setRole("teacher")}
                >
                  👩‍🏫 教师
                </button>
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? "处理中..." : mode === "login" ? "登录" : "注册"}
          </button>
        </form>

        <div className="mt-5 text-center text-sm text-gray-500">
          {mode === "login" ? (
            <>
              还没有账号？{" "}
              <button
                className="font-medium text-indigo-600 hover:underline"
                onClick={() => {
                  setMode("register");
                  setError("");
                }}
              >
                去注册
              </button>
            </>
          ) : (
            <>
              已有账号？{" "}
              <button
                className="font-medium text-indigo-600 hover:underline"
                onClick={() => {
                  setMode("login");
                  setError("");
                }}
              >
                去登录
              </button>
            </>
          )}
        </div>

        <div className="mt-6 rounded-xl bg-gray-50 p-3 text-xs text-gray-500">
          <p>演示账号：</p>
          <p>学生：student_001 / 123456</p>
          <p>教师：teacher_001 / 123456</p>
        </div>
      </div>
    </div>
  );
}

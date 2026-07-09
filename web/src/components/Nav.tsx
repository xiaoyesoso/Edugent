import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/hooks/useAuth";

export function Nav() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <nav className="border-b border-gray-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
        <span className="text-lg font-semibold text-indigo-900">DeepAgents</span>
        <div className="flex flex-1 gap-4">
          {!user && (
            <NavLink
              to="/login"
              className={({ isActive }) =>
                `text-sm ${isActive ? "font-medium text-indigo-600" : "text-gray-600 hover:text-gray-900"}`
              }
            >
              登录
            </NavLink>
          )}
          {user?.role === "student" && (
            <>
              <NavLink
                to="/quest"
                className={({ isActive }) =>
                  `text-sm ${isActive ? "font-medium text-indigo-600" : "text-gray-600 hover:text-gray-900"}`
                }
              >
                学习地图
              </NavLink>
              <NavLink
                to="/chat"
                className={({ isActive }) =>
                  `text-sm ${isActive ? "font-medium text-indigo-600" : "text-gray-600 hover:text-gray-900"}`
                }
              >
                对话
              </NavLink>
            </>
          )}
          {user?.role === "teacher" && (
            <NavLink
              to="/teacher"
              className={({ isActive }) =>
                `text-sm ${isActive ? "font-medium text-indigo-600" : "text-gray-600 hover:text-gray-900"}`
              }
            >
              备课工作台
            </NavLink>
          )}
        </div>
        {user && (
          <div className="flex items-center gap-3">
            <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
              {user.role === "teacher" ? "👩‍🏫 教师" : "🎒 学生"} · {user.username}
            </span>
            <button
              className="text-xs font-medium text-gray-500 hover:text-gray-800"
              onClick={handleLogout}
            >
              退出
            </button>
          </div>
        )}
      </div>
    </nav>
  );
}

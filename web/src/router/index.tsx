import { createBrowserRouter, Navigate } from "react-router-dom";
import { lazy, Suspense } from "react";
import App from "@/App";
import { RequireAuth } from "@/components/RequireAuth";
import { useAuth } from "@/hooks/useAuth";

const Chat = lazy(() => import("@/pages/Chat"));
const LearningMap = lazy(() => import("@/pages/LearningMap"));
const Login = lazy(() => import("@/pages/Login"));
const TeacherWorkbench = lazy(() => import("@/pages/TeacherWorkbench"));

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === "teacher" ? "/teacher" : "/quest"} replace />;
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <RootRedirect /> },
      { path: "login", element: <Suspense><Login /></Suspense> },
      {
        path: "quest",
        element: (
          <Suspense>
            <RequireAuth allowedRoles={["student"]}>
              <LearningMap />
            </RequireAuth>
          </Suspense>
        ),
      },
      {
        path: "chat",
        element: (
          <Suspense>
            <RequireAuth allowedRoles={["student"]}>
              <Chat />
            </RequireAuth>
          </Suspense>
        ),
      },
      {
        path: "teacher",
        element: (
          <Suspense>
            <RequireAuth allowedRoles={["teacher"]}>
              <TeacherWorkbench />
            </RequireAuth>
          </Suspense>
        ),
      },
    ],
  },
]);

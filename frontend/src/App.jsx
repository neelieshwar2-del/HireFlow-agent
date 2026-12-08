import React from "react";
import { Loader2 } from "lucide-react";
import HeaderBar from "./components/HeaderBar";
import Sidebar from "./components/Sidebar";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { SessionProvider, useSession } from "./context/SessionContext";
import CommunicationPage from "./pages/CommunicationPage";
import HistoryPage from "./pages/HistoryPage";
import InterviewQuestionsPage from "./pages/InterviewQuestionsPage";
import JDAnalyzerPage from "./pages/JDAnalyzerPage";
import PipelinePage from "./pages/PipelinePage";
import ProfileSettingsPage from "./pages/ProfileSettingsPage";
import RankerPage from "./pages/RankerPage";
import ResumeParserPage from "./pages/ResumeParserPage";
import ScreenerPage from "./pages/ScreenerPage";
import ForgotPasswordPage from "./pages/auth/ForgotPasswordPage";
import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";

function WorkspaceContent() {
  const { activeTab } = useSession();

  const renderPage = () => {
    switch (activeTab) {
      case "jd":
        return <JDAnalyzerPage />;
      case "resume":
        return <ResumeParserPage />;
      case "screen":
        return <ScreenerPage />;
      case "rank":
        return <RankerPage />;
      case "interview":
        return <InterviewQuestionsPage />;
      case "comm":
        return <CommunicationPage />;
      case "pipeline":
        return <PipelinePage />;
      case "history":
        return <HistoryPage />;
      case "profile":
        return <ProfileSettingsPage />;
      default:
        return <JDAnalyzerPage />;
    }
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-slate-950 text-slate-100">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <HeaderBar />
        <main className="flex-1 p-5 sm:p-8 max-w-6xl w-full mx-auto">
          {renderPage()}
        </main>
      </div>
    </div>
  );
}

function AuthGate() {
  const { isAuthenticated, initializing, authView } = useAuth();

  if (initializing) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-300 gap-2.5">
        <Loader2 className="h-5 w-5 animate-spin text-sky-400" />
        <span className="text-sm font-medium">Verifying authenticated session...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (authView === "register") return <RegisterPage />;
    if (authView === "forgot") return <ForgotPasswordPage />;
    if (authView === "reset") return <ResetPasswordPage />;
    return <LoginPage />;
  }

  return (
    <SessionProvider>
      <WorkspaceContent />
    </SessionProvider>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AuthGate />
    </AuthProvider>
  );
}

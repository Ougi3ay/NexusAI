import nexusLogoLight from "@/assets/nexus-logo-light.svg";
import { AuthForm } from "../components/AuthForm";
import type { LoginPayload, RegisterPayload } from "../api/types";

interface AuthPageProps {
  error: string | null;
  submitting: boolean;
  onLogin: (payload: LoginPayload) => Promise<void>;
  onRegister: (payload: RegisterPayload) => Promise<void>;
}

const HIGHLIGHTS = [
  "Checkpointed LangGraph agents with HITL approval",
  "Hybrid pgvector RAG search with inline citations",
  "Multi-provider model routing with fallback & SSE streaming",
];

export function AuthPage({ error, submitting, onLogin, onRegister }: AuthPageProps) {
  return (
    <div className="grid min-h-screen bg-slate-50 dark:bg-slate-950 lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-slate-900 p-12 text-slate-100 dark:border-r dark:border-slate-800 lg:flex">
        <div className="flex items-center gap-3">
          <img
            src={nexusLogoLight}
            alt="Nexus AI"
            className="h-9 w-9 rounded-xl"
          />
          <span className="text-lg font-semibold tracking-tight">Nexus AI</span>
        </div>

        <div className="max-w-md space-y-6">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white">
            Orchestrate agents, models, and knowledge from one workspace.
          </h2>
          <ul className="space-y-3 text-sm text-slate-300">
            {HIGHLIGHTS.map((item) => (
              <li key={item} className="flex items-center gap-3">
                <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-xs text-slate-500">
          Nexus AI Platform · FastAPI + LangGraph + React
        </p>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <AuthForm
          error={error}
          submitting={submitting}
          onLogin={onLogin}
          onRegister={onRegister}
        />
      </div>
    </div>
  );
}
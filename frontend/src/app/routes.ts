export type ActiveTab = "agent" | "rag" | "tools" | "models" | "training" | "settings";

export type SettingsSection = "account" | "models" | "rag" | "tools" | "training";

export interface SettingsNavItem {
  id: SettingsSection;
  label: string;
  description: string;
}

export const SETTINGS_NAV_ITEMS: SettingsNavItem[] = [
  { id: "account", label: "Account", description: "Profile & session" },
  { id: "models", label: "Models & Keys", description: "Providers & catalog" },
  { id: "rag", label: "RAG & Citations", description: "Documents & hybrid search" },
  { id: "tools", label: "Tool Sandbox", description: "Execute & inspect tools" },
  { id: "training", label: "Fine-Tuning & Evals", description: "Datasets, jobs & evals" },
];
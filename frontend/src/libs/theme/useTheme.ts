import { useCallback, useEffect, useState } from "react";

export type ThemeMode = "system" | "light" | "dark";

const THEME_KEY = "nexus_theme_v1";

function getSystemDark(): boolean {
    if (typeof window === "undefined") return false;
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function loadThemeMode(): ThemeMode {
    try {
        const raw = localStorage.getItem(THEME_KEY);
        if (raw === "light" || raw === "dark" || raw === "system") return raw;
        return "system";
    } catch {
        return "system";
    }
}

export function applyThemeToDom(mode: ThemeMode): "light" | "dark" {
    const resolved = mode === "system" ? (getSystemDark() ? "dark" : "light") : mode;
    const root = document.documentElement;
    root.classList.toggle("dark", resolved === "dark");
    root.style.colorScheme = resolved;

    const favicon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (favicon) {
        favicon.href = resolved === "dark" ? "/nexus-logo-light.svg" : "/nexus-logo.svg";
    }

    return resolved;
}

export function useTheme() {
    const [theme, setThemeState] = useState<ThemeMode>(loadThemeMode);
    const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">(() =>
        applyThemeToDom(loadThemeMode()),
    );

    const setTheme = useCallback((next: ThemeMode) => {
        setThemeState(next);
        try {
            localStorage.setItem(THEME_KEY, next);
        } catch {
            // Ignore storage quota errors
        }
        setResolvedTheme(applyThemeToDom(next));
    }, []);

    useEffect(() => {
        setResolvedTheme(applyThemeToDom(theme));
        if (theme !== "system") return;

        const mq = window.matchMedia("(prefers-color-scheme: dark)");
        const onChange = () => setResolvedTheme(applyThemeToDom("system"));
        mq.addEventListener("change", onChange);
        return () => mq.removeEventListener("change", onChange);
    }, [theme]);

    return { theme, resolvedTheme, setTheme };
}
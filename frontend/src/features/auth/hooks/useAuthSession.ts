import { useCallback, useEffect, useState } from "react";
import { ApiError, configureAuthHooks, setAccessToken } from "@/libs/api/client";
import {
  fetchCurrentUser,
  login as loginApi,
  logout as logoutApi,
  refreshSession,
  registerUser,
} from "../api/client";
import type { LoginPayload, RegisterPayload, UserResponse } from "../api/types";

export function useAuthSession() {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [authenticated, setAuthenticated] = useState(false);
  const [checkingSession, setCheckingSession] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);
  const [loggingIn, setLoggingIn] = useState(false);
  const [registering, setRegistering] = useState(false);

  const handleUnauthorized = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setAuthenticated(false);
  }, []);

  useEffect(() => {
    let active = true;

    configureAuthHooks({
      refresh: async () => {
        try {
          const res = await refreshSession();
          return res.access_token;
        } catch {
          return null;
        }
      },
      onUnauthorized: handleUnauthorized,
    });

    (async () => {
      try {
        await refreshSession();
        const profile = await fetchCurrentUser();
        if (!active) return;
        setUser(profile);
        setAuthenticated(true);
      } catch {
        if (!active) return;
        setAccessToken(null);
        setUser(null);
        setAuthenticated(false);
      } finally {
        if (active) {
          setCheckingSession(false);
        }
      }
    })();

    return () => {
      active = false;
    };
  }, [handleUnauthorized]);

  const signIn = useCallback(async (payload: LoginPayload) => {
    setAuthError(null);
    setLoggingIn(true);
    try {
      await loginApi(payload);
      const profile = await fetchCurrentUser();
      setUser(profile);
      setAuthenticated(true);
    } catch (err) {
      setAccessToken(null);
      setUser(null);
      setAuthenticated(false);
      setAuthError(err instanceof ApiError ? err.message : "Authentication failed");
      throw err;
    } finally {
      setLoggingIn(false);
    }
  }, []);

  const registerAccount = useCallback(
    async (payload: RegisterPayload) => {
      setAuthError(null);
      setRegistering(true);
      try {
        await registerUser(payload);
        await signIn({ email: payload.email, password: payload.password });
      } catch (err) {
        setAuthError(err instanceof ApiError ? err.message : "Registration failed");
        throw err;
      } finally {
        setRegistering(false);
      }
    },
    [signIn],
  );

  const signOut = useCallback(async () => {
    setAuthError(null);
    await logoutApi();
    setUser(null);
    setAuthenticated(false);
  }, []);

  return {
    user,
    authenticated,
    checkingSession,
    authError,
    loggingIn,
    registering,
    signIn,
    registerAccount,
    signOut,
  };
}
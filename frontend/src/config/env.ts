/** Public runtime configuration read from Vite environment variables. */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, ""),
} as const;

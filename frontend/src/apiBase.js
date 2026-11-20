// Single API base URL for the whole frontend. In dev, Vite proxies /api/* to the backend
// (see vite.config.js), so the app also works from other devices on the same Wi-Fi.
export const API_URL = import.meta.env.VITE_API_URL ?? '/api'
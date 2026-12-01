const envBase = import.meta.env.VITE_API_BASE;
const defaultBase = import.meta.env.PROD ? "" : "http://localhost:8000";

export const API_BASE = (envBase ?? defaultBase).replace(/\/$/, "");

// The catalogue's image URLs are stale, so images go through the backend,
// which redirects to the product's current CDN image (fastapi_server/images.py).
export const productImageUrl = (productId: string) =>
  `${API_BASE}/api/products/${encodeURIComponent(productId)}/image`;

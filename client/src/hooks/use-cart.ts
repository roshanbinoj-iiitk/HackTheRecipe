import { useCallback, useEffect, useState } from "react";
import type { Product } from "@/types";

// The cart lives in this browser only (there are no user accounts). Each
// entry keeps a snapshot of the product so the cart renders without a fetch.
export const CART_STORAGE_KEY = "htr_cart_v1";
export const MAX_QUANTITY = 99;

export interface CartItem {
  product: Product;
  quantity: number;
}

function isValidItem(value: unknown): value is CartItem {
  if (!value || typeof value !== "object") return false;
  const { product, quantity } = value as Partial<CartItem>;
  return (
    !!product &&
    typeof product === "object" &&
    typeof product.id === "string" &&
    product.id.length > 0 &&
    typeof quantity === "number" &&
    Number.isInteger(quantity) &&
    quantity > 0
  );
}

function parseCart(raw: string | null): CartItem[] {
  if (!raw) return [];
  try {
    const data: unknown = JSON.parse(raw);
    if (!Array.isArray(data)) return [];
    const seen = new Set<string>();
    const items: CartItem[] = [];
    for (const entry of data) {
      if (!isValidItem(entry) || seen.has(entry.product.id)) continue;
      seen.add(entry.product.id);
      items.push({
        product: entry.product,
        quantity: Math.min(entry.quantity, MAX_QUANTITY),
      });
    }
    return items;
  } catch {
    return [];
  }
}

function loadCart(): CartItem[] {
  try {
    return parseCart(localStorage.getItem(CART_STORAGE_KEY));
  } catch {
    // Storage can be unavailable (privacy modes, blocked cookies).
    return [];
  }
}

function clampQuantity(quantity: number) {
  return Math.min(Math.floor(quantity), MAX_QUANTITY);
}

export function useCart() {
  const [cartItems, setCartItems] = useState<CartItem[]>(loadCart);

  // Persist on change. Skipping identical writes also stops two tabs from
  // echoing the same value back and forth through the storage event.
  useEffect(() => {
    try {
      const serialized = JSON.stringify(cartItems);
      if (localStorage.getItem(CART_STORAGE_KEY) !== serialized) {
        localStorage.setItem(CART_STORAGE_KEY, serialized);
      }
    } catch {
      // Ignore quota / unavailable storage; the in-memory cart still works.
    }
  }, [cartItems]);

  // Keep other open tabs in sync.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === CART_STORAGE_KEY) {
        setCartItems(parseCart(event.newValue));
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const addToCart = useCallback((product: Product, quantity: number = 1) => {
    if (!product || typeof product.id !== "string" || !product.id) {
      console.error("Product object is missing or invalid:", product);
      return;
    }
    if (!Number.isFinite(quantity) || quantity <= 0) return;
    setCartItems((prev) => {
      const existing = prev.find((item) => item.product.id === product.id);
      if (!existing) {
        return [...prev, { product, quantity: clampQuantity(quantity) }];
      }
      return prev.map((item) =>
        item.product.id === product.id
          ? { ...item, quantity: clampQuantity(item.quantity + quantity) }
          : item
      );
    });
  }, []);

  const updateQuantity = useCallback((productId: string, quantity: number) => {
    setCartItems((prev) => {
      if (!Number.isFinite(quantity) || quantity <= 0) {
        return prev.filter((item) => item.product.id !== productId);
      }
      return prev.map((item) =>
        item.product.id === productId
          ? { ...item, quantity: clampQuantity(quantity) }
          : item
      );
    });
  }, []);

  // Relative change, computed from the latest state so rapid clicks on +/-
  // are never lost to a stale quantity.
  const changeQuantity = useCallback((productId: string, delta: number) => {
    setCartItems((prev) =>
      prev.flatMap((item) => {
        if (item.product.id !== productId) return [item];
        const next = clampQuantity(item.quantity + delta);
        return next > 0 ? [{ ...item, quantity: next }] : [];
      })
    );
  }, []);

  const removeFromCart = useCallback((productId: string) => {
    setCartItems((prev) => prev.filter((item) => item.product.id !== productId));
  }, []);

  const clearCart = useCallback(() => setCartItems([]), []);

  const getCartTotal = () =>
    cartItems.reduce((total, item) => {
      const price = parseFloat(item.product.discountPrice || item.product.price);
      return total + (Number.isFinite(price) ? price : 0) * item.quantity;
    }, 0);

  const getCartCount = () =>
    cartItems.reduce((count, item) => count + item.quantity, 0);

  return {
    cartItems,
    addToCart,
    updateQuantity,
    changeQuantity,
    removeFromCart,
    clearCart,
    getCartTotal,
    getCartCount,
  };
}

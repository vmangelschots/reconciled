import { useEffect, useState } from "react";

/**
 * How much of the window's bottom an on-screen keyboard covers, and the
 * height left above it, in pixels: { inset, height }, or null without one.
 * Phones lay the keyboard over the page, so what is fixed to the bottom
 * would be behind it.
 */
export function useKeyboardInset(enabled) {
  const [covered, setCovered] = useState(null);

  useEffect(() => {
    const viewport = window.visualViewport;
    if (!enabled || !viewport) return undefined;
    function measure() {
      // A pinch zoom also shrinks the visual viewport; that is no keyboard.
      const inset = viewport.scale > 1.01 ? 0 : Math.round(window.innerHeight - viewport.height - viewport.offsetTop);
      setCovered(inset > 0 ? { inset, height: Math.round(viewport.height) } : null);
    }
    measure();
    viewport.addEventListener("resize", measure);
    viewport.addEventListener("scroll", measure);
    return () => {
      viewport.removeEventListener("resize", measure);
      viewport.removeEventListener("scroll", measure);
    };
  }, [enabled]);

  return enabled ? covered : null;
}

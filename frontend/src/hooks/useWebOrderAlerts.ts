/**
 * Polls for web orders and raises an alert when a new one arrives.
 *
 * This is the one notification path that cannot silently fail. The WhatsApp
 * alerts depend on Meta delivering a business-initiated message, which it only
 * does inside a 24-hour window the recipient opened — so they are best-effort.
 * This runs in the shop's own browser against our own API.
 *
 * It polls regardless of which Billing tab is open, so the badge is live
 * wherever the user happens to be, and it deliberately uses the narrow
 * `/sales/web` endpoint rather than fetching every sale: the VM is a 1GB box
 * running a single worker, and this fires every half minute per open tab.
 *
 * A side effect worth knowing about: the backend sweeps stock held by
 * abandoned orders inside that request. There is no scheduler, so before this
 * existed that stock was only released when somebody opened the tab.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { saleService, type Sale } from "../services/saleService";

/** Half a minute: fast enough to matter at a counter, light enough on a 1GB VM. */
const POLL_MS = 30_000;
const MUTED_KEY = "groceros.webOrderAlerts.muted";

export interface WebOrderAlerts {
  orders: Sale[];
  needsAttention: number;
  alertsFailed: number;
  isLoading: boolean;
  error: string;
  muted: boolean;
  toggleMuted: () => void;
  /** Call after the user looks, so the badge stops counting what they have seen. */
  markSeen: () => void;
  refresh: () => Promise<void>;
}

/** A short double beep, synthesised so there is no audio file to ship or cache. */
function playChime(ctx: AudioContext) {
  const now = ctx.currentTime;
  [0, 0.18].forEach((offset, i) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = i === 0 ? 880 : 1175;
    // Fade out rather than stop abruptly, which clicks on some speakers.
    gain.gain.setValueAtTime(0.0001, now + offset);
    gain.gain.exponentialRampToValueAtTime(0.25, now + offset + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + offset + 0.16);
    osc.connect(gain).connect(ctx.destination);
    osc.start(now + offset);
    osc.stop(now + offset + 0.18);
  });
}

export function useWebOrderAlerts(enabled = true): WebOrderAlerts {
  const [orders, setOrders] = useState<Sale[]>([]);
  const [needsAttention, setNeedsAttention] = useState(0);
  const [alertsFailed, setAlertsFailed] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [muted, setMuted] = useState(() => {
    // Private windows and blocked site data both throw here.
    try {
      return localStorage.getItem(MUTED_KEY) === "1";
    } catch {
      return false;
    }
  });

  // The highest order id already seen. Starts null so the first poll only
  // establishes a baseline — otherwise opening the page would chime for every
  // order already on the screen.
  const lastSeenId = useRef<number | null>(null);
  const audioRef = useRef<AudioContext | null>(null);
  const mutedRef = useRef(muted);
  mutedRef.current = muted;

  // Browsers refuse to start audio until the user has interacted with the page,
  // so the context is created on the first click anywhere and reused after.
  useEffect(() => {
    const unlock = () => {
      if (audioRef.current) return;
      try {
        const Ctx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext })
            .webkitAudioContext;
        audioRef.current = new Ctx();
      } catch {
        // No audio available. The badge still works, which is the important half.
      }
    };
    window.addEventListener("pointerdown", unlock, { once: true });
    window.addEventListener("keydown", unlock, { once: true });
    return () => {
      window.removeEventListener("pointerdown", unlock);
      window.removeEventListener("keydown", unlock);
    };
  }, []);

  const refresh = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await saleService.getWebOrders();
      setOrders(data.orders);
      setNeedsAttention(data.needs_attention);
      setAlertsFailed(data.alerts_failed);
      setError("");

      const latest = data.latest_order_id;
      if (lastSeenId.current === null) {
        lastSeenId.current = latest;
      } else if (latest > lastSeenId.current) {
        lastSeenId.current = latest;
        if (!mutedRef.current && audioRef.current) {
          try {
            playChime(audioRef.current);
          } catch {
            // Never let a sound failure break the polling.
          }
        }
      }
    } catch (err) {
      // Keep the last good data on screen: a flaky minute of network should
      // not blank the order list someone is working from.
      setError(err instanceof Error ? err.message : "Could not load web orders");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!enabled) return;
    void refresh();
    const id = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(id);
  }, [enabled, refresh]);

  const toggleMuted = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(MUTED_KEY, next ? "1" : "0");
      } catch {
        // Preference just will not persist; muting still works for this session.
      }
      return next;
    });
  }, []);

  const markSeen = useCallback(() => {
    setNeedsAttention(0);
  }, []);

  return {
    orders,
    needsAttention,
    alertsFailed,
    isLoading,
    error,
    muted,
    toggleMuted,
    markSeen,
    refresh,
  };
}

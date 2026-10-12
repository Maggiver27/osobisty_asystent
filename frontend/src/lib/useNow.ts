import { useEffect, useState } from "react";

/** Aktualny czas odświeżany co `everyMs` (domyślnie co 15 s, wystarczy dla zegara HH:MM). */
export function useNow(everyMs = 15_000): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), everyMs);
    return () => window.clearInterval(id);
  }, [everyMs]);
  return now;
}

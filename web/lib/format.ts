import { compactMoney } from "./people";

export const TRADE_KINDS: Record<string, string> = {
  purchase: "Bought",
  sale_full: "Sold",
  sale_partial: "Sold part",
  sale: "Sold",
  exchange: "Exchanged",
};

function onDay(date: string, options: Intl.DateTimeFormatOptions) {
  return new Date(`${date.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-US", { timeZone: "UTC", ...options });
}

export function shortDate(date: string | null) {
  return date ? onDay(date, { month: "short", day: "numeric" }) : "";
}

export function longDate(date: string | null) {
  return date ? onDay(date, { month: "short", day: "numeric", year: "numeric" }) : null;
}

export function weekday(date: string) {
  return onDay(date, { weekday: "long", month: "long", day: "numeric" });
}

export function clock(moment: string) {
  return new Date(moment).toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short" });
}

export function moneyRange(min: number | null, max: number | null) {
  if (min === null && max === null) return null;
  if (max === null) return `${compactMoney(min)}+`;
  return `${compactMoney(min)}–${compactMoney(max)}`;
}

export function plural(n: number, one: string, many = `${one}s`) {
  return `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
}

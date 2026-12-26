export const PLATFORMS = Object.freeze({
  yandex_tasks: "Yandex Tasks",
  unu: "UNU",
  sproutgigs: "SproutGigs",
});

export function normalizePlatform(value) {
  const key = String(value || "").trim().toLowerCase().replace(/[ -]+/g, "_");
  const aliases = { yandex: "yandex_tasks", tasks: "yandex_tasks", sprout_gigs: "sproutgigs" };
  const normalized = aliases[key] || key;
  return Object.hasOwn(PLATFORMS, normalized) ? normalized : null;
}

export function parseMoney(value) {
  const n = Number(String(value ?? "").replace(",", "."));
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"]/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
  })[ch]);
}

export function taskValuePerMinute(amount, minutes) {
  const a = parseMoney(amount);
  const m = Number(minutes);
  if (a === null || !Number.isInteger(m) || m <= 0) return null;
  return Math.round((a / m) * 10000) / 10000;
}

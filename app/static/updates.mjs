// What the version button, the new-version chip and About say, from the
// server's answer at /api/update (updates.py). Decided in
// design/update-notice.html: the version beside the name (A), a chip when a
// newer version is out (B1), and the question in the top bar until it's
// answered (C1).
//
// u, the answer: {check, dismissed, ok, checked_at, newer}, plus `checking`
// while the editor waits for a check. check is null until the question is
// answered; ok is null before the first check; checked_at is in seconds.

// How often the editor asks the server. The server asks GitHub only when its
// last check was a day ago, so this makes "once a day while it runs".
export const UPDATE_EVERY_MS = 60 * 60 * 1000;
const DAY_S = 24 * 60 * 60;

// Every build before 1.0 is a pre-release
export const preRelease = (version) => /^0\./.test(version);

// A newer version not hidden with Not now
const news = (u) => (u?.newer && u.newer.version !== u.dismissed ? u.newer : null);

// Whether asking the server now will make it ask GitHub, which takes a moment
export const isDue = (u, now = Date.now()) =>
  u?.check === true && (u.checked_at == null || now / 1000 - u.checked_at >= DAY_S);

// The chip's words, or "" for no chip
export function chipText(u) {
  if (u?.check === null) return "Check for new versions?";
  const n = news(u);
  return n ? `${n.version} is out` : "";
}

// The name screen readers give the version button
export function aboutName(version, u) {
  const n = news(u);
  return `Oh-Brother ${version}, ${n ? `${n.version} is out` : "about"}`;
}

// What About shows, besides its heading:
//   ask: the question, in place of everything else
//   news: "checking", "newer", "current", "failed", or "" for nothing yet
//   line: beside Check now, "checked" or "tried" (with when), "once" (checking
//     is off and hasn't been done), or ""
//   notNow: whether Not now is offered
export function aboutView(u) {
  if (!u) return { ask: false, news: "", line: "", notNow: false };
  if (u.check === null) return { ask: true, news: "", line: "", notNow: false };
  const said = u.checking ? "checking" : u.newer ? "newer" : u.ok === true ? "current" : u.ok === false ? "failed" : "";
  const line = u.checking ? "" : u.checked_at != null ? (u.ok ? "checked" : "tried") : u.check ? "" : "once";
  return { ask: false, news: said, line, notNow: !!news(u) };
}

const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();

// When a check was made: "today at 14:05", "yesterday at 09:12", "on 3 Dec at 14:05"
export function whenText(seconds, now = Date.now(), locale = undefined) {
  const d = new Date(seconds * 1000);
  const time = d.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  const ago = Math.round((day(new Date(now)) - day(d)) / 86400000);   // round: a day can be 23 or 25 hours
  if (ago === 0) return `today at ${time}`;
  if (ago === 1) return `yesterday at ${time}`;
  return `on ${d.toLocaleDateString(locale, { day: "numeric", month: "short" })} at ${time}`;
}

// "released 1 December", with the year when it isn't this one; "" without a date
export function releasedText(date, now = Date.now(), locale = undefined) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date || "");
  if (!m) return "";
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  const year = d.getFullYear() !== new Date(now).getFullYear() ? { year: "numeric" } : {};
  return `released ${d.toLocaleDateString(locale, { day: "numeric", month: "long", ...year })}`;
}

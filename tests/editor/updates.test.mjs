import { eq, suite, test } from "./harness.mjs";
import { aboutName, aboutView, chipText, isDue, preRelease, releasedText, whenText } from "../../app/static/updates.mjs";

suite("new versions");

// /api/update's answer, as the server gives it
const NEWER = { version: "0.7.1", date: "2026-12-01", url: "https://github.com/x/releases/tag/v0.7.1", how: "…" };
const answer = (o = {}) => ({ check: true, dismissed: "", ok: true, checked_at: 1795600000, newer: null, ...o });
const view = (o) => { const v = aboutView(answer(o)); return [v.ask, v.news, v.line, v.notNow]; };
// Times in this computer's own time zone, as the editor shows them
const at = (d, h, m) => new Date(2026, 10, d, h, m).getTime();

test("the chip: the question, then a newer version until Not now", () => {
  eq(chipText(answer({ check: null })), "Check for new versions?");
  eq(chipText(answer()), "");
  eq(chipText(answer({ newer: NEWER })), "0.7.1 is out");
  eq(chipText(answer({ newer: NEWER, dismissed: "0.7.1" })), "");
  eq(chipText(answer({ newer: NEWER, check: false })), "0.7.1 is out");   // found with Check now
  eq(chipText(null), "");
});

test("the version button's name", () => {
  eq(aboutName("0.7.0", answer()), "Oh-Brother 0.7.0, about");
  eq(aboutName("0.7.0", answer({ newer: NEWER })), "Oh-Brother 0.7.0, 0.7.1 is out");
  eq(aboutName("0.7.0", answer({ newer: NEWER, dismissed: "0.7.1" })), "Oh-Brother 0.7.0, about");
});

test("About, in each state of the study", () => {
  eq(view({ check: null }), [true, "", "", false]);                               // not asked yet
  eq(view({ checking: true, ok: null, checked_at: null }), [false, "checking", "", false]);
  eq(view({}), [false, "current", "checked", false]);                            // up to date
  eq(view({ newer: NEWER }), [false, "newer", "checked", true]);
  eq(view({ newer: NEWER, dismissed: "0.7.1" }), [false, "newer", "checked", false]);
  eq(view({ ok: false }), [false, "failed", "tried", false]);                    // couldn't check
  eq(view({ ok: false, newer: NEWER }), [false, "newer", "tried", true]);         // found before, not this time
  eq(view({ check: false, ok: null, checked_at: null }), [false, "", "once", false]);   // off
  eq(view({ check: false }), [false, "current", "checked", false]);              // off, after Check now
});

test("a check is due on the first day, then a day later, and only when on", () => {
  const t = 1795600000;
  eq(isDue(answer({ checked_at: null })), true);
  eq(isDue(answer({ checked_at: t }), (t + 3600) * 1000), false);
  eq(isDue(answer({ checked_at: t }), (t + 86400) * 1000), true);
  eq(isDue(answer({ check: false, checked_at: null })), false);
  eq(isDue(answer({ check: null, checked_at: null })), false);
});

test("pre-release before 1.0", () => {
  eq(preRelease("0.7.0"), true);
  eq(preRelease("1.0.0"), false);
  eq(preRelease("10.0.0"), false);
});

test("when it was checked, in words", () => {
  eq(whenText(at(25, 14, 5) / 1000, at(25, 18, 0), "en-GB"), "today at 14:05");
  eq(whenText(at(24, 9, 12) / 1000, at(25, 8, 0), "en-GB"), "yesterday at 09:12");
  eq(whenText(at(3, 14, 5) / 1000, at(25, 8, 0), "en-GB"), "on 3 Nov at 14:05");
});

test("when it was released", () => {
  eq(releasedText("2026-12-01", at(25, 12, 0), "en-GB"), "released 1 December");
  eq(releasedText("2027-01-04", at(25, 12, 0), "en-GB"), "released 4 January 2027");
  eq(releasedText(null), "");
  eq(releasedText("soon"), "");
});

"""Whether a newer Oh-Brother is out, from GitHub's list of releases.

Decided in design/update-notice.html. GitHub is asked nothing until the user
says yes (the `update_check` setting); then the app asks when the editor first
opens, once a day while it runs, and whenever Check now is pressed. GitHub
sees this computer's internet address and a request for Oh-Brother's
releases; nothing else is sent.

The list is read rather than GitHub's "latest release", which skips
pre-releases, and every build before 1.0 is one. Links shown to the user are
built here from the release's version, not taken from GitHub's answer.
"""

import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.request

REPO = "Vynn/oh-brother"
REPO_PAGE = f"https://github.com/{REPO}"
# The tests point this at a stand-in on this machine (tests/__init__.py)
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=20"
TIMEOUT_S = 5
EVERY_S = 24 * 60 * 60
MAX_BYTES = 2 * 1024 * 1024   # the list with its release notes is far smaller

# A release's tag: v0.7.1. Anything else (v1.0.0-rc1, say) isn't counted.
TAG = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class UpdateError(Exception):
    """GitHub couldn't be asked, or its answer couldn't be used."""


def parse(tag):
    """(0, 7, 1) for "v0.7.1" or "0.7.1"; None for anything else."""
    m = TAG.fullmatch(tag) if isinstance(tag, str) else None
    return tuple(int(n) for n in m.groups()) if m else None


def newest(releases, current):
    """The release newer than `current` (a version tuple) with the highest
    version, as {"version", "date", "url", "how"}, or None.

    Drafts never count. Pre-releases count while `current` is before 1.0.
    """
    best = None
    for r in releases:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        if r.get("prerelease") and current[0] >= 1:
            continue
        v = parse(r.get("tag_name"))
        if v and (best is None or v > best[0]):
            best = (v, r)
    if best is None or best[0] <= current:
        return None
    v, r = best
    tag = r["tag_name"]   # matched TAG, so it's safe in a link
    date = r.get("published_at")
    return {"version": ".".join(map(str, v)),
            "date": date[:10] if isinstance(date, str) and DATE.match(date) else None,
            "url": f"{REPO_PAGE}/releases/tag/{tag}",
            "how": f"{REPO_PAGE}/blob/{tag}/README.md#updating"}


def fetch(url, timeout=TIMEOUT_S):
    """GitHub's list of releases, or UpdateError."""
    req = urllib.request.Request(url, headers={"User-Agent": "Oh-Brother",   # GitHub refuses requests without one
                                               "Accept": "application/vnd.github+json"})
    deadline = time.monotonic() + timeout
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            chunks, size = [], 0
            # read1(), as in remote.py: a server sending a byte at a time
            # still reaches the deadline
            while chunk := resp.read1(65536):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise UpdateError("The answer was too large")
                if time.monotonic() > deadline:
                    raise UpdateError(f"No full answer within {timeout} seconds")
                chunks.append(chunk)
    except urllib.error.HTTPError as e:   # including GitHub's limit: 403 or 429
        e.close()   # it holds the response open
        raise UpdateError(f"{e.code} {e.reason}") from None
    except (OSError, http.client.HTTPException) as e:   # offline, refused, timed out, a certificate, a garbled reply
        raise UpdateError(str(getattr(e, "reason", e))) from None
    try:
        data = json.loads(b"".join(chunks))
    except ValueError:
        raise UpdateError("The answer wasn't JSON") from None
    if not isinstance(data, list):
        raise UpdateError("The answer wasn't a list of releases")
    return data


class Checker:
    """The last check's result, and when the next one is due.

    One check runs at a time; a request that arrives during one waits for it
    and gets its result. Times are the clock's, not monotonic, so a computer
    that slept overnight counts the night.
    """

    def __init__(self, current, url=None):
        self.current = parse(current) or (0, 0, 0)
        self.url = url   # None: RELEASES_URL, looked up at each check
        self.lock = threading.Lock()
        # ok: None before the first check, then whether the last one worked.
        # newer: kept from an earlier check when a later one fails. error: why
        # the last one failed, not shown in the editor but there to look at
        # in /api/update (a certificate that can't be checked, say).
        self.result = {"ok": None, "checked_at": None, "newer": None, "error": None}

    def check(self, if_due=False):
        """Ask GitHub, or with `if_due` only when the last check was a day ago."""
        with self.lock:
            last = self.result["checked_at"]
            if if_due and last is not None and 0 <= time.time() - last < EVERY_S:
                return
            try:
                newer = newest(fetch(self.url or RELEASES_URL), self.current)
                self.result = {"ok": True, "checked_at": time.time(), "newer": newer, "error": None}
            except UpdateError as e:
                self.result = {**self.result, "ok": False, "checked_at": time.time(), "error": str(e)}

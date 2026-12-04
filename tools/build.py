"""Builds Oh-Brother's portable folder.

Started by build.sh or build.bat, which find a Python to run it with: this
computer's runtime in the folder when it's current, or a temporary one they
download. Run it through them:

    sh build.sh [--here | --all | --os NAME,NAME...] [--newest]

What it makes, for each system it builds for:
    runtime/<system>   Python, from python-build-standalone (runtime.txt)
    vendor/<system>    the compiled packages (requirements-binary.txt)
and once for all of them:
    vendor/common      the pure-Python packages (requirements.txt)

Each of these is a step. A step whose folder is up to date, by the STAMP file
in it, is skipped. Otherwise it's made in a temporary folder on this
computer's own disk, then copied into the folder as <name>.new and put in
place of the old one. So a build that stops keeps the steps it finished and
leaves nothing half-made, and the folder can be on a thumbdrive that can't
hold symbolic links or run programs.

Standard library only: it runs before any package is installed.
"""

import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOWS = os.name == "nt"
STARTER = "build.bat" if WINDOWS else "sh build.sh"
LAUNCHER = "run.bat" if WINDOWS else "sh run.sh"

# Set by run.sh and run.bat when they build on first run. The build then
# leaves out how to start the app, which they go on to do, and says to run
# them again, rather than the build, after a failure.
FROM_RUN = bool(os.environ.get("OH_BROTHER_FROM_RUN"))

# name: (what it's called, pip's platform tags for its wheels, newest first,
#        where its Python is in runtime/<name>)
SYSTEMS = {
    "linux-x86_64": ("Linux x86_64", ["manylinux_2_28_x86_64", "manylinux2014_x86_64"],
                     "python/bin/python3"),
    "linux-aarch64": ("Linux ARM", ["manylinux_2_28_aarch64", "manylinux2014_aarch64"],
                      "python/bin/python3"),
    "macos-arm64": ("macOS Apple Silicon", ["macosx_11_0_arm64"], "python/bin/python3"),
    "macos-x86_64": ("macOS Intel", ["macosx_10_13_x86_64"], "python/bin/python3"),
    "windows-x86_64": ("Windows", ["win_amd64"], "python/python.exe"),
}
NAMES = list(SYSTEMS)
DEFAULT = ["linux-x86_64", "macos-arm64", "windows-x86_64"]

# Raise when what the build puts in vendor/ changes in a way the requirements
# files don't show, so that folders built before are built again.
VENDOR_FORMAT = 1

# Every system runs the same Python version, the one running this
PY_MINOR = "{}.{}".format(*sys.version_info[:2])

MB = 1_000_000
DOTS_TO = 42   # a step's result starts in the column after this
WIDTH = 70     # paragraphs are wrapped to this


# --- Output ------------------------------------------------------------------

LIVE = False   # set in main(): a terminal wide enough for a step's progress


def took(seconds):
    s = round(seconds)
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60} s"


def mb(size):
    return max(1, round(size / MB))


def and_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def label(name):
    return SYSTEMS[name][0]


def cmd(text):
    """A command inside a paragraph, never split across lines. With the
    spaces around it in the sentence, it's set off by two on each side."""
    return " " + text.replace(" ", "\0") + " "


def say(*paragraph):
    """Print a paragraph wrapped to WIDTH. Lines given separately that start
    with spaces are printed as they are: quoted output, or a command."""
    text = []
    for part in paragraph:
        if not part:
            continue
        if part.startswith("  "):
            if text:
                _wrapped(" ".join(text))
                text = []
            print(part.replace("\0", " "))
        else:
            text.append(part)
    if text:
        _wrapped(" ".join(text))
    sys.stdout.flush()


def _wrapped(text):
    lines = textwrap.wrap(text.strip(), WIDTH, break_on_hyphens=False,
                          break_long_words=False)
    for line in lines:
        print(line.replace("\0", " "))


class Line:
    """One step's line. In a terminal it shows what the step is doing,
    changing at most once a second; elsewhere only the finished line is
    printed, so a log or a screen reader gets each result once."""

    def __init__(self, n, total, name):
        head = f"{n:>2}/{total}  {name} "
        self.head = head + "." * max(3, DOTS_TO - len(head)) + " "
        self.shown = 0
        self.last = 0.0
        self.started = time.monotonic()
        self.status("")

    def status(self, text, every_second=False):
        if not LIVE:
            return
        now = time.monotonic()
        if every_second and now - self.last < 1:
            return
        self.last = now
        self._write("\r" + self.head + text)

    def finish(self, text, timed=True):
        if timed:
            text += f" · {took(time.monotonic() - self.started)}"
        self._write(("\r" if LIVE else "") + self.head + text)
        sys.stdout.write("\n")
        sys.stdout.flush()

    def _write(self, s):
        # Spaces cover what's left of a longer status
        pad = max(0, self.shown - len(s))
        sys.stdout.write(s + " " * pad)
        sys.stdout.flush()
        self.shown = len(s)


# --- Failures ----------------------------------------------------------------

class Failed(Exception):
    """A step that couldn't finish. `explain(kept)` prints what happened."""

    def __init__(self, explain):
        super().__init__()
        self.explain = explain


def kept(n, half_made=True):
    """What's kept when step n + 1 fails."""
    left = "nothing half-made was left." if half_made else ""
    if n == 0:
        return left.capitalize()
    done = "Step 1 is" if n == 1 else f"Steps 1–{n} are"
    return f"{done} kept, and {left}" if half_made else f"{done} kept."


# --- Files -------------------------------------------------------------------

def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_stamp(folder):
    try:
        with open(os.path.join(folder, "STAMP"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def remove(path):
    if not os.path.lexists(path):
        return

    def writable_then_retry(func, p, exc):
        # Windows won't delete a read-only file
        os.chmod(p, stat.S_IWRITE)
        func(p)

    shutil.rmtree(path, onexc=writable_then_retry)


def copy_tree(src, dst, line):
    """Copy plain files and folders, with progress on the step's line.
    Symbolic links are never copied: FAT32 and exFAT drives can't hold them."""
    files, total = [], 0
    for folder, dirs, names in os.walk(src):
        dirs.sort()
        rel = os.path.relpath(folder, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for name in sorted(names):
            path = os.path.join(folder, name)
            if os.path.islink(path):
                continue
            size = os.path.getsize(path)
            files.append((path, os.path.join(dst, rel, name), size))
            total += size
    copied = 0
    for path, to, size in files:
        shutil.copyfile(path, to)
        try:
            shutil.copymode(path, to)
        except OSError:
            pass   # FAT drives on Linux refuse permission changes, and need none
        copied += size
        line.status(f"copying {mb(copied)} of {mb(total)} MB", every_second=True)


# --- The build ---------------------------------------------------------------

class Build:
    def __init__(self, opts, host):
        self.opts = opts
        self.host = host
        self.tmp = tempfile.mkdtemp(prefix="oh-brother-build-")
        self.making = set()   # <name>.new folders, removed if the build stops
        self.url, self.stamp, self.archives = read_runtimes()

    # Putting a finished part in place

    def put_in_place(self, made, dest, stamp, line):
        new = dest + ".new"
        remove(new)
        self.making.add(new)
        copy_tree(made, new, line)
        with open(os.path.join(new, "STAMP"), "w", encoding="utf-8") as f:
            f.write(stamp + "\n")
        remove(dest)
        for attempt in range(10):
            try:
                os.rename(new, dest)
                break
            except PermissionError:
                # On Windows a virus scanner may still be reading a new file
                if not WINDOWS or attempt == 9:
                    raise
                time.sleep(0.5)
        self.making.discard(new)

    def tidy(self):
        for new in self.making:
            remove(new)
        remove(self.tmp)

    # Python

    def runtime(self, name, line):
        dest = os.path.join(ROOT, "runtime", name)
        if (read_stamp(dest) == self.stamp
                and os.path.isfile(os.path.join(dest, SYSTEMS[name][2]))):
            return None
        archive_name, expected = self.archives[name]
        work = os.path.join(self.tmp, "runtime-" + name)
        os.makedirs(work)
        if name == self.host and self.opts.host_archive:
            archive = self.opts.host_archive
            how = "copied in"
        else:
            archive = os.path.join(work, archive_name)
            self.download(f"{self.url}/{archive_name}", archive, line, label(name))
            how = f"downloaded {mb(os.path.getsize(archive))} MB"
        line.status("checking, unpacking")
        received = sha256_of(archive)
        if received != expected:
            raise Failed(lambda n: say(
                "The download doesn't match the checksum this version of"
                " Oh-Brother expects, so it wasn't used.",
                f"  expected  {expected}",
                f"  received  {received}",
                "It may have been cut short or changed on the way.",
                kept(n, half_made=False),
                "Try again later. If it happens again, please report it at",
                f"  {issues_page()}"))
        unpacked = os.path.join(work, "unpacked")
        unpack(archive, unpacked)
        self.put_in_place(unpacked, dest, self.stamp, line)
        return how

    def download(self, url, path, line, what):
        curl = find_curl()
        if not curl:
            raise Failed(lambda n: say(
                f"The build downloads with curl, which isn't on this computer. {kept(n)}",
                *run_again("Install curl, then run {} again.",
                           "Install curl, then run this again:")))
        headers, errors = path + ".headers", path + ".errors"
        with open(errors, "w") as err:
            proc = subprocess.Popen(
                [curl, "--fail", "--location", "--silent", "--show-error",
                 "--connect-timeout", "30",
                 # Give up on a download that has stalled for a minute
                 "--speed-limit", "1", "--speed-time", "60",
                 "--dump-header", headers, "--output", path, url],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err)
            try:
                while proc.poll() is None:
                    time.sleep(0.2)
                    got = os.path.getsize(path) if os.path.exists(path) else 0
                    size = content_length(headers)
                    of = f" of {mb(size)}" if size else ""
                    line.status(f"downloading {mb(got) if got else 0}{of} MB",
                                every_second=True)
            finally:
                if proc.poll() is None:   # stopped with Ctrl+C
                    proc.terminate()
                    proc.wait()
        if proc.returncode:
            with open(errors, errors="replace") as f:
                said = f.read().strip() or f"curl stopped with code {proc.returncode}"
            offline = proc.returncode in (5, 6, 7, 28)   # can't resolve, connect, too slow

            def explain(n):
                lines = [f"Couldn't download Python for {what}. curl said:"]
                lines += ["  " + s for s in said.splitlines()[-3:]]
                if offline:
                    lines += ["That's usually no internet connection.", kept(n)]
                    lines += run_again(
                        "Check the connection, then run {} again: what's done is skipped.",
                        "Check the connection, then run this again. What's done is skipped:")
                else:
                    lines += [kept(n), "Try again later. If it happens again,"
                              " please report it at", f"  {issues_page()}"]
                say(*lines)
            raise Failed(explain)

    # Packages

    def shared_packages(self, line):
        dest = os.path.join(ROOT, "vendor", "common")
        stamp = vendor_stamp("requirements.txt", "requirements-build.txt")
        if not self.opts.newest and read_stamp(dest) == stamp:
            return None
        made = os.path.join(self.tmp, "common")
        self.pip(["--target", made, "-r", self.requirements("requirements.txt")],
                 line, "the shared packages")
        # Scripts, and anything else that isn't the packages themselves
        for extra in ("bin", "docs", "tests", "__pycache__"):
            remove(os.path.join(made, extra))
        count = len(installed(made))
        self.put_in_place(made, dest, "newest" if self.opts.newest else stamp, line)
        return f"installed {count} packages"

    def system_packages(self, name, line):
        dest = os.path.join(ROOT, "vendor", name)
        stamp = vendor_stamp("requirements-binary.txt")
        if not self.opts.newest and read_stamp(dest) == stamp:
            return None
        made = os.path.join(self.tmp, "vendor-" + name)
        args = ["--target", made, "--only-binary=:all:", "--implementation", "cp",
                "--python-version", PY_MINOR]
        for tag in SYSTEMS[name][1]:
            args += ["--platform", tag]
        args += ["-r", self.requirements("requirements-binary.txt")]
        self.pip(args, line, f"the packages for {label(name)}")
        names = installed(made)
        self.put_in_place(made, dest, "newest" if self.opts.newest else stamp, line)
        return "installed " + ", ".join(names)

    def requirements(self, name):
        """The file to install from. For --newest, a copy without versions
        or checksums."""
        if not self.opts.newest:
            return os.path.join(ROOT, name)
        path = os.path.join(self.tmp, name)
        if not os.path.exists(path):
            lines = [re.sub(r"==.*$", "", s) for s in read(name).splitlines()
                     if not s.strip().startswith("--hash=")]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        return path

    def pip(self, args, line, what):
        # pip installs only what's listed (--no-deps): each requirements file
        # lists every package it needs, so nothing arrives unchecked.
        command = [sys.executable, "-m", "pip", "install", "--quiet",
                   "--disable-pip-version-check", "--no-input", "--no-deps"]
        if not self.opts.newest:
            # --require-hashes refuses a package with no checksum listed;
            # --build-constraint does the same for what pip fetches to build
            # a package that comes as source only (packbits).
            command += ["--require-hashes", "--build-constraint",
                        os.path.join(ROOT, "requirements-build.txt")]
        line.status("installing")
        log = os.path.join(self.tmp, "pip.log")
        with open(log, "w") as out:
            result = subprocess.run(command + args, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=subprocess.STDOUT)
        if result.returncode:
            with open(log, errors="replace") as f:
                last = [s for s in f.read().splitlines() if s.strip()][-8:]
            # pip may list every version there is on one line
            last = [s if len(s) <= 160 else s[:159] + "…" for s in last]
            raise Failed(lambda n: say(
                f"pip couldn't install {what}. Its last lines:",
                *["  " + s for s in last],
                kept(n, half_made=False),
                "If you've changed a requirements file, see \"Changing a package\""
                " in docs/development.md. Otherwise, try again later."))


def unpack(archive, into):
    """Unpack a runtime without its symbolic links, which FAT32 and exFAT
    drives can't hold. The app uses none of them: about a thousand other
    names for terminal descriptions, and a few in bin/ and lib/ for the files
    beside them. python3 is one, so python3.13, the program it names, takes
    that name instead. Python finds its library from where it is, not from
    its name. Windows' runtime has no links, and keeps python.exe."""

    def keep(member, path):
        if member.issym():
            return None
        member = tarfile.data_filter(member, path)
        if re.fullmatch(r"python/bin/python3\.\d+", member.name):
            member = member.replace(name="python/bin/python3", deep=False)
        return member

    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(into, filter=keep)


def installed(folder):
    """The names of the packages pip put in a folder, as they call themselves,
    in the order of the requirements files."""
    names = []
    for entry in sorted(os.listdir(folder)):
        if entry.endswith(".dist-info"):
            with open(os.path.join(folder, entry, "METADATA"), encoding="utf-8") as f:
                for line in f:
                    if line.startswith("Name:"):
                        name = line[5:].strip()
                        # Pillow calls itself "pillow"
                        names.append(name.capitalize() if name.islower() else name)
                        break
    order = [m.group(1).lower() for m in re.finditer(
        r"^([A-Za-z0-9][A-Za-z0-9._-]*)", read("requirements.txt")
        + read("requirements-binary.txt"), re.M)]

    def place(n):
        key = n.lower().replace("_", "-")
        return order.index(key) if key in order else len(order)
    return sorted(names, key=place)


def vendor_stamp(*files):
    """What vendor/<name>/STAMP says: what it was built from."""
    lines = [f"vendor {VENDOR_FORMAT}, Python {PY_MINOR}"]
    lines += [f"{name} {hashlib.sha256(read(name).encode()).hexdigest()}" for name in files]
    return "\n".join(lines)


def content_length(headers):
    """The size of the file being downloaded, from the last response's
    headers, which curl writes as they arrive. None until they have."""
    try:
        with open(headers, errors="replace") as f:
            sizes = re.findall(r"^content-length:\s*(\d+)", f.read(), re.M | re.I)
    except OSError:
        return None
    return int(sizes[-1]) if sizes and int(sizes[-1]) > 0 else None


def find_curl():
    if WINDOWS:
        # Windows' own, from Windows 10 1803 on, rather than another on PATH
        own = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                           "System32", "curl.exe")
        if os.path.exists(own):
            return own
    return shutil.which("curl")


def read_runtimes():
    url = stamp = None
    archives = {}
    for line in read("runtime.txt").splitlines():
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        if words[0] == "url":
            url = words[1].rstrip("/")
        elif words[0] == "stamp":
            stamp = words[1]
        elif words[0] in SYSTEMS:
            archives[words[0]] = (words[1], words[2].lower())
    return url, stamp, archives


def app_version():
    return re.search(r'^VERSION = "([^"]+)"', read("app/main.py"), re.M).group(1)


def issues_page():
    repo = re.search(r'^REPO = "([^"]+)"', read("app/updates.py"), re.M).group(1)
    return f"https://github.com/{repo}/issues"


def this_system():
    machine = os.uname().machine.lower() if hasattr(os, "uname") else ""
    if WINDOWS:
        arch = os.environ.get("PROCESSOR_ARCHITECTURE", "").lower()
        return "windows-x86_64" if arch in ("amd64", "x86_64") else None
    if sys.platform.startswith("linux"):
        return {"x86_64": "linux-x86_64", "aarch64": "linux-aarch64",
                "arm64": "linux-aarch64"}.get(machine)
    if sys.platform == "darwin":
        return {"arm64": "macos-arm64", "x86_64": "macos-x86_64"}.get(machine)
    return None


# --- Options -----------------------------------------------------------------

USAGE = f"""\
Builds Oh-Brother's folder: Python and the packages, for each system.

  {STARTER}                 Linux x86_64, macOS Apple Silicon and Windows
  {STARTER} --here          this computer only
  {STARTER} --all           all five systems
  {STARTER} --os NAME,NAME  the systems you name, with commas between
  {STARTER} --newest        the newest packages, not the pinned ones

Names: {' '.join(NAMES)}
What's up to date is skipped. See README.md for more."""


class Options:
    here = every = newest = False
    named = None          # from --os
    bare = None           # names given without --os
    host_archive = None   # Python the starter downloaded to run the build
    typed = ()            # the options as given, to say what to run again


def usage_error(message):
    print(message, file=sys.stderr)
    print(f"For the options:  {STARTER} --help", file=sys.stderr)
    sys.exit(2)


def names_in(value):
    names = [n for n in value.split(",") if n]
    for n in names:
        if n not in SYSTEMS:
            usage_error(f"There's no system called {n!r}. The names are:\n  "
                        + " ".join(NAMES))
    return names


def parse(argv):
    opts = Options()
    typed = []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--host-archive" and args:   # from build.sh or build.bat only
            opts.host_archive = args.pop(0)
            continue
        typed.append(a)
        if a in ("-h", "--help"):
            print(USAGE)
            sys.exit(0)
        elif a == "--here":
            opts.here = True
        elif a == "--all":
            opts.every = True
        elif a == "--newest":
            opts.newest = True
        elif a == "--os" or a.startswith("--os="):
            if a == "--os":
                if not args:
                    usage_error("--os needs the names of the systems, with commas between.")
                a = args.pop(0)
                typed.append(a)
            else:
                a = a[5:]
            opts.named = (opts.named or []) + names_in(a)
        elif a.startswith("-"):
            usage_error(f"There's no option {a}.")
        else:
            opts.bare = (opts.bare or []) + names_in(a)
    chosen = sum([opts.here, opts.every, bool(opts.named or opts.bare)])
    if chosen > 1:
        usage_error("Choose one of --here, --all and --os.")
    opts.typed = typed
    return opts


def again():
    if FROM_RUN:
        return LAUNCHER
    return " ".join([STARTER] + list(OPTS.typed))


def run_again(short, long):
    """A sentence saying to run the build again: with the command in it when
    it's short, as  sh build.sh , or else on a line of its own after it."""
    command = again()
    if len(command) <= 24:
        return [short.format(cmd(command))]
    return [long, "  " + command]


OPTS = Options()


# --- Main --------------------------------------------------------------------

def main(argv):
    global LIVE, OPTS
    started = time.monotonic()
    sys.stdout.reconfigure(errors="replace")
    if argv == ["--check"]:   # from run.sh or run.bat only
        return check()

    OPTS = opts = parse(argv)
    if opts.host_archive:
        # build.sh or build.bat printed "Getting Python to run the build: ..."
        # and downloaded it; this ends that line. The marker beside the
        # archive was made as the download started.
        marker = os.path.join(os.path.dirname(opts.host_archive), "started")
        size = f", {mb(os.path.getsize(opts.host_archive))} MB"
        when = (f" · {took(time.time() - os.path.getmtime(marker))}"
                if os.path.exists(marker) else "")
        print(size + when + "\n", flush=True)

    host = this_system()
    if host is None:
        say("This computer isn't one of the systems Oh-Brother can be built on:",
            "  " + " ".join(NAMES))
        return 1
    LIVE = sys.stdout.isatty() and shutil.get_terminal_size().columns >= 72

    if opts.here:
        targets = [host]
    elif opts.every:
        targets = NAMES
    elif opts.named or opts.bare:
        chosen = set((opts.named or []) + (opts.bare or []))
        targets = [n for n in NAMES if n in chosen]
    else:
        targets = DEFAULT

    # What's being built, and for what
    version = app_version()
    if opts.newest:
        say(f"Building Oh-Brother {version} with the newest packages, not the"
            " pinned ones. Their downloads aren't checked against checksums. For:")
    elif targets == [host]:
        print(f"Building Oh-Brother {version} for this computer only:")
    else:
        print(f"Building Oh-Brother {version} for:")
    shown = [label(n) + (" (this computer)" if n == host and targets != [host] else "")
             for n in targets]
    print("  " + ", ".join(shown) + ("" if host in targets else " (not this computer)"))
    if opts.bare:
        print(f"  The same as  {STARTER} --os {','.join(targets)}")
    print()

    build = Build(opts, host)
    steps = ([(f"Python for {label(n)}", lambda line, n=n: build.runtime(n, line))
              for n in targets]
             + [("Shared packages", build.shared_packages)]
             + [(f"Packages for {label(n)}", lambda line, n=n: build.system_packages(n, line))
                for n in targets])
    done = built = 0
    line = None
    try:
        for i, (name, run) in enumerate(steps, 1):
            line = Line(i, len(steps), name)
            result = run(line)
            if result is None:
                line.finish("up to date", timed=False)
            else:
                line.finish(result)
                built += 1
            done += 1
            line = None
    except KeyboardInterrupt:
        if line:
            line.finish("stopped", timed=False)
        build.tidy()
        print()
        finished = (f"Steps 1–{done} are done and kept, and nothing half-made was left."
                    if done > 1 else
                    "Step 1 is done and kept, and nothing half-made was left."
                    if done == 1 else "Nothing half-made was left.")
        say(f"Stopped with Ctrl+C after {took(time.monotonic() - started)}.", finished,
            *run_again("Run {} again to finish: what's done is skipped.",
                       "To finish, run this again. What's done is skipped:"))
        return 130
    except Failed as failure:
        line.finish(f"failed · after {took(time.monotonic() - line.started)}", timed=False)
        build.tidy()
        print()
        failure.explain(done)
        return 1
    except OSError as error:
        if line:
            line.finish(f"failed · after {took(time.monotonic() - line.started)}",
                        timed=False)
        build.tidy()
        print()
        say(f"The build stopped: {error}.", kept(done))
        return 1
    build.tidy()
    os.makedirs(os.path.join(ROOT, "data", "templates"), exist_ok=True)

    # How it ended. The folder may also carry systems this build left out:
    # those that are up to date count among the ones it runs on, and those
    # that aren't get a note. An older build's packages may not work with
    # the new shared ones.
    print()
    total = took(time.monotonic() - started)
    carried = [n for n in NAMES if n not in targets
               and os.path.isdir(os.path.join(ROOT, "runtime", n))]
    behind = [n for n in carried if is_behind(n, build)]
    runs_on = [n for n in NAMES if n in targets or (n in carried and n not in behind)]
    removed = ("The Python that ran the build has been removed."
               if opts.host_archive and host not in targets else "")
    checked = "" if opts.newest else "Every download matched its checksum."
    if built == 0:
        say(f"Nothing to do: everything was up to date ({total}).", removed)
    elif opts.newest:
        say(f"Done in {total}. These are the newest packages: run {cmd(STARTER)}"
            " to put the pinned ones back.", removed)
    elif runs_on == [host]:
        others = [n for n in DEFAULT if n != host]
        everywhere = (STARTER if host in DEFAULT
                      else f"{STARTER} --os {','.join([host] + others)}")
        say(f"Done in {total}. This folder runs on this computer only: {label(host)}.",
            f"To take it to other computers, run {cmd(everywhere)} too. It adds",
            f"{and_list(label(n) for n in others)}.", checked)
    else:
        here = "" if host in runs_on else ", not on this computer"
        say(f"Done in {total}. This folder runs on"
            f" {and_list(label(n) for n in runs_on)}{here}.", removed, checked)
    if built and host in runs_on and not opts.newest and not FROM_RUN:
        say(start_line(runs_on))
    if behind:
        print()
        has, them = ("has", "it") if len(behind) == 1 else ("have", "them")
        say(f"{and_list(label(n) for n in behind)} in this folder still {has} the"
            f" files of an older build. To bring {them} up to date too, run",
            f"  {STARTER} --os {','.join(n for n in NAMES if n in targets or n in behind)}")
    return 0


def start_line(runs_on):
    if WINDOWS:
        others = [label(n) for n in runs_on if not n.startswith("windows")]
        tail = f", or {cmd('sh run.sh')} on {and_list(others)}" if others else ""
        return f"Start it with {cmd('run.bat')} here{tail}."
    tail = f", or {cmd('run.bat')} on Windows" if "windows-x86_64" in runs_on else ""
    return f"Start it with {cmd('sh run.sh')} here{tail}."


def check():
    """For run.sh and run.bat, before they start the app: is this computer's
    part of the folder current? Prints nothing when it is. When it isn't,
    prints what to update, on one line: the systems as --os takes them, a
    space, then what they're called. That's every system the folder
    carries, so that it stays whole, as on a thumbdrive used on several
    computers. Run with the folder's own Python, so the packages' stamps
    name the Python they'd run on. A build with --newest counts as current:
    it was asked for, and is put back by a plain build."""
    host = this_system()
    if host is None:
        return 1
    stamp = read_runtimes()[1]
    runtime = os.path.join(ROOT, "runtime", host)

    def current(folder, *files):
        return read_stamp(os.path.join(ROOT, "vendor", folder)) in (
            vendor_stamp(*files), "newest")

    if (read_stamp(runtime) == stamp
            and os.path.isfile(os.path.join(runtime, SYSTEMS[host][2]))
            and current("common", "requirements.txt", "requirements-build.txt")
            and current(host, "requirements-binary.txt")):
        return 0
    systems = [n for n in NAMES
               if n == host or os.path.isdir(os.path.join(ROOT, "runtime", n))]
    print(",".join(systems), and_list(label(n) for n in systems))
    return 0


def is_behind(name, build):
    runtime = os.path.join(ROOT, "runtime", name)
    if not os.path.isdir(runtime):
        return False
    return (read_stamp(runtime) != build.stamp
            or read_stamp(os.path.join(ROOT, "vendor", name))
            != vendor_stamp("requirements-binary.txt"))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

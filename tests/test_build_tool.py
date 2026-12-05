"""tools/build.py, the build, in a temporary folder. Python's archive comes
from a stand-in for the download site on this machine, and pip only ever
installs small packages made here, so nothing reaches the internet. The
starters, build.sh and build.bat, are only tried with options that stop
before anything is downloaded. Also this folder's own runtime, as the build
left it, and the list of systems each script keeps."""

import base64
import contextlib
import functools
import hashlib
import http.server
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
import zipfile
from unittest import mock

from . import BUILD as build, PLATFORM, ROOT

WINDOWS = os.name == "nt"
HOST = PLATFORM


# --- Stand-ins ---------------------------------------------------------------

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        # Files that may be kept, as a package site's are, so that pip would
        # keep a copy if it kept a cache
        self.send_header("Cache-Control", "max-age=31536000, immutable")
        super().end_headers()


class Site:
    """A stand-in for the download site: the files in a folder, served on
    this machine."""

    def __init__(self, folder):
        handler = functools.partial(QuietHandler, directory=folder)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def make_archive(path, extra=()):
    """A runtime archive as python-build-standalone lays one out, in
    miniature: the program under its versioned name, links to it and to a
    library, and Windows' python.exe."""
    with tarfile.open(path, "w:gz") as tar:
        def add(name, data=b"", mode=0o644, link=None):
            info = tarfile.TarInfo(name)
            info.mode = mode
            if link:
                info.type = tarfile.SYMTYPE
                info.linkname = link
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        add("python/bin/python3.13", b"the program", 0o755)
        add("python/bin/python3", link="python3.13")
        add("python/lib/libpython3.13.so.1.0", b"the library")
        add("python/lib/libpython3.so", link="libpython3.13.so.1.0")
        add("python/python.exe", b"the Windows program", 0o755)
        for name in extra:
            add(name, b"extra")


def make_wheel(folder, name):
    """The smallest package pip will install: one empty module, with the
    files that describe it. A pure-Python wheel suits every system."""
    dist = f"{name}-1.0.dist-info"
    files = {f"{name}.py": b"",
             f"{dist}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n".encode(),
             f"{dist}/WHEEL": b"Wheel-Version: 1.0\nGenerator: test\n"
                              b"Root-Is-Purelib: true\nTag: py3-none-any\n"}

    def digest(data):
        raw = hashlib.sha256(data).digest()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    record = "".join(f"{p},sha256={digest(d)},{len(d)}\n" for p, d in files.items())
    files[f"{dist}/RECORD"] = (record + f"{dist}/RECORD,,\n").encode()
    path = os.path.join(folder, f"{name}-1.0-py3-none-any.whl")
    with zipfile.ZipFile(path, "w") as z:
        for p, data in files.items():
            z.writestr(p, data)
    return path


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_main(args):
    """build.main(args), with what it prints."""
    # Has reconfigure(), as the console does. newline="\n" keeps line breaks
    # as written: on Windows they would otherwise become \r\n, as on screen.
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\n")
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = build.main(args)
        except SystemExit as stop:
            status = stop.code
    out.flush()
    return status, out.buffer.getvalue().decode() + err.getvalue()


def flat(text):
    """Text with its line breaks and runs of spaces made single spaces."""
    return " ".join(text.split())


class BuildCase(unittest.TestCase):
    """A temporary folder for the build to fill, with the files it reads, and
    a site serving a runtime archive for every system."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.root = os.path.join(tmp.name, "folder")
        os.makedirs(os.path.join(self.root, "app"))
        for name in ("requirements.txt", "requirements-build.txt", "requirements-binary.txt"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                self.write(name, f.read())
        self.write("app/main.py", 'VERSION = "9.9.9"\n')
        self.write("app/updates.py", 'REPO = "example/oh-brother"\n')

        self.served = os.path.join(tmp.name, "site")
        os.makedirs(self.served)
        self.archive = os.path.join(self.served, "python.tar.gz")
        make_archive(self.archive)
        self.site = Site(self.served)
        self.addCleanup(self.site.close)
        self.write_runtimes()

        for name, value in (("ROOT", self.root), ("FROM_RUN", False),
                            ("OPTS", build.Options()), ("LIVE", False)):
            patcher = mock.patch.object(build, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # curl straight to the stand-in, whatever proxy the environment names
        patcher = mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, name, text):
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(text)

    def write_runtimes(self, url=None, checksum=None):
        lines = [f"# A test\nurl    {url or self.site.url}\nstamp  test-1\n"]
        lines += [f"{name}  python.tar.gz  {checksum or sha256(self.archive)}"
                  for name in build.NAMES]
        self.write("runtime.txt", "\n".join(lines) + "\n")

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def leftovers(self):
        """Half-made folders, <name>.new, and the build's working folder"""
        found = []
        for top in ("runtime", "vendor"):
            if os.path.isdir(self.path(top)):
                found += [n for n in os.listdir(self.path(top))
                          if n.endswith(".new") or n == "work"]
        return found

    def make_current(self, name):
        """Mark a system's runtime and packages as built by this version."""
        os.makedirs(self.path("runtime", name, *build.SYSTEMS[name][2].split("/")[:-1]),
                    exist_ok=True)
        open(self.path("runtime", name, build.SYSTEMS[name][2]), "w").close()
        self.stamp(("runtime", name), "test-1")
        self.stamp(("vendor", "common"), build.vendor_stamp("common"))
        self.stamp(("vendor", name), build.vendor_stamp(name))

    def stamp(self, parts, text):
        os.makedirs(self.path(*parts), exist_ok=True)
        with open(self.path(*parts, "STAMP"), "w", encoding="utf-8") as f:
            f.write(text + "\n")


def needs_curl(test):
    return unittest.skipUnless(build.find_curl(), "the build downloads with curl")(test)


# --- Unpacking ---------------------------------------------------------------

class Unpack(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def test_no_links_and_python3_is_the_program(self):
        archive = os.path.join(self.tmp, "python.tar.gz")
        make_archive(archive)
        into = os.path.join(self.tmp, "unpacked")
        build.unpack(archive, into)
        links = [os.path.join(d, n) for d, dirs, files in os.walk(into)
                 for n in dirs + files if os.path.islink(os.path.join(d, n))]
        self.assertEqual(links, [])
        with open(os.path.join(into, "python", "bin", "python3"), "rb") as f:
            self.assertEqual(f.read(), b"the program")
        self.assertFalse(os.path.exists(os.path.join(into, "python", "bin", "python3.13")))
        self.assertTrue(os.path.isfile(os.path.join(into, "python", "lib", "libpython3.13.so.1.0")))
        self.assertFalse(os.path.lexists(os.path.join(into, "python", "lib", "libpython3.so")))

    def test_nothing_written_outside_the_folder(self):
        archive = os.path.join(self.tmp, "python.tar.gz")
        make_archive(archive, extra=["../outside.txt"])
        with self.assertRaises(tarfile.FilterError):
            build.unpack(archive, os.path.join(self.tmp, "unpacked"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "outside.txt")))


# --- Python's step -----------------------------------------------------------

class RuntimeStep(BuildCase):

    def step(self, name=None, host_archive=None):
        opts = build.Options()
        opts.host_archive = host_archive
        b = build.Build(opts, HOST)
        try:
            return b.runtime(name or HOST, build.Line(1, 1, "Python"))
        finally:
            b.tidy()

    @needs_curl
    def test_downloaded_checked_and_put_in_place(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.step(), "downloaded 1 MB")
            # The second time, it's up to date
            self.assertIsNone(self.step())
        with open(self.path("runtime", HOST, "STAMP"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "test-1\n")
        self.assertTrue(os.path.isfile(self.path("runtime", HOST, build.SYSTEMS[HOST][2])))
        self.assertEqual(self.leftovers(), [])

    def test_this_computers_from_the_starter(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.step(host_archive=self.archive), "copied in")
        self.assertTrue(os.path.isfile(self.path("runtime", HOST, "STAMP")))

    @needs_curl
    def test_checksum_mismatch_changes_nothing(self):
        self.write_runtimes(checksum="0" * 64)
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(build.Failed) as caught:
                self.step()
        self.assertFalse(os.path.exists(self.path("runtime", HOST)))
        self.assertEqual(self.leftovers(), [])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            caught.exception.explain(0)
        self.assertIn("doesn't match the checksum", out.getvalue())
        self.assertIn("received  " + sha256(self.archive), out.getvalue())
        self.assertIn("https://github.com/example/oh-brother/issues", out.getvalue())

    @needs_curl
    def test_missing_file_is_reported_with_what_curl_said(self):
        os.remove(self.archive)
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(build.Failed) as caught:
                self.step()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            caught.exception.explain(2)
        text = flat(out.getvalue())
        self.assertIn("curl said:", text)
        self.assertIn("404", text)
        self.assertIn("Steps 1–2 are kept", text)
        self.assertIn("please report it at", text)
        self.assertNotIn("no internet", text)

    @needs_curl
    def test_no_connection(self):
        # Nothing listens on port 9 here, as when there's no network
        self.write_runtimes(url="http://127.0.0.1:9")
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(build.Failed) as caught:
                self.step()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            caught.exception.explain(0)
        self.assertIn("That's usually no internet connection.", out.getvalue())

    def test_leftovers_of_a_build_stopped_outright_are_cleared(self):
        os.makedirs(self.path("runtime", "work", "build", HOST))
        self.write("runtime/work/build/pip.log", "from before")
        b = build.Build(build.Options(), HOST)
        self.assertEqual(os.listdir(b.work), [])
        b.tidy()
        self.assertEqual(self.leftovers(), [])


# --- The whole build, with the packages stood in for -------------------------

@needs_curl
class WholeBuild(BuildCase):

    def setUp(self):
        super().setUp()
        for method, result in (("shared_packages", "installed 12 packages"),
                               ("system_packages", "installed Pillow, MarkupSafe")):
            patcher = mock.patch.object(build.Build, method, return_value=result)
            self.addCleanup(patcher.stop)
            setattr(self, method, patcher.start())

    def built(self):
        return [n for n in build.NAMES if os.path.isdir(self.path("runtime", n))]

    def test_this_computer_only(self):
        status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        label = build.label(HOST)
        self.assertIn("Building Oh-Brother 9.9.9 for this computer only:\n  " + label, out)
        self.assertIn(f" 1/3  Python for {label} ", out)
        self.assertIn("downloaded 1 MB · ", out)
        self.assertIn(" 2/3  Shared packages ", out)
        text = flat(out)
        self.assertIn(f"This folder runs on this computer only: {label}.", text)
        self.assertIn("Every download matched its checksum.", text)
        self.assertIn(f"Start it with {build.LAUNCHER} here.", text)
        self.assertEqual(self.built(), [HOST])
        self.assertFalse(os.path.exists(self.path("data")))   # the app's, not the build's
        self.assertEqual(self.leftovers(), [])

    def test_plain_build_makes_the_default_systems(self):
        with mock.patch.object(build, "this_system", return_value="linux-x86_64"):
            status, out = run_main([])
        self.assertEqual(status, 0, out)
        self.assertIn("Building Oh-Brother 9.9.9 for the default systems:\n"
                      "  Linux x86_64 (this computer), macOS Apple Silicon, Windows\n", out)
        self.assertIn(" 7/7  Packages for Windows ", out)
        self.assertEqual(self.built(), build.DEFAULT)
        self.assertIn("This folder runs on Linux x86_64, macOS Apple Silicon and Windows.",
                      flat(out))

    def test_plain_build_adds_a_computer_with_extended_support(self):
        with mock.patch.object(build, "this_system", return_value="linux-aarch64"):
            status, out = run_main([])
        self.assertEqual(status, 0, out)
        self.assertIn("for the default systems and this computer:\n", out)
        self.assertIn("Linux x86_64, Linux ARM (this computer), macOS Apple Silicon,"
                      " Windows", flat(out))
        self.assertEqual(self.built(), ["linux-x86_64", "linux-aarch64", "macos-arm64",
                                        "windows-x86_64"])

    def test_all_five(self):
        status, out = run_main(["--all"])
        self.assertEqual(status, 0, out)
        self.assertIn("for the default systems and extended support:", out)
        self.assertEqual(self.built(), build.NAMES)
        # The list is wrapped between names
        head = out.split("\n\n")[0].splitlines()[1:]
        self.assertEqual(len(head), 2, out)
        for line in head:
            self.assertLessEqual(len(line), build.WIDTH)
            self.assertTrue(line.startswith("  "))

    def test_from_run_leaves_out_how_to_start(self):
        with mock.patch.object(build, "FROM_RUN", True):
            status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        self.assertNotIn("Start it with", out)

    def test_nothing_to_do(self):
        self.make_current(HOST)
        self.shared_packages.return_value = None
        self.system_packages.return_value = None
        status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        self.assertIn("Python for", out)
        self.assertIn("up to date", out)
        self.assertIn("Nothing to do: everything was up to date", out)
        self.assertNotIn("Start it with", out)

    def test_ctrl_c_keeps_what_is_done(self):
        self.shared_packages.side_effect = KeyboardInterrupt
        status, out = run_main(["--here"])
        self.assertEqual(status, 130, out)
        self.assertIn("Shared packages ........", out)
        self.assertIn("stopped", out)
        text = flat(out)
        self.assertIn("Step 1 is kept, and nothing half-made was left.", text)
        self.assertIn(f"Run {build.STARTER} --here again to finish", text)
        self.assertTrue(os.path.isfile(self.path("runtime", HOST, "STAMP")))
        self.assertEqual(self.leftovers(), [])

    def test_ctrl_c_from_run_says_to_run_it_again(self):
        self.shared_packages.side_effect = KeyboardInterrupt
        with mock.patch.object(build, "FROM_RUN", True):
            status, out = run_main(["--here"])
        self.assertEqual(status, 130, out)
        self.assertIn(f"Run {build.LAUNCHER} again to finish", flat(out))

    def test_checksum_mismatch(self):
        self.write_runtimes(checksum="0" * 64)
        status, out = run_main(["--here"])
        self.assertEqual(status, 1, out)
        self.assertIn("failed · after", out)
        self.assertIn("doesn't match the checksum", out)
        self.assertFalse(os.path.exists(self.path("runtime", HOST)))
        self.assertEqual(self.leftovers(), [])

    def test_names_without_os(self):
        status, out = run_main([HOST])
        self.assertEqual(status, 0, out)
        self.assertIn(f"The same as  {build.STARTER} --os {HOST}", out)

    def test_systems_left_behind_get_a_note(self):
        other = next(n for n in build.NAMES if n != HOST)
        self.make_current(other)
        self.stamp(("vendor", other), "an older build")
        status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        text = flat(out)
        self.assertIn(f"{build.label(other)} in this folder still has the files of an older build", text)
        wanted = ",".join(n for n in build.NAMES if n in (HOST, other))
        self.assertIn(f"{build.STARTER} --os {wanted}", out)

    def test_newest_packages_carried_count_as_current(self):
        other = next(n for n in build.NAMES if n != HOST)
        self.make_current(other)
        self.stamp(("vendor", other), "newest")
        status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        self.assertNotIn("older build", out)
        self.assertIn(build.label(other), flat(out).split("This folder runs on")[1])


# --- The whole build, with real packages -------------------------------------

@needs_curl
class EverythingInTheFolder(BuildCase):
    """A whole build, pip and all, with home, cache, configuration and
    temporary folders all pointed at one that has to stay empty. pip
    installs two packages made here, from the stand-in site, and looks
    nowhere else for them. pip removes its temporary files when it's done,
    so where it's told to put them is checked too: in the folder, where a
    build stopped outright leaves them for the next to clear."""

    def test_nothing_outside_the_folder_and_data_left_alone(self):
        wheels = os.path.join(self.served, "wheels")
        os.makedirs(wheels)
        common = make_wheel(wheels, "commonpkg")
        binary = make_wheel(wheels, "systempkg")
        self.write("requirements.txt", f"commonpkg==1.0 --hash=sha256:{sha256(common)}\n")
        self.write("requirements-binary.txt", f"systempkg==1.0 --hash=sha256:{sha256(binary)}\n")
        self.write("requirements-build.txt", "# nothing to build\n")
        os.makedirs(self.path("data", "templates"))
        self.write("data/templates/mine.json", '{"elements": []}\n')

        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        # pip keeps what it downloads over HTTPS, as from PyPI, or from a
        # host it's told to trust, as the stand-in is here
        env = {"PIP_NO_INDEX": "1", "PIP_FIND_LINKS": self.site.url + "/wheels/",
               "PIP_TRUSTED_HOST": "127.0.0.1", "PIP_CONFIG_FILE": os.devnull}
        for name in ("HOME", "USERPROFILE", "XDG_CACHE_HOME", "XDG_CONFIG_HOME",
                     "LOCALAPPDATA", "APPDATA", "TMPDIR", "TEMP", "TMP"):
            env[name] = outside
        # pip runs rustc --version, where Rust is installed, for the user agent
        # it sends. With rustup, as on GitHub's runners, rustc makes rustup's
        # folder in a home folder that has none, so pip isn't shown it here
        # (docs/development.md, "How the build works").
        env["PATH"] = os.pathsep.join(
            d for d in os.environ.get("PATH", "").split(os.pathsep)
            if not shutil.which("rustc", path=d))
        told = []
        run = subprocess.run

        def noted(command, **kwargs):
            told.append({k: kwargs.get("env", os.environ).get(k)
                         for k in ("TMPDIR", "TEMP", "TMP", "PIP_NO_CACHE_DIR")})
            return run(command, **kwargs)
        with mock.patch.dict(os.environ, env), mock.patch.object(build.subprocess, "run", noted):
            status, out = run_main(["--here"])
        self.assertEqual(status, 0, out)
        # Also what pip passes on to the pip it starts to build a package
        # that comes as source only, such as packbits: these packages don't
        # need that, so it isn't seen here
        work = self.path("runtime", "work", "build")
        self.assertEqual(told, [{"TMPDIR": work, "TEMP": work, "TMP": work,
                                 "PIP_NO_CACHE_DIR": "1"}] * 2)
        self.assertIn("installed 1 packages", out)
        self.assertIn("installed Systempkg", out)
        self.assertTrue(os.path.isfile(self.path("vendor", "common", "commonpkg.py")))
        self.assertTrue(os.path.isfile(self.path("vendor", HOST, "systempkg.py")))

        written = [os.path.join(d, n) for d, dirs, files in os.walk(outside)
                   for n in dirs + files]
        self.assertEqual(written, [])
        self.assertEqual(sorted(os.listdir(self.path("data"))), ["templates"])
        self.assertEqual(os.listdir(self.path("data", "templates")), ["mine.json"])
        with open(self.path("data", "templates", "mine.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"elements": []}\n')
        self.assertEqual(self.leftovers(), [])


# --- pip ---------------------------------------------------------------------

class Pip(BuildCase):

    def test_failure_shows_its_last_lines(self):
        # --no-index: pip looks nowhere but here, and finds nothing
        b = build.Build(build.Options(), HOST)
        self.addCleanup(b.tidy)
        with self.assertRaises(build.Failed) as caught:
            b.pip(["--no-index", "--target", os.path.join(b.work, "out"), "no-such-package"],
                  build.Line(1, 1, "Packages"), "the test packages")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            caught.exception.explain(1)
        self.assertIn("pip couldn't install the test packages. Its last lines:", out.getvalue())
        self.assertIn("Step 1 is kept, and nothing half-made was left.", out.getvalue())


# --- run.sh and run.bat's check ----------------------------------------------

class Check(BuildCase):

    def check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(build.check(), 0)
        return out.getvalue()

    def test_new_folder(self):
        self.assertEqual(self.check(), f"{HOST} {build.label(HOST)}\n")

    def test_current(self):
        self.make_current(HOST)
        self.assertEqual(self.check(), "")

    def test_newest_counts_as_current(self):
        self.make_current(HOST)
        self.stamp(("vendor", "common"), "newest")
        self.assertEqual(self.check(), "")

    def test_older_packages(self):
        self.make_current(HOST)
        self.stamp(("vendor", HOST), "an older build")
        self.assertEqual(self.check(), f"{HOST} {build.label(HOST)}\n")

    def test_older_python(self):
        self.make_current(HOST)
        self.stamp(("runtime", HOST), "an older Python")
        self.assertNotEqual(self.check(), "")

    def test_every_system_the_folder_carries(self):
        other = next(n for n in build.NAMES if n != HOST)
        self.make_current(HOST)
        self.make_current(other)
        self.stamp(("vendor", "common"), "an older build")
        both = [n for n in build.NAMES if n in (HOST, other)]
        self.assertEqual(self.check(), ",".join(both) + " "
                         + build.and_list(build.label(n) for n in both) + "\n")


# --- Options and words -------------------------------------------------------

class Parsing(unittest.TestCase):

    def parse(self, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                return build.parse(args), err.getvalue()
            except SystemExit as stop:
                return stop.code, err.getvalue()

    def test_os(self):
        opts, _ = self.parse("--os", "windows-x86_64,linux-x86_64")
        self.assertEqual(opts.named, ["windows-x86_64", "linux-x86_64"])
        opts, _ = self.parse("--os=macos-arm64", "--newest")
        self.assertEqual(opts.named, ["macos-arm64"])
        self.assertTrue(opts.newest)

    def test_names_without_os(self):
        opts, _ = self.parse("linux-aarch64")
        self.assertEqual(opts.bare, ["linux-aarch64"])

    def test_the_starters_archive_isnt_repeated_to_the_user(self):
        opts, _ = self.parse("--host-archive", "/tmp/python.tar.gz", "--here")
        self.assertEqual(opts.host_archive, "/tmp/python.tar.gz")
        self.assertEqual(opts.typed, ["--here"])

    def test_mistakes(self):
        for args, said in ((["--here", "--all"], "Choose one of --here, --all and --os."),
                           (["--nope"], "There's no option --nope."),
                           (["--os", "plan9"], "There's no system called 'plan9'"),
                           (["--os"], "--os needs the names")):
            status, err = self.parse(*args)
            self.assertEqual(status, 2, args)
            self.assertIn(said, err)
            self.assertIn("For the options:", err)

    def test_help(self):
        status, _ = self.parse("--help")
        self.assertEqual(status, 0)
        # Each option's words start in one column, and the lines fit
        lines = build.usage().splitlines()
        options = [s for s in lines if s.startswith(f"  {build.STARTER}")]
        self.assertEqual(len(options), 5)
        self.assertEqual(len({len(s) - len(s[2:].split("  ", 1)[1].lstrip()) for s in options}), 1)
        for line in lines:
            if not line.startswith("Names:"):
                self.assertLessEqual(len(line), build.WIDTH, line)


class Words(unittest.TestCase):

    def test_took(self):
        self.assertEqual(build.took(5.4), "5 s")
        self.assertEqual(build.took(65), "1 min 5 s")

    def test_kept(self):
        self.assertEqual(build.kept(0), "Nothing half-made was left.")
        self.assertEqual(build.kept(1), "Step 1 is kept, and nothing half-made was left.")
        self.assertEqual(build.kept(3, half_made=False), "Steps 1–3 are kept.")

    def test_and_list(self):
        self.assertEqual(build.and_list(["A"]), "A")
        self.assertEqual(build.and_list(["A", "B", "C"]), "A, B and C")

    def test_commands_are_never_split(self):
        command = "sh build.sh --os linux-aarch64,linux-x86_64,macos-arm64,windows-x86_64"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            build.say("Done in 5 s. This folder runs on this computer only: Linux ARM.",
                      f"To take it to other computers, run {build.cmd(command)} too.")
        lines = out.getvalue().splitlines()
        self.assertTrue(any(command in line for line in lines), lines)
        for line in lines:
            if command not in line:
                self.assertLessEqual(len(line), build.WIDTH)

    def test_run_again(self):
        with mock.patch.object(build, "OPTS", build.Options()), \
                mock.patch.object(build, "FROM_RUN", False):
            build.OPTS.typed = ["--here"]
            self.assertEqual(build.run_again("Run {} again.", "Run this again:"),
                             [f"Run {build.cmd(build.STARTER + ' --here')} again."])
            build.OPTS.typed = ["--os", "linux-x86_64,macos-arm64,windows-x86_64"]
            self.assertEqual(build.run_again("Run {} again.", "Run this again:"),
                             ["Run this again:", "  " + build.again()])

    def test_installed_names_in_requirements_order(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("MarkupSafe", "pillow"):
                os.makedirs(os.path.join(folder, f"{name}-1.dist-info"))
                with open(os.path.join(folder, f"{name}-1.dist-info", "METADATA"), "w") as f:
                    f.write(f"Metadata-Version: 2.1\nName: {name}\n")
            self.assertEqual(build.installed(folder), ["Pillow", "MarkupSafe"])


# --- The starters ------------------------------------------------------------

def folder_is_current():
    """Whether this folder's Python is the one runtime.txt names, so the
    starters run the build with it and download nothing."""
    with open(os.path.join(ROOT, "runtime.txt"), encoding="utf-8") as f:
        stamp = next(s.split()[1] for s in f if s.startswith("stamp"))
    try:
        with open(os.path.join(ROOT, "runtime", PLATFORM, "STAMP"), encoding="utf-8") as f:
            return f.read().strip() == stamp
    except OSError:
        return False


@unittest.skipUnless(folder_is_current(), "the starter would download Python first")
class Starter(unittest.TestCase):
    """build.sh, or build.bat on Windows, running the build with this
    folder's Python and passing its options on."""

    def start(self, *args):
        starter = (["cmd", "/c", os.path.join(ROOT, "build.bat")] if WINDOWS
                   else ["sh", os.path.join(ROOT, "build.sh")])
        # No input: build.bat waits for a key when it thinks it was double-clicked
        result = subprocess.run([*starter, *args], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=60)
        return result.returncode, result.stdout + result.stderr

    def test_help(self):
        status, out = self.start("--help")
        self.assertEqual(status, 0, out)
        self.assertIn("--here", out)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "runtime", "work")))

    def test_mistake(self):
        status, out = self.start("--nonsense")
        self.assertEqual(status, 2, out)
        self.assertIn("There's no option --nonsense.", out)


# --- This folder's runtime ---------------------------------------------------

class ThisFolder(unittest.TestCase):
    """This system's runtime in runtime/<system>, as the build left it."""

    def setUp(self):
        self.runtime = os.path.join(ROOT, "runtime", PLATFORM)

    def test_no_symbolic_links(self):
        links = []
        for folder, dirs, files in os.walk(self.runtime):
            for name in dirs + files:
                path = os.path.join(folder, name)
                if os.path.islink(path):
                    links.append(os.path.relpath(path, self.runtime))
        self.assertEqual(links[:5], [], f"{len(links)} symbolic links in runtime/{PLATFORM}")

    @unittest.skipIf(WINDOWS, "Windows' runtime has python.exe, and never had links")
    def test_python3_is_the_program_itself(self):
        # run.sh and test.sh start python/bin/python3, which upstream is a
        # link to python3.13. The build renames python3.13 instead.
        bin_dir = os.path.join(self.runtime, "python", "bin")
        path = os.path.join(bin_dir, "python3")
        self.assertFalse(os.path.islink(path))
        self.assertTrue(os.path.isfile(path))
        # Renamed, not copied: a copy would add about 30 MB
        versioned = "python{}.{}".format(*sys.version_info[:2])
        self.assertFalse(os.path.exists(os.path.join(bin_dir, versioned)))


# --- Every script's list of systems ------------------------------------------

def uname_cases(script):
    """What a shell script's case on uname sets: {pattern: {name: value}}.
    Only the lines that set PLAT."""
    with open(os.path.join(ROOT, script), encoding="utf-8") as f:
        text = f.read()
    found = {}
    for m in re.finditer(r"^\s+(\S+)\)\s+(PLAT=.*?);;", text, re.M):
        found[m.group(1)] = {k: v.strip('"') for k, v in
                             re.findall(r'(\w+)=("[^"]*"|[^;\s]+)', m.group(2))}
    return found


class Systems(unittest.TestCase):
    """The scripts each keep a list of the systems, as build.py does, since
    they run before any Python does. The lists have to agree."""

    def test_shell_scripts(self):
        built = uname_cases("build.sh")
        self.assertEqual(sorted(v["PLAT"] for v in built.values()), sorted(build.NAMES))
        for pattern, values in built.items():
            self.assertEqual(values["NAME"], build.label(values["PLAT"]), pattern)
        # Each pattern means the same system in every script
        for script in ("run.sh", "test.sh"):
            for pattern, values in uname_cases(script).items():
                self.assertEqual(values["PLAT"], built[pattern]["PLAT"], (script, pattern))
        self.assertEqual(uname_cases("test.sh").keys(), built.keys())
        self.assertEqual(sorted(v["PLAT"] for v in uname_cases("run.sh").values()),
                         sorted(n for n in build.NAMES if n != "windows-x86_64"))

    def test_uname_names_match_the_build(self):
        # The patterns' operating systems and machines, as build.py's
        # this_system() reads them
        oses = {"Linux": "linux", "Darwin": "macos"}
        machines = {"x86_64": "x86_64", "aarch64": "aarch64", "arm64": None}
        for pattern, values in uname_cases("build.sh").items():
            for alternative in pattern.split("|"):
                system, machine = alternative.split("-")
                if system not in oses:
                    continue   # Git Bash on Windows
                arch = machines[machine] or ("aarch64" if system == "Linux" else "arm64")
                self.assertEqual(values["PLAT"], f"{oses[system]}-{arch}", alternative)

    def test_extended_support_in_run_sh(self):
        with open(os.path.join(ROOT, "run.sh"), encoding="utf-8") as f:
            pattern = re.search(r"^\s+(\S+)\) FIRST=", f.read(), re.M).group(1)
        self.assertEqual(sorted(pattern.split("|")), sorted(build.EXTENDED))

    def test_batch_files_and_runtimes(self):
        for script in ("run.bat", "build.bat"):
            with open(os.path.join(ROOT, script), encoding="utf-8") as f:
                self.assertIn('set "PLAT=windows-x86_64"', f.read(), script)
        with open(os.path.join(ROOT, "runtime.txt"), encoding="utf-8") as f:
            listed = [s.split()[0] for s in f if s.split() and s.split()[0] in build.SYSTEMS]
        self.assertEqual(sorted(listed), sorted(build.NAMES))
        self.assertEqual(sorted(build.DEFAULT + build.EXTENDED), sorted(build.NAMES))

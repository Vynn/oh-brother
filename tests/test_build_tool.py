"""tools/build.py, the build, in a temporary folder. Python's archive comes
from a stand-in for the download site on this machine, and pip is never
asked to download anything, so nothing here reaches the internet. The
starters, build.sh and build.bat, are only tried with options that stop
before anything is downloaded."""

import contextlib
import functools
import hashlib
import http.server
import importlib.util
import io
import os
import shutil
import subprocess
import tarfile
import tempfile
import threading
import unittest
from unittest import mock

from . import PLATFORM, ROOT

WINDOWS = os.name == "nt"

spec = importlib.util.spec_from_file_location(
    "oh_brother_build", os.path.join(ROOT, "tools", "build.py"))
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

HOST = build.this_system()


# --- Stand-ins ---------------------------------------------------------------

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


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


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_main(args):
    """build.main(args), with what it prints."""
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")   # has reconfigure()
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


@unittest.skipIf(HOST is None, "the build doesn't know this system")
class BuildCase(unittest.TestCase):
    """A temporary folder for the build to fill, with the files it reads, and
    a site serving a runtime archive for every system."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "folder")
        os.makedirs(os.path.join(self.root, "app"))
        for name in ("requirements.txt", "requirements-build.txt", "requirements-binary.txt"):
            shutil.copy(os.path.join(ROOT, name), self.root)
        with open(os.path.join(self.root, "app", "main.py"), "w", encoding="utf-8") as f:
            f.write('VERSION = "9.9.9"\n')
        with open(os.path.join(self.root, "app", "updates.py"), "w", encoding="utf-8") as f:
            f.write('REPO = "example/oh-brother"\n')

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

    def write_runtimes(self, url=None, checksum=None):
        with open(os.path.join(self.root, "runtime.txt"), "w", encoding="utf-8") as f:
            f.write(f"# A test\nurl    {url or self.site.url}\nstamp  test-1\n\n")
            for name in build.NAMES:
                f.write(f"{name}  python.tar.gz  {checksum or sha256(self.archive)}\n")

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def leftovers(self):
        """Half-made folders: <name>.new"""
        found = []
        for top in ("runtime", "vendor"):
            if os.path.isdir(self.path(top)):
                found += [n for n in os.listdir(self.path(top)) if n.endswith(".new")]
        return found

    def make_current(self, name):
        """Mark a system's runtime and packages as built by this version."""
        os.makedirs(self.path("runtime", name, *build.SYSTEMS[name][2].split("/")[:-1]),
                    exist_ok=True)
        open(self.path("runtime", name, build.SYSTEMS[name][2]), "w").close()
        self.stamp(("runtime", name), "test-1")
        self.stamp(("vendor", "common"),
                   build.vendor_stamp("requirements.txt", "requirements-build.txt"))
        self.stamp(("vendor", name), build.vendor_stamp("requirements-binary.txt"))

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
        self.addCleanup(b.tidy)
        return b.runtime(name or HOST, build.Line(1, 1, "Python"))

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
        self.assertTrue(os.path.isdir(self.path("data", "templates")))
        self.assertEqual(self.leftovers(), [])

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
        self.assertIn("Step 1 is done and kept, and nothing half-made was left.", text)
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


# --- pip ---------------------------------------------------------------------

class Pip(BuildCase):

    def test_failure_shows_its_last_lines(self):
        # --no-index: pip looks nowhere but here, and finds nothing
        b = build.Build(build.Options(), HOST)
        self.addCleanup(b.tidy)
        with self.assertRaises(build.Failed) as caught:
            b.pip(["--no-index", "--target", os.path.join(b.tmp, "out"), "no-such-package"],
                  build.Line(1, 1, "Packages"), "the test packages")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            caught.exception.explain(1)
        self.assertIn("pip couldn't install the test packages. Its last lines:", out.getvalue())
        self.assertIn("Step 1 is kept.", out.getvalue())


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

    def test_mistake(self):
        status, out = self.start("--nonsense")
        self.assertEqual(status, 2, out)
        self.assertIn("There's no option --nonsense.", out)

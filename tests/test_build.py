"""The portable folder as build.sh leaves it."""

import os
import sys
import unittest

from . import PLATFORM, ROOT

WINDOWS = os.name == "nt"


class Runtime(unittest.TestCase):
    """This system's runtime, in runtime/<platform>."""

    def setUp(self):
        self.runtime = os.path.join(ROOT, "runtime", PLATFORM)

    def test_no_symbolic_links(self):
        # FAT32 and exFAT drives can't hold them, so build.sh removes them
        links = []
        for folder, dirs, files in os.walk(self.runtime):
            for name in dirs + files:
                path = os.path.join(folder, name)
                if os.path.islink(path):
                    links.append(os.path.relpath(path, self.runtime))
        self.assertEqual(links[:5], [],
                         f"{len(links)} symbolic links in runtime/{PLATFORM}. "
                         "A runtime unpacked before 0.7.1 still has them: run sh build.sh")

    @unittest.skipIf(WINDOWS, "Windows' runtime has python.exe, and never had links")
    def test_python3_is_the_program_itself(self):
        # run.sh and test.sh start python/bin/python3, which used to be a link
        # to python3.13 and is now that program, renamed
        bin_dir = os.path.join(self.runtime, "python", "bin")
        path = os.path.join(bin_dir, "python3")
        self.assertFalse(os.path.islink(path))
        self.assertTrue(os.path.isfile(path))
        # Renamed, not copied: a copy would add about 30 MB
        versioned = "python{}.{}".format(*sys.version_info[:2])
        self.assertFalse(os.path.exists(os.path.join(bin_dir, versioned)))

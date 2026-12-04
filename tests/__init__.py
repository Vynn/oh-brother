"""Server-side tests, using only unittest. Run them with:  sh test.sh

Like main.py, this sets up sys.path itself, since the tests run under
python -I: the app folder, then vendor/<platform>, then vendor/common.
"""

import importlib.util
import os
import platform
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The build, tools/build.py, which names this system as the scripts do.
# Loaded from its file, since tools/ isn't a package.
_spec = importlib.util.spec_from_file_location(
    "oh_brother_build", os.path.join(ROOT, "tools", "build.py"))
BUILD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BUILD)

PLATFORM = BUILD.this_system()
if not PLATFORM:
    raise SystemExit(f"Unsupported system: {platform.system()}-{platform.machine()}")

sys.path[:0] = [os.path.join(ROOT, "app"),
                os.path.join(ROOT, "vendor", PLATFORM),
                os.path.join(ROOT, "vendor", "common")]

# Tests never reach GitHub. Those of the update check use a stand-in of their
# own; any other that set off a check would get a refusal from this machine,
# on a port nothing listens on.
import updates   # noqa: E402 (needs the path above)

updates.RELEASES_URL = "http://127.0.0.1:9/releases"

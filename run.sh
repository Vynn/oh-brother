#!/bin/sh
# Oh-Brother launcher. Start with:  sh run.sh   (works even without exec bits)
# Extra options are passed through, e.g.  sh run.sh --lan --no-browser
#
# Uses the Python in runtime/<system>. Settings and templates stay in the
# data folder beside this file.
#
# On first run, when the folder isn't built for this computer, it offers to
# build it: for the default systems, for this computer only, or for the
# default systems and extended support. When this version needs newer
# packages than the folder has, it offers to update every system the folder
# carries. Enter means the first choice, or yes. Started without a
# terminal, where nobody could answer, it says what to run and stops.

set -eu

HERE=$(cd "$(dirname "$0")" && pwd)

# What building on first run downloads, in MB, rounded up: Python, Pillow
# and the shared packages. ONLY for this computer only; DEFAULT for the
# default systems, and this computer when it has extended support; ALL for
# all five. DISK and ALL_DISK: what the default systems and all five take
# up once built, rounded. Check them when runtime.txt or Pillow changes:
# see "Changing a package" in docs/development.md.
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)               PLAT=linux-x86_64;  ONLY=45; DEFAULT=105; DISK=300 ;;
    Linux-aarch64|Linux-arm64)  PLAT=linux-aarch64; ONLY=40; DEFAULT=140; DISK=410 ;;
    Darwin-arm64)               PLAT=macos-arm64;   ONLY=35; DEFAULT=105; DISK=300 ;;
    Darwin-x86_64)              PLAT=macos-x86_64;  ONLY=35; DEFAULT=135; DISK=380 ;;
    *) echo "Unsupported system: $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac
ALL=170
ALL_DISK=500

PY="$HERE/runtime/$PLAT/python/bin/python3"

# Ctrl+C during a build: the build says what it kept, then this stops too
trap 'exit 130' INT

# The folder's Python has to start here. It doesn't where the drive won't
# run programs, as thumbdrives often won't.
check_python() {
    if ! "$PY" -c "" 2>/dev/null; then
        echo "The Python in this folder didn't start. If the folder is on a drive" >&2
        echo "that doesn't allow running programs, as thumbdrives often don't," >&2
        echo "copy the whole folder to this computer's disk and start it there." >&2
        exit 1
    fi
}

# Whether the folder needs building first, and with what options. A folder
# without this computer's Python is new here. Otherwise build.py --check
# says whether this computer's part is current: it prints nothing when it
# is, or else the systems to update, a space, then what they're called. If
# the check itself fails, the app starts as it would have before 0.8.
STATE=""
BUILD=""
if [ ! -f "$PY" ]; then
    STATE=new
else
    check_python
    SYSTEMS=$("$PY" -I "$HERE/tools/build.py" --check 2>/dev/null) || SYSTEMS=""
    if [ -n "$SYSTEMS" ]; then
        STATE=old
        NAMES=${SYSTEMS#* }
        case ${SYSTEMS%% *} in
            "$PLAT") BUILD=--here ;;
            *)       BUILD="--os ${SYSTEMS%% *}" ;;
        esac
    fi
fi

if [ -n "$STATE" ]; then
    if ! { [ -t 0 ] && [ -t 1 ]; }; then
        if [ "$STATE" = new ]; then
            echo "Oh-Brother isn't built for this computer yet." >&2
            echo "Run  sh run.sh  in a terminal to build it." >&2
        else
            echo "This version of Oh-Brother needs newer packages than this folder has." >&2
            echo "Run  sh run.sh  in a terminal to update it." >&2
        fi
        exit 1
    fi

    ANSWER=""
    if [ "$STATE" = new ]; then
        # The first choice names this computer when it has extended support
        case $PLAT in
            linux-aarch64|macos-x86_64) FIRST="The default systems, Linux x86_64, macOS Apple Silicon and
     Windows, and this computer. Downloads about $DEFAULT MB; about
     $DISK MB on disk." ;;
            *) FIRST="The default systems: Linux x86_64, macOS Apple Silicon and
     Windows. Downloads about $DEFAULT MB; about $DISK MB on disk." ;;
        esac
        cat <<EOF
Oh-Brother isn't built for this computer yet. Build it for:
  1  $FIRST
  2  This computer only. Downloads about $ONLY MB.
  3  The default systems and extended support: Linux ARM and macOS
     Intel too. Downloads about $ALL MB; about $ALL_DISK MB on disk.
EOF
        printf 'It takes a minute or so. Build for 1, 2 or 3? [1/2/3/n, Enter for 1] '
        read -r ANSWER || true
        case $ANSWER in
            ""|1) ;;
            2) BUILD=--here ;;
            3) BUILD=--all ;;
            *)
                echo "Not built. To choose again:  sh run.sh"
                echo "For the build's options:  sh build.sh --help"
                exit 1 ;;
        esac
    else
        echo "This version of Oh-Brother needs newer packages than this folder has."
        if [ "$BUILD" = --here ]; then
            echo "Updating downloads what's changed."
        else
            echo "Updating downloads what's changed, for each system the folder carries:"
            echo "$NAMES."
        fi
        printf 'Update it now? [Y/n] '
        read -r ANSWER || true
        case $ANSWER in
            ""|y|Y|yes|Yes|YES) ;;
            *)
                if [ "$BUILD" = --here ]; then
                    echo "Not updated. To update it later:  sh build.sh --here"
                else
                    echo "Not updated. To update it later:"
                    echo "  sh build.sh $BUILD"
                fi
                exit 1 ;;
        esac
    fi
    echo

    # BUILD is options, split into words on purpose, or none for the
    # default systems. A failed build has said why; its status is this
    # script's.
    # shellcheck disable=SC2086
    OH_BROTHER_FROM_RUN=1 sh "$HERE/build.sh" $BUILD || exit
    echo
    check_python
fi

# -I: isolated mode (ignore host PYTHONPATH, user site-packages, etc.).
# Python keeps the code it compiles in __pycache__ folders beside the code,
# here in the folder, so later starts are quicker.
exec "$PY" -I "$HERE/app/main.py" --platform "$PLAT" --data "$HERE/data" "$@"

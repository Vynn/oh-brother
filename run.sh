#!/bin/sh
# Oh-Brother launcher. Start with:  sh run.sh   (works even without exec bits)
# Extra options are passed through, e.g.  sh run.sh --lan --no-browser
#
# Uses the Python in runtime/<system>. If the drive does not allow running
# programs (FAT32/exFAT are often mounted that way), the runtime is copied
# once to ~/.cache/oh-brother and run from there. Data stays here.
#
# On first run, when the folder isn't built for this computer, it offers to
# build it, for this computer only. When this version needs newer packages
# than the folder has, it offers to update every system the folder carries.
# Enter means yes. Started without a terminal, where nobody could answer, it
# says what to run and stops.

set -eu

HERE=$(cd "$(dirname "$0")" && pwd)

# NAME as the build calls it. SIZE: about what building for this computer
# downloads, in MB: Python, Pillow and the shared packages, rounded up.
# Check it when runtime.txt or Pillow changes.
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)               PLAT=linux-x86_64;  NAME="Linux x86_64";        SIZE=45 ;;
    Linux-aarch64|Linux-arm64)  PLAT=linux-aarch64; NAME="Linux ARM";           SIZE=40 ;;
    Darwin-arm64)               PLAT=macos-arm64;   NAME="macOS Apple Silicon"; SIZE=35 ;;
    Darwin-x86_64)              PLAT=macos-x86_64;  NAME="macOS Intel";         SIZE=35 ;;
    *) echo "Unsupported system: $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac

RT="$HERE/runtime/$PLAT"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/oh-brother/$PLAT"

# Ctrl+C during a build: the build says what it kept, then this stops too
trap 'exit 130' INT

# Sets PY to a Python that runs here: the folder's own, or else a copy of it
# on this computer's disk, made once for each new runtime
find_python() {
    PY="$RT/python/bin/python3"
    if ! "$PY" -c "" 2>/dev/null; then
        if [ "$(cat "$CACHE/STAMP" 2>/dev/null)" != "$(cat "$RT/STAMP")" ]; then
            echo "Drive does not allow running programs; copying runtime to $CACHE (one time)…"
            rm -rf "$CACHE"
            mkdir -p "$CACHE"
            cp -R "$RT/python" "$CACHE/"
            chmod -R u+rwX "$CACHE/python"
            chmod u+x "$CACHE/python/bin/"*
            cp "$RT/STAMP" "$CACHE/STAMP"
        fi
        PY="$CACHE/python/bin/python3"
    fi
}

# Whether the folder needs building first, and with what options. A folder
# without this computer's Python is new here. Otherwise build.py --check
# says whether this computer's part is current: it prints nothing when it
# is, or else the systems to update, a space, then what they're called. If
# the check itself fails, the app starts as it would have before 0.8.
BUILD=""
if [ ! -f "$RT/python/bin/python3" ]; then
    STATE=new
    BUILD=--here
else
    find_python
    SYSTEMS=$("$PY" -I -B "$HERE/tools/build.py" --check 2>/dev/null) || SYSTEMS=""
    if [ -n "$SYSTEMS" ]; then
        STATE=old
        NAMES=${SYSTEMS#* }
        case ${SYSTEMS%% *} in
            "$PLAT") BUILD=--here ;;
            *)       BUILD="--os ${SYSTEMS%% *}" ;;
        esac
    fi
fi

if [ -n "$BUILD" ]; then
    if [ "$STATE" = new ]; then
        WHAT="Oh-Brother isn't built for this computer yet."
    else
        WHAT="This version of Oh-Brother needs newer packages than this folder has."
    fi
    if ! { [ -t 0 ] && [ -t 1 ]; }; then
        echo "$WHAT" >&2
        if [ "$STATE" = new ]; then
            echo "Run  sh run.sh  in a terminal to build it." >&2
        else
            echo "Run  sh run.sh  in a terminal to update it." >&2
        fi
        exit 1
    fi

    if [ "$STATE" = new ]; then
        echo "$WHAT Building it downloads"
        echo "about $SIZE MB and takes a minute or so."
        printf 'Build it now? [Y/n] '
    else
        echo "$WHAT"
        if [ "$BUILD" = --here ]; then
            echo "Updating downloads what's changed."
        else
            echo "Updating downloads what's changed, for each system the folder carries:"
            echo "$NAMES."
        fi
        printf 'Update it now? [Y/n] '
    fi
    ANSWER=""
    read -r ANSWER || true
    case $ANSWER in
        ""|y|Y|yes|Yes|YES) ;;
        *)
            if [ "$STATE" = new ]; then
                echo "Not built. To build it later:  sh build.sh --here"
            elif [ "$BUILD" = --here ]; then
                echo "Not updated. To update it later:  sh build.sh --here"
            else
                echo "Not updated. To update it later:"
                echo "  sh build.sh $BUILD"
            fi
            exit 1 ;;
    esac
    echo

    # BUILD is options, split into words on purpose. A failed build has
    # said why; its status is this script's.
    # shellcheck disable=SC2086
    OH_BROTHER_FROM_RUN=1 sh "$HERE/build.sh" $BUILD || exit
    echo
    find_python
fi

# -I: isolated mode (ignore host PYTHONPATH, user site-packages, etc.)
# -B: don't write .pyc files onto the drive
exec "$PY" -I -B "$HERE/app/main.py" --platform "$PLAT" --data "$HERE/data" "$@"

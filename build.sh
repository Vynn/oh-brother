#!/bin/sh
# Oh-Brother build:  sh build.sh [--here | --all | --os NAME,NAME...] [--newest]
# sh build.sh --help lists the options.
#
# Fills this folder with Python and the packages the app needs, for the
# systems named; with none, Linux x86_64, macOS Apple Silicon and Windows.
# The build itself is tools/build.py. This script finds a Python to run it
# with: this computer's own in the folder when it's current and runs, or
# run.sh's copy of it, or else a temporary one, downloaded, checked against
# its SHA-256 in runtime.txt, and removed afterwards. build.bat does the
# same on Windows.

set -eu

HERE=$(cd "$(dirname "$0")" && pwd)

# What to run again after a failure here. run.sh sets OH_BROTHER_FROM_RUN
# when it builds on first run: running it again builds and starts the app.
AGAIN="sh build.sh${*:+ $*}"
if [ -n "${OH_BROTHER_FROM_RUN:-}" ]; then AGAIN="sh run.sh"; fi

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)               PLAT=linux-x86_64;   NAME="Linux x86_64" ;;
    Linux-aarch64|Linux-arm64)  PLAT=linux-aarch64;  NAME="Linux ARM" ;;
    Darwin-arm64)               PLAT=macos-arm64;    NAME="macOS Apple Silicon" ;;
    Darwin-x86_64)              PLAT=macos-x86_64;   NAME="macOS Intel" ;;
    MINGW*-x86_64|MSYS*-x86_64) PLAT=windows-x86_64; NAME="Windows" ;;   # Git Bash
    *) echo "Oh-Brother can't be built on this system: $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac

# A plain build is for Linux x86_64, macOS Apple Silicon and Windows. On any
# other computer the folder wouldn't run where it's built, so it asks first,
# before anything is downloaded, Enter meaning no. With no terminal to ask
# in, it stops.
plain=1
for a in "$@"; do
    [ "$a" = --newest ] || plain=""
done
case $PLAT in linux-x86_64|macos-arm64|windows-x86_64) plain="" ;; esac
if [ -n "$plain" ]; then
    cat <<EOF
A plain build makes Oh-Brother for Linux x86_64, macOS Apple Silicon
and Windows. This computer is $NAME, which isn't one of them,
so the folder wouldn't run here.

To choose the systems:
  sh build.sh --here     this computer only
  sh build.sh --all      all five systems
  sh build.sh --os $PLAT,linux-x86_64,windows-x86_64
                         the ones you name, with commas between
Names: linux-x86_64 linux-aarch64 macos-arm64 macos-x86_64 windows-x86_64

EOF
    if [ -t 0 ] && [ -t 1 ]; then
        printf 'Build for Linux x86_64, macOS Apple Silicon and Windows anyway? [y/N] '
        answer=""
        read -r answer || true
        case $answer in
            y|Y|yes|Yes|YES) echo ;;
            *) echo "Nothing was built."; exit 1 ;;
        esac
    else
        echo "There's no terminal to ask in, so nothing was built. To build without"
        echo "being asked, name the systems with --os."
        exit 1
    fi
fi

# What a runtime's STAMP says when it's current, and where its Python is
STAMP=$(awk '$1 == "stamp" { print $2 }' "$HERE/runtime.txt")
case $PLAT in
    windows-*) PYREL=python/python.exe ;;
    *)         PYREL=python/bin/python3 ;;
esac

# A runtime that's current, and runs here: on a drive that won't run
# programs, the folder's own doesn't
usable() {
    [ "$(cat "$1/STAMP" 2>/dev/null)" = "$STAMP" ] && "$1/$PYREL" -c "" 2>/dev/null
}

# The temporary Python, if there is one, goes whatever happens
WORK=""
cleanup() {
    if [ -n "$WORK" ]; then rm -rf "$WORK"; fi
}
trap cleanup EXIT
trap 'exit 130' INT    # exit runs cleanup, above
trap 'exit 143' TERM

CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/oh-brother/$PLAT"
if usable "$HERE/runtime/$PLAT"; then
    PY="$HERE/runtime/$PLAT/$PYREL"
elif usable "$CACHE"; then
    PY="$CACHE/$PYREL"   # run.sh's copy, made when the drive won't run programs
else
    for tool in curl tar; do
        if ! command -v $tool >/dev/null 2>&1; then
            echo "The build needs $tool, which isn't on this computer. Install it, then run" >&2
            echo "  $AGAIN" >&2
            exit 1
        fi
    done
    URL=$(awk '$1 == "url" { print $2 }' "$HERE/runtime.txt")
    FILE=$(awk -v p="$PLAT" '$1 == p { print $2 }' "$HERE/runtime.txt")
    WANT=$(awk -v p="$PLAT" '$1 == p { print $3 }' "$HERE/runtime.txt")
    WORK=$(mktemp -d "${TMPDIR:-/tmp}/oh-brother-build-XXXXXX")
    # build.py ends the line below, timing the download from this marker
    : > "$WORK/started"
    started=$(date +%s)
    printf 'Getting Python to run the build: %s' "$NAME"
    code=0
    said=$(curl --fail --location --silent --show-error --connect-timeout 30 \
        --speed-limit 1 --speed-time 60 -o "$WORK/$FILE" "$URL/$FILE" 2>&1) || code=$?
    if [ "$code" != 0 ]; then
        printf ', failed · after %s s\n\n' "$(( $(date +%s) - started ))"
        echo "Couldn't download Python for $NAME. curl said:"
        echo "  ${said:-curl stopped with code $code}"
        case $code in
            5|6|7|28) echo "That's usually no internet connection. Nothing was changed." ;;
        esac
        echo "Check the connection, then run  $AGAIN  again."
        exit 1
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        GOT=$(sha256sum "$WORK/$FILE" | cut -d' ' -f1)
    else
        GOT=$(shasum -a 256 "$WORK/$FILE" | cut -d' ' -f1)   # macOS
    fi
    if [ "$GOT" != "$WANT" ]; then
        REPO=$(sed -n 's/^REPO = "\(.*\)"$/\1/p' "$HERE/app/updates.py")
        printf ', failed · after %s s\n\n' "$(( $(date +%s) - started ))"
        echo "The download doesn't match the checksum this version of Oh-Brother"
        echo "expects, so it wasn't used."
        echo "  expected  $WANT"
        echo "  received  $GOT"
        echo "It may have been cut short or changed on the way. Nothing was changed."
        echo "Try again later. If it happens again, please report it at"
        echo "  https://github.com/$REPO/issues"
        exit 1
    fi
    # Unpacked here, on the computer's own disk, its symbolic links included.
    # build.py copies it into the folder without them, if it's wanted there.
    tar -xzf "$WORK/$FILE" -C "$WORK"
    PY="$WORK/$PYREL"
    set -- --host-archive "$WORK/$FILE" "$@"
fi

# Not exec: cleanup has to run afterwards
status=0
"$PY" -I -B "$HERE/tools/build.py" "$@" || status=$?
exit "$status"

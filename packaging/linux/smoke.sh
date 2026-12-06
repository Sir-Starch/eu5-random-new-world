#!/usr/bin/env bash
# Run in a private D-Bus session. Use Xvfb for X11 or the optional headless Weston mode.
set -euo pipefail
launcher=${1:?Usage: smoke.sh LAUNCHER ARTIFACT_DIRECTORY}
output=${2:?Usage: smoke.sh LAUNCHER ARTIFACT_DIRECTORY [wayland]}
backend=${3:-x11}
mkdir -p -- "$output"
output=$(cd -- "$output" && pwd -P)
export RNW_DATA="$output/data"
export XDG_CONFIG_HOME="$output/config" XDG_DATA_HOME="$output/xdg-data"
export XDG_CACHE_HOME="$output/cache" XDG_STATE_HOME="$output/state"
export XDG_RUNTIME_DIR="$output/runtime"
mkdir -m 700 -- "$XDG_RUNTIME_DIR"
export LC_ALL=C.UTF-8

QT_QPA_PLATFORM=offscreen timeout 180 "$launcher" --self-test | tee "$output/self-test.log"
grep -F 'window shell and bridge work' "$output/self-test.log"
timeout 30 "$launcher" --cli world-code --seed 42 | tee "$output/cli.log"
jq -e '.seed == 42 and (.code | startswith("RNW"))' "$output/cli.log"

weston_pid=
launch_pid=
# Invoked by the EXIT trap.
# shellcheck disable=SC2329
cleanup() {
    if [[ -n "$launch_pid" ]]; then
        kill -- "-$launch_pid" 2>/dev/null || true
        wait "$launch_pid" 2>/dev/null || true
    fi
    if [[ -n "$weston_pid" ]]; then
        kill "$weston_pid" 2>/dev/null || true
        wait "$weston_pid" 2>/dev/null || true
    fi
}
trap cleanup EXIT

if [[ "$backend" == wayland ]]; then
    unset DISPLAY
    export GDK_BACKEND=wayland WAYLAND_DISPLAY=wayland-rnw
    weston --backend=headless --renderer=pixman --fake-seat --debug --width=1600 --height=1000 \
        --socket="$WAYLAND_DISPLAY" --idle-time=0 --no-config >"$output/weston.log" 2>&1 &
    weston_pid=$!
    for ((try=0; try<10; try++)); do
        [[ -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]] && break
        sleep 1
    done
    if [[ ! -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]]; then
        cat "$output/weston.log" >&2
        exit 1
    fi
fi

capture_window() {
    if [[ "$backend" == wayland ]]; then
        (
            cd "$output"
            weston-screenshooter >screenshot.log 2>&1 || exit
            shopt -s nullglob
            screenshots=(wayland-screenshot-*.png)
            if (( ${#screenshots[@]} != 1 )); then exit 1; fi
            mv -- "${screenshots[0]}" window.png
        )
    else
        local id
        id=$(xdotool search --onlyvisible --name '^Random New World$' | tail -n 1) || return 1
        import -window "$id" "$output/window.png" 2>/dev/null
    fi
}

setsid "$launcher" > "$output/window.log" 2>&1 &
launch_pid=$!
for ((try=0; try<90; try++)); do
    if ! kill -0 "$launch_pid" 2>/dev/null; then
        cat "$output/window.log" >&2
        exit 1
    fi
    # A mapped window can be blank. Recognize actual Svelte content after the bridge replies.
    if capture_window &&
        tesseract "$output/window.png" stdout --psm 11 2>/dev/null | grep -Ei 'filter worlds|no worlds yet|select all' &&
        pgrep -u "$(id -u)" -f '[/]runtime/libexec/WebKitWebProcess' >/dev/null; then
        if grep -Fq 'pango_font_describe: assertion' "$output/window.log"; then
            cat "$output/window.log" >&2
            exit 1
        fi
        exit 0
    fi
    sleep 1
done
cat "$output/window.log" >&2
exit 1

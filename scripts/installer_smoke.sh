#!/bin/sh
# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
#
# Smoke the installer's report paths on this host (sub-doctrine 8.h, #501). It reads and it
# reports; it installs and starts nothing. `vibey install --check` and `vibey doctor` exit 0
# (ready) or 1 (not ready), and a bare runner is rarely ready, so either is a report. Any other
# exit is a crash, and so is a report without its lines: a traceback also exits 1.

set -eu

report() {
    code=0
    # Word splitting is wanted: $1 is a subcommand and its flag.
    out=$(uv run vibey $1 2>&1) || code=$?
    printf '%s\n' "$out"
    case "$code" in
        0 | 1) ;;
        *)
            echo "::error::vibey $1 exited $code"
            exit 1
            ;;
    esac
}

expect() {
    printf '%s\n' "$out" | grep -Eq "$1" || {
        echo "::error::$2"
        exit 1
    }
}

report 'install --check'
expect '^host: (Arch Linux|macOS)' "no default-OS host line"
for key in postgres ollama model; do
    expect "^$key " "no line for $key"
done

report 'doctor'
expect '^postgresql ' "doctor has no PostgreSQL line"
for key in ollama model; do
    expect "stack:$key " "doctor has no stack:$key line"
done

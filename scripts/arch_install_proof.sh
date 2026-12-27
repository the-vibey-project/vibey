#!/bin/sh
# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
#
# Proves #1603 on a clean Arch Linux container: `vibey install --postgres` and
# `vibey install --database` succeed for an unprivileged user, and `vibey doctor` then
# sees PostgreSQL ready. It then builds the package in deploy/arch, installs it with
# pacman, and runs the installed `vibey doctor` the same way. Each command's output and
# exit code are kept as evidence in the directory given.
#
# The container boots systemd, as a real Arch host does, so the installer's `systemctl`
# step is the one that runs. `vibey doctor` may exit 1 for reasons that are not Arch's (no
# paid engine is signed in on a bare host), so what must hold is its PostgreSQL line.
set -eu

out="${1:?usage: arch_install_proof.sh <evidence-directory>}"
image="${ARCH_IMAGE:-archlinux:latest}"
name="${ARCH_CONTAINER:-vibey-arch-proof}"
pause="${ARCH_WAIT_SECONDS:-2}"
root="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$out"

install_postgres=not-run
install_database=not-run
doctor=not-run
package=not-run
package_doctor=not-run
finish() {
    printf '{"image":"%s","install_postgres":"%s","install_database":"%s","doctor":"%s",' \
        "$image" "$install_postgres" "$install_database" "$doctor" >"$out/result.json"
    printf '"package":"%s","package_doctor":"%s"}\n' \
        "$package" "$package_doctor" >>"$out/result.json"
    docker rm -f "$name" >/dev/null 2>&1 || :
}
trap finish EXIT

docker run -d --name "$name" --privileged --cgroupns=host \
    -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run \
    "$image" /usr/lib/systemd/systemd

state=""
tries=0
while [ "$tries" -lt 60 ]; do
    state="$(docker exec "$name" systemctl is-system-running 2>/dev/null || :)"
    case "$state" in
        running | degraded) break ;;
    esac
    tries=$((tries + 1))
    sleep "$pause"
done
case "$state" in
    running | degraded) ;;
    *)
        echo "systemd did not finish booting in $image: ${state:-no answer}" >&2
        exit 1
        ;;
esac

# Retried: one unreachable mirror must not fail the proof.
docker exec "$name" sh -c \
    'for a in 1 2 3; do pacman -Syu --noconfirm --needed git uv sudo && exit 0; sleep 30; done; exit 1'
# postgresql.service waits for network-online.target. networkd manages no link in a container,
# so its wait-online unit can only time out, after the same two minutes the installer gives a
# command, and the start is killed. A real host has a link to find.
docker exec "$name" systemctl mask --now systemd-networkd-wait-online.service
docker exec "$name" sh -c \
    'useradd -m vibey && echo "vibey ALL=(ALL) NOPASSWD: ALL" >/etc/sudoers.d/vibey'
docker cp "$root/." "$name:/home/vibey/src"
docker exec "$name" chown -R vibey:vibey /home/vibey/src

as_user() {
    docker exec -u vibey -e HOME=/home/vibey -e USER=vibey -w /home/vibey/src "$name" "$@"
}

# Keeps what systemd saw when a step failed: without it the report says only that the
# service could not start.
diagnose() {
    docker exec "$name" sh -c '
        systemctl --version
        systemctl --no-pager --full status postgresql.service
        journalctl --no-pager -u postgresql.service
        systemctl cat postgresql.service
        journalctl --no-pager -p warning
        ls -ld /var/lib/postgres /var/lib/postgres/data /run/postgresql
    ' 2>&1 | tee "$out/$1.log" || :
}

# Runs one command, keeps its output as <log>.log, and leaves its exit code in `code`.
record() {
    log="$1"
    shift
    code=0
    as_user "$@" >"$out/$log.log" 2>&1 || code=$?
    cat "$out/$log.log"
}

as_user uv sync --python 3.12

record install-postgres uv run vibey install --postgres
install_postgres="$code"
[ "$code" -eq 0 ] || {
    diagnose postgres-diagnostics
    echo "vibey install --postgres exited $code" >&2
    exit 1
}

record install-database uv run vibey install --database
install_database="$code"
[ "$code" -eq 0 ] || { echo "vibey install --database exited $code" >&2; exit 1; }
url="$(sed -n 's/^ *export VIBEY_PG_URL=//p' "$out/install-database.log")"
[ -n "$url" ] || { echo "the database step printed no VIBEY_PG_URL" >&2; exit 1; }

# Holds a doctor run to a report whose PostgreSQL line says ready.
ready() {
    case "$code" in
        0 | 1) ;;
        *) echo "vibey doctor exited $code, which is not a report" >&2; exit 1 ;;
    esac
    grep -q '^postgresql  *READY' "$out/$1.log" || {
        echo "vibey doctor does not report PostgreSQL ready ($1)" >&2
        exit 1
    }
}

record doctor env VIBEY_PG_URL="$url" uv run vibey doctor
doctor="$code"
ready doctor

# makepkg refuses root; pacman installs what it built.
docker exec "$name" sh -c \
    'for a in 1 2 3; do pacman -S --noconfirm --needed base-devel python && exit 0; sleep 30; done; exit 1'
record package sh -c 'cd deploy/arch && makepkg -f --noconfirm && sudo pacman -U --noconfirm vibey-*.pkg.tar.*'
package="$code"
[ "$code" -eq 0 ] || { echo "building or installing the package exited $code" >&2; exit 1; }

record package-doctor env VIBEY_PG_URL="$url" /usr/bin/vibey doctor
package_doctor="$code"
ready package-doctor

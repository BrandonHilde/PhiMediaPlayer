#!/usr/bin/env bash
# Installs PHI Media for everyone who uses this computer, or takes it off again. Build it first (./build.sh).
#
#   sudo ./install.sh             into /usr/local: the program, its entry in the applications menu, its icon
#   sudo ./install.sh --remove    what that put there, taken away
#
# PREFIX names another place than /usr/local. Running it again puts in a newer build.
set -euo pipefail
umask 022                       # (what it puts there is for everyone to read)

here="$(cd "$(dirname "$0")" && pwd)"
prefix="${PREFIX:-/usr/local}"
program="$prefix/bin/phimedia"
entry="$prefix/share/applications/org.phi.media.desktop"
icon="$prefix/share/icons/hicolor/scalable/apps/org.phi.media.svg"
papers="$prefix/share/licenses/phimedia"

# (the menus' own lists, where there's something to make them with)
refresh() {
	if command -v update-desktop-database >/dev/null; then
		update-desktop-database -q "$prefix/share/applications" || true
	fi
	if command -v gtk-update-icon-cache >/dev/null && [ -f "$prefix/share/icons/hicolor/index.theme" ]; then
		gtk-update-icon-cache -q "$prefix/share/icons/hicolor" || true
	fi
}

if [ "$(id -u)" != 0 ] && [ -z "${PREFIX:-}" ]; then
	echo "This puts files in $prefix, which needs: sudo $0 $*" >&2
	exit 1
fi

if [ "${1:-}" = "--remove" ]; then
	rm -f "$program" "$entry" "$icon" "$papers/LICENSE" "$papers/NOTICE" "$papers/NOTICE-PHI-Code-Library"
	rmdir "$papers" 2>/dev/null || true
	refresh
	echo "PHI Media is removed from $prefix"
	exit 0
fi

built="$here/build/phimedia/phimedia"
if [ ! -x "$built" ] || [ ! -f "$here/build/phimedia/NOTICE-PHI-Code-Library" ]; then
	echo "There's no build yet: run ./build.sh first (not with sudo)" >&2
	exit 1
fi
install -D -m 755 "$built" "$program"
install -D -m 644 "$here/install/org.phi.media.svg" "$icon"
install -D -m 644 "$here/LICENSE" "$papers/LICENSE"
install -D -m 644 "$here/NOTICE" "$papers/NOTICE"
install -D -m 644 "$here/build/phimedia/NOTICE-PHI-Code-Library" "$papers/NOTICE-PHI-Code-Library"
install -d "$(dirname "$entry")"
sed "s|@BIN@|$prefix/bin|" "$here/install/org.phi.media.desktop" > "$entry"
chmod 644 "$entry"
refresh
echo "PHI Media is installed: $program, and 'PHI Media' in the applications menu"

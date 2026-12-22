#!/usr/bin/env bash
# Builds PHI Media.
#
#   ./build.sh                 build into build/phimedia/
#   ./build.sh run [file]      build, then play a file
#
# PHI Media uses six libraries of the PHI Code Library: medialib (reading and decoding video and
# sound), imagelib (pictures), svglib (drawings), fontlib and corelib (text), and vectorlib (icons). They come from the folder PHI_CODE_LIBRARY
# names, or from a copy cloned into .deps/ the first time (its branch PHI_CODE_LIBRARY_BRANCH, by
# default main, which is PHI 1.2.1's), and are copied into src/ beside the program each build, so
# they're compiled with it.
#
# (From source and not as .philib files because of a phi 1.2 bug, fixed in 1.2.1: a 64-bit Linux
# program that calls C didn't catch errors a compiled library threw and caught inside itself. See
# README.md.)
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
phi="${PHI_EXE:-phi}"
export NASMENV="${NASMENV:--O1}"

library="${PHI_CODE_LIBRARY:-$here/.deps/PHI-Code-Library}"
if [ ! -d "$library/libs" ]; then
	echo "== getting the PHI Code Library into $library"
	git clone --depth 1 --branch "${PHI_CODE_LIBRARY_BRANCH:-main}" https://github.com/BrandonHilde/PHI-Code-Library "$library"
fi

# (a copy got some time ago may lack what the player has come to need: said here, not as an error in a file
# nobody's opened)
if ! grep -qs '\[Spare:' "$library/libs/media/medialib/video.phi"; then
	echo "The PHI Code Library in $library is older than this PHI Media needs." >&2
	echo "Bring it up to date (git -C '$library' pull), or if it's the copy in .deps/, take that away and" >&2
	echo "run this again: it's got anew. PHI_CODE_LIBRARY names another copy." >&2
	exit 1
fi

# each library's main file and its folder of modules, beside the program (where their `use` lines
# look for each other)
for entry in core:corelib font:fontlib vector:vectorlib media:medialib image:imagelib svg:svglib; do
	IFS=: read -r folder name <<<"$entry"
	rm -rf "src/$name"
	cp "$library/libs/$folder/$name.phi" src/
	cp -r "$library/libs/$folder/$name" src/
done
# a compiled library beside the program would be passed over for the source, but say so plainly
rm -f src/*.philib

echo "== building PHI Media"
# (--x86-64-v2: for CPUs since about 2011; an older one is told so. HEVC's quicker loops are quicker still with it)
"$phi" build src/phimedia.phi --target linux64 --x86-64-v2 -o build/phimedia

# (what the library asks to go with a build: install.sh puts it beside PHI Media's own)
cp "$library/NOTICE" build/phimedia/NOTICE-PHI-Code-Library

if [ "${1:-}" = "run" ]; then
	shift
	exec build/phimedia/phimedia "$@"
fi

#!/usr/bin/env bash
# Builds PHI Media.
#
#   ./build.sh                 build into build/phimedia/
#   ./build.sh run [file]      build, then play a file
#
# PHI Media uses six libraries of the PHI Code Library: medialib (reading and decoding video and
# sound), imagelib (pictures), svglib (drawings), fontlib and corelib (text), and vectorlib (icons). They come from the folder PHI_CODE_LIBRARY
# names, or from a copy cloned into .deps/ the first time (its branch PHI_CODE_LIBRARY_BRANCH, by
# default formats: the newer decoders are there until they're in main), and are copied into src/
# beside the program each build, so they're compiled with it.
#
# Why from source and not as .philib files: with phi 1.2, a 64-bit Linux program that calls C
# (SDL3 and Vulkan here) doesn't catch errors a compiled library throws and catches inside itself:
# medialib reports a file it can't read that way, and the program stops instead. Compiled from
# source, it's caught as it should be (see README.md).
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
phi="${PHI_EXE:-phi}"
export NASMENV="${NASMENV:--O1}"

library="${PHI_CODE_LIBRARY:-$here/.deps/PHI-Code-Library}"
if [ ! -d "$library/libs" ]; then
	echo "== getting the PHI Code Library into $library"
	git clone --depth 1 --branch "${PHI_CODE_LIBRARY_BRANCH:-formats}" https://github.com/BrandonHilde/PHI-Code-Library "$library"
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

if [ "${1:-}" = "run" ]; then
	shift
	exec build/phimedia/phimedia "$@"
fi

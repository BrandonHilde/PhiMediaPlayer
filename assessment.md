# Assessment: building PHI Media in PHI

Feedback from building a video and audio player (PHI Media, this repo) in PHI. It covers what worked,
what got in the way, the bugs found, and suggestions. It's written from the point of view of
someone (Claude) who had never written PHI before this project and learned it from the release's
documentation.

- **Date:** 2026-12-13
- **Compiler:** phi 1.2.0 (b6e18b2), compiled libraries version 1.3, from `~/lib/phi-1.2.0-linux-x64`
- **Libraries:** PHI-Code-Library at commit `18fa8d4` (medialib, fontlib, corelib, vectorlib)
- **Target:** `--target linux64`, Fedora 42, GNOME on Wayland, Intel Arc (Meteor Lake) with Mesa
  Vulkan, SDL3 3.4.8 from the system
- **Size of the work:** about 3,500 lines of PHI (`src/phimedia.phi` and `src/player/*.phi`), plus a
  280-line Python SPIR-V assembler. It went from an empty folder to a player with tested playback in
  a single session.

---

## Summary

PHI held up for a real, multi-threaded, C-interop-heavy desktop program. The C bindings in `vendor/`
(SDL3 and Vulkan) are the standout: a full Vulkan renderer compiled on its first build and drew
correctly on its first run. The compiler's error and warning messages are unusually helpful. The
PHI Code Library's medialib is accurate and fast enough to play 1080p H.264 at 30 fps.

The serious problem was a **compiler bug**: errors thrown and caught inside a precompiled `.philib`
aren't caught when the program also links C. It doesn't show at build time and kills the program
at run time. Beyond that, the friction came from a few silent semantic traps (mostly around bytes and
characters) and from how `use` finds files, which dictated the project's layout.

**Overall: productive.** The rough edges are real but avoidable once they're known, apart from the
`.philib` bug, which needs a fix in PHI.

---

## What worked well

### C interop and the vendor bindings
- **`use vendor.sdl3;` and `use vendor.vulkan;` gave complete, C-faithful APIs** with nothing to
  declare. The names map predictably (`SDL_PollEvent` is `SDL.PollEvent`, `vkCreateDevice` is
  `Vk.CreateDevice`), so the C documentation applies directly.
- **Structs that start as zeros fit Vulkan perfectly.** Every `Vk*CreateInfo` could be declared and
  filled with just the fields that matter; `pNext` and the rest are already 0.
- **Struct layout matches C's** in all the dozens of structs used. There were no padding surprises.
- **Unions read as documented:** `SDL_Event` through `addr e as ptr<SDL_KeyboardEvent>`, and
  `VkClearValue` through `ptr<f32>`.
- **Flag constants just work.** `Vk.*` constants are `int` while the struct fields are `u32`, and
  assigning one to the other needed no casts, because the compiler sees that the constant fits.
- **`addr foreign Name` for C callbacks** (the SDL file dialog) is simple to write.
- **The 1,000-line Vulkan renderer compiled on its first build and rendered correctly on its first
  run** (verified by reading the frame back). That says a lot for the bindings and for the type
  checking.

### Compiler diagnostics
These were consistently excellent, and the best part of the experience:
- **Reserved words:** `'at' is a keyword and can't be a variable name; try 'pos' or 'offset'`.
- **The space-separated argument trap is caught:** `'key -1' is two arguments, key and -1; to
  subtract, write key - 1, or write (-1) if two are meant`.
- **Thread-safety warnings:** `Threads.Start runs Pump on another thread, which shares 'audio_eof'
  with the rest of the program: write it in a locked block, or with atomic`. This caught real issues.
- **The NASM speed hint:** `NASM took 66 s; while developing, set NASMENV=-O1`.
- **Narrowing is refused at build time** instead of silently truncating.

### Runtime safety
- **Errors stop with a line number**, for example `PHI: not a media file I know on line 412 in
  media.phi`.
- **`if call ... throws err` and "an answer that means it failed"** make error handling tidy.
- **Threads, `locked` and the thread-safe heap** made the three-thread design (UI, video decoder,
  audio feeder) straightforward. There were no deadlocks and no heap corruption.

### Build and output
- **The output is a single native executable** (2.4 MB) that uses the system's SDL3 and Vulkan
  loader, with no linker step.
- **Builds are fast with `NASMENV=-O1`:** the whole program, with all four libraries compiled from
  source, builds in about 8.5 s.

### The PHI Code Library
- **medialib's decoding speed** on this machine: 720p H.264 at about 9 ms a frame, 1080p at about
  20 ms, VP8 480p at about 6 ms. Audio decoding is nearly free. That's good for a simple code
  generator with x87 floats, and is the result of the library's integer and table-driven design.
- **medialib rejects bad files cleanly** with clear reasons, such as `an MP4 file with no movie
  (moov) box`.
- **fontlib** gave FreeType-quality glyphs from a variable font (Noto Sans at weight 400 and 600
  from one file).
- **vectorlib** rasterized SVG-path icons with clean anti-aliasing directly into a texture atlas.
- **The library READMEs are clear about which names are the API.**

### Documentation
- **`phi-for-c-programmers` was the single most useful page.** It flagged most of the traps up front.
- **The examples are backed by tests**, which inspires trust that the documentation is accurate.

---

## Problems, ranked by impact

### 1. Bug: throw/catch inside a `.philib` fails in programs that link C (severe)
- **What happens:** with `--target linux64`, a program that calls any C library (for example
  `use vendor.sdl3;`) doesn't catch errors that a compiled library throws and catches inside
  itself. The program dies with the uncaught error. The same code compiled from source works.
- **Real-world effect:** `MdMedia.Open` signals unreadable files with an internal throw and catch,
  so every bad or truncated file crashed the player.
- **Detection:** none at build time. It only shows on the error path, so a happy-path test never sees
  it.
- **Likely cause:** the documentation says C-linked programs reach thread data through `gs` (`fs`
  being C's). Precompiled library code appears not to follow that.
- **Workaround used:** compile the libraries from source (see `build.sh`).
- **Reproduction:** about 10 lines; see `README.md`, "A PHI 1.2 bug this works round". It was
  checked both ways (with `.philib`, then with the source).
- **Suggestion:** fix the TLS access in library code for C-linked programs. Failing that, have the
  compiler refuse, or warn about, a `.philib` in a C-linked program.

### 2. Appending a `u8` to a `str` writes its number (silent trap)
- `word++ text:pos;`, with `text` a `ptr<u8>`, appended `"45"` instead of `"-"`, because indexing a
  `ptr<u8>` gives a `u8`, and a `u8` is written as a decimal number. The fix is `as chr`.
- **The behaviour is documented**, but it is the most natural way to copy text a byte at a time. It
  compiled without a word and broke argument parsing in a way that took a debug session to find.
- **Suggestions:** warn when a `u8` that came from indexing a `ptr<u8>` or a `str` is appended to a
  `str`. Alternatively, make indexing a `ptr<u8>` that holds text give a `chr`.

### 3. How `use` finds files dictates the layout (moderate, already known)
- `use` can't go up a folder and has no include path. A library's nested modules (`use fontlib.face;`
  and `use corelib;` from inside `fontlib/`) resolve "next to the main program".
- **Consequence:** a library's sources must sit beside the program's main file. The project had to
  move into `src/`, with `build.sh` copying four libraries' sources in on every build.
- **This is already in PHI-Code-Library's `docs/phi-notes.md`** (request 1). This project is further
  evidence for it.
- **Suggestion:** an include path, or packages.

### 4. Thread-safety warnings can't see that the caller holds the lock (moderate)
- **The check is lexical:** a method that writes shared state is warned about unless the write is
  inside a `locked` block in that same method, even if every caller holds the lock. Code had to be
  restructured so the lock is taken inside the method.
- **Library code produces these warnings in the user's build** (five from medialib's shared `error`
  strings, reached from the decoder thread). They can't be silenced from the program short of
  editing the library, so every build prints noise.
- **Suggestions:** a way to declare that a method is called with a given lock held, or a way to
  suppress warnings per module or per line, so that third-party code doesn't pollute builds.

### 5. `OS.Arguments` joins the arguments with spaces (minor, lossy)
- Paths with spaces and multiple arguments can't be told apart. The program had to treat the whole
  string as one path and hand-parse options.
- **Suggestion:** arguments as an array (`OS.ArgumentCount`, `OS.Argument: i`).

### 6. The default NASM optimisation is very slow (minor)
- A build takes about 65 s by default and about 8 s with `NASMENV=-O1`. The warning saves the day,
  but a first-time user's first build is slow.
- **Suggestion:** make `-O1` the default for development builds, with a `--release` that uses full
  optimisation.

### 7. Debugging on Linux relies on print statements (minor)
- A fault inside library code gave `PHI: memory that is not there was used...` with no line, and
  narrowing it down took `debug` statements.
- **The documentation describes debugger support for Windows (`.pdb`) and macOS (`.dSYM`); it says
  nothing for Linux.** If DWARF output exists for linux64, it wasn't found in the documentation.

### 8. Small things
- **Pointer arithmetic is in bytes while indexing is in elements.** `p + n` adds bytes and `p:i`
  indexes elements. This is documented and consistent with the rest of PHI, but mixing the two in
  one expression, as in `vertices + vcount * sizeof GpuVertex` next to `p:3.x`, needs care.
- **Constants past 32 bits are left out of the Vulkan binding** (`VK_WHOLE_SIZE`, `UINT64_MAX`), so
  they become local variables (`u64 forever: 0xFFFFFFFFFFFFFFFF;`). This is documented in the
  binding's notes; supporting 64-bit `const` in the binder would remove it.
- **There's no way to make shaders.** With Vulkan in `vendor/` but no shader compiler,
  SPIR-V had to be hand-assembled in Python. A vendored `shaderc`/`glslang`, or a small built-in way
  to embed SPIR-V from GLSL at build time, would make the Vulkan binding far more usable.
- **The language reference is long** (about 230 KB of text) and written in an unusual voice ("what
  it gives", "a call that's a value"). It's thorough and accurate, but a one-page syntax cheat sheet
  would shorten the start a lot.
- **Doubled quotes aren't an escape.** `'can''t'` is an error and `'can't'` is right. This is easy
  to get wrong coming from SQL or Pascal, but it's documented.

---

## Not PHI's fault, but worth recording
- **FIFO stalls on Wayland:** with Vulkan FIFO presentation, Mutter throttled windows that weren't
  fully visible, by up to about 90 ms a frame. The fix was MAILBOX with the program pacing its own
  frames, and audio fed from its own thread. Any PHI program using Vulkan on Wayland will meet this.
- **No GLSL compiler on the machine:** there was no `glslc`, `glslangValidator` or `spirv-val`, so
  the SPIR-V couldn't be validated before the driver saw it.

---

## Recommendations, in priority order
1. **Fix the `.philib` throw/catch bug in C-linked programs** (or detect it at build time). It's the
   only issue that produced incorrect behaviour in correct code.
2. **Warn when a `u8` is appended to a `str`**, or make indexing text give a `chr`.
3. **Add an include path or packages for `use`.**
4. **Let thread-safety warnings be suppressed per module**, and let a method declare which lock its
   callers hold.
5. **Provide arguments as an array.**
6. **Make `NASMENV=-O1` the default for development builds.**
7. **Ship a shader path alongside `vendor.vulkan`** (a vendored compiler, or documented embedding).
8. **Add a short syntax cheat sheet to the documentation.**

## Would I use PHI again for this kind of project?
Yes. The C interop, diagnostics and libraries made a GPU-rendered media player feasible in one
session. Recommendation 1 is the only real blocker: until it's fixed, anyone shipping a PHI program
that uses SDL or Vulkan with PHI-Code-Library libraries should compile those libraries from source.

---

## Addendum (2026-12-14): writing AV1 and Opus decoders in PHI

This follow-up work wrote two large decoders as PHI-Code-Library code:
- **AV1:** about 25,000 lines, now bit-exact against dav1d on every test stream. It plays a 4K YouTube
  video in real time in PHI Media.
- **Opus:** a port of about 6,000 lines of libopus.

Both pass medialib's suite as 64-bit and 32-bit programs. This addendum adds what that scale showed
about PHI.

### What held up
- **Correctness at scale.** 25,000 lines of bit-exact integer code. PHI's arithmetic did what the
  specification says: C-like truncating division, arithmetic right shifts, and 64-bit products where
  asked. None of the failures to match dav1d were caused by the compiler.
- **Threads, locks and method values.** They were enough to build a work-sharing decoder. Tiles,
  loop filter bands and motion-field bands run on a program's thread pool through a
  `method<ptr<u8> int>` hook. Copies of a struct made with `Mem.Copy` work as per-thread decoder
  state.
- **Building for every target catches portability problems early.** The AV1 code built for PHI OS
  and 32-bit Linux and Windows without changes.
- **`PHI_IR_TRACE=1` is excellent.** It explains, loop by loop, why the vectorizer didn't vectorize
  each loop. Every vectorization gain here came from following its messages.

### What got in the way (new since the first assessment)
1. **No SIMD available to libraries.** `vec<T>` is an error in a 32-bit build even in a method no 32-bit
   program calls. A library builds for every target, so it can't use `vec` at all and must rely on
   the auto-vectorizer. **Suggestion:** let `vec<T>` compile to scalar code on 32-bit targets, or
   allow per-target variants of a method.
2. **The auto-vectorizer's limits decide the speed of pixel code.**
   - A shift must be by a literal, so the code branches to literal shifts for each rounding value.
   - It won't read 8-bit samples into int arithmetic. Pixels must be widened in a scalar loop first,
     and that loop then dominates.
   **Suggestion:** widening loads (u8 to i16/int), and shifts by a loop-invariant variable.
3. **Single-thread speed.** A 4K AV1 frame takes about 83 ms to decode on one thread, against dav1d's 8.8 ms with
   hand-written assembly. Profiles show the time spread across plain statements, consistent with the
   code generator's lack of register allocation. Method calls are costly, and per-sample helper
   calls (`Clip3`, an absolute difference) were the first things to remove.
4. **No profiler and no symbols.** Linux binaries have no symbol table, and there is no `perf` map. A
   working profiler was built from gdb sampling of the instruction pointer, mapped through a NASM
   listing reassembled from the build's `program.asm`. **Suggestion:** emit an ELF symbol table, or
   a `perf` map file, with `--debug` on Linux.
5. **Unqualified constants resolve across classes only while they're unique.** The AV1 code compiled
   alone, then failed in PHI Media because vectorlib also defines `NONE`. Library code should always
   qualify (`MdAv1Tables.NONE`). **Suggestion:** a warning when library code uses another class's
   constant unqualified, so this surfaces before a user hits it.
6. **No way for a thread to wait to be woken.** Pool threads must spin (`OS.Yield`) or sleep in 1 ms
   steps. Sleeping costs up to 1 ms per batch of jobs, several times a frame. Spinning costs CPU and
   slows hyperthread siblings. **Suggestion:** a condition variable or event in `user.threads`.
7. **No generics, so 8-bit and 16-bit samples need separate code.** 10-bit AV1 needed u16 versions
   of every method that touches samples: the filters, inter prediction and film grain. They are now
   generated from the 8-bit source by a script (`tools/media/av1_hbd.py`), which rewrites the types and
   doubles the byte offsets, because PHI's pointer arithmetic counts bytes. **Suggestion:** methods
   generic over a numeric type, or pointer arithmetic in elements for typed pointers.
8. **Small language snags met while porting:**
   - `ind` is reserved but missing from the documented list.
   - `xc:best:0` must be written `xc:(best:0)`.
   - A one-line `if` can't `throw`.
   - Indexing a `ptr<u8>` gives a `u8`, which still prints as a number when appended to a `str`.

### Since then (2026-12-16): `vec` in HEVC and H.264
- **`vec<T>` is very good where it can be used.** The machine code for the six-tap filter is close to what one would
  write by hand, and loops written with it were several times faster. Point 1 above has a workable answer: the library
  calls its busiest loops through method values, and a 64-bit program opts in to a separate `vec` file.
- **Bug: a method that returns a `vec` can't say so in its header.** `[Six: int a: 0; : vec<u8>]` with `[end: o]` (o a
  `vec<u8>`) fails with "the returned value is an int, and this is a vec<u8>". Leaving the type out, `[Six: int a: 0;]`,
  compiles and works. (PHI 1.2.0, linux64.)
- **No way to move lanes about.** Transposing a block has to be built from `Widen`, `WidenHigh`, `<<` and `|`, four
  instructions where the CPU has one. **Suggestion:** `(a.Interleave: b)` and `(a.InterleaveHigh: b)`.
- **A small packed layout beat cleverness.** Copying motion vectors as one `u64` rather than as four `int`s took more off
  H.264's reading than rewriting its arithmetic decoder did.

### Approaches that worked well, for future PHI projects
- **Port a precise specification mechanically.** A ~900-line Python translator turned the AV1
  specification's syntax tables (C-like pseudocode) into PHI, about 4,000 lines. Bugs in the
  translator itself were caught early by comparing decoded header values with ffmpeg's trace. The
  translator is kept as the source of truth, with hand edits re-applied by a post-processing script.
- **Bit-exact checking against a reference decoder at every step:** per-picture CRCs compared with
  dav1d's. This, rather than review, found every remaining problem.

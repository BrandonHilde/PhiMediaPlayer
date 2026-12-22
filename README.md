# PHI Media

A video and audio player, and a picture viewer, written in [PHI](https://github.com/BrandonHilde/PHI). Decoding is done by
the [PHI Code Library](https://github.com/BrandonHilde/PHI-Code-Library)'s `medialib` and `imagelib`, the window,
input and sound by SDL3, and everything on screen (the video and the interface) is drawn with Vulkan.

![Playing a video](docs/video.png)

| Start | Sound only |
|---|---|
| ![Start screen](docs/start.png) | ![Playing sound](docs/sound.png) |

A folder's gallery:

![The gallery](docs/gallery.png)

## Building and running

You need PHI 1.2.1 (`phi` on your `PATH`, or `PHI_EXE`), NASM, SDL3 (`libSDL3.so.0`, from your
distribution's packages), a Vulkan driver, and git for the first build.

```
./build.sh                    # build/phimedia/phimedia
./build.sh run video.mp4      # build, then play a file
build/phimedia/phimedia song.mp3
```

The build takes the six libraries it uses (`medialib`, `imagelib`, `svglib`, `fontlib`, `corelib`, `vectorlib`) from the
PHI Code Library in `.deps/PHI-Code-Library` (cloned there if it's missing, from its `main` branch, which
has been PHI 1.2.1's since its release: `PHI_CODE_LIBRARY_BRANCH` names another), or from the folder
`PHI_CODE_LIBRARY` names. `git -C .deps/PHI-Code-Library pull`
updates it.

Text is drawn in the first of these fonts that's installed: Noto Sans, Adwaita Sans, Liberation
Sans, DejaVu Sans, Droid Sans. Droid Sans Fallback, if installed, covers the characters those don't
have (in file names in Chinese, Japanese or Korean, say).

To install it for everyone who uses the computer, with an entry in the applications menu (it isn't made anything's
default player):

```
sudo ./install.sh             # into /usr/local; again after a new build
sudo ./install.sh --remove
```

## What it plays

Whatever `medialib` reads:

| Container | Video | Sound |
|---|---|---|
| MP4, M4A, MOV | H.264 (High profile and below, 8-bit 4:2:0), HEVC (H.265: Main, Main 10 and more, HDR too), AV1 (Main profile, 8- and 10-bit), VP9 (profiles 0 and 2: 8, 10 and 12-bit), MPEG-4 Part 2 (DivX, Xvid), MPEG-2, MPEG-1 | AAC, MP3, Opus, ALAC, FLAC, AC-3, E-AC-3, DTS, PCM |
| Matroska (MKV, WebM) | H.264, HEVC, AV1, VP9, VP8, MPEG-4 Part 2, MPEG-2, MPEG-1 | Vorbis, Opus, AAC, MP3, MP2, FLAC, ALAC, AC-3, E-AC-3, DTS, PCM |
| MPEG transport stream (TS, M2TS) and program stream (MPG, VOB) | MPEG-2, MPEG-1, H.264, HEVC, MPEG-4 Part 2 | MP2, AC-3, E-AC-3, AAC, DTS |
| AVI | H.264, HEVC, MPEG-4 Part 2 (DivX, Xvid, packed B-frames too), MPEG-2, MPEG-1, VP9, VP8 | MP3, MP2, AC-3, AAC, DTS, PCM |
| IVF (libvpx's and libaom's) | VP9, VP8, AV1 | |
| Ogg | | Vorbis, Opus, FLAC |
| One stream by itself | H.264, HEVC, MPEG-4 Part 2 (.m4v), MPEG-2, MPEG-1 | MP3, MP2, MP1, AAC, AC-3, E-AC-3, FLAC, DTS |
| WAV | | PCM (8 to 32 bits, float, A-law, µ-law), DTS (CD's 14-bit too) |

And whatever `imagelib` reads: JPEG, PNG, GIF, WebP (the last three's animations too), AVIF and HEIC (phones' photographs, and image sequences that move), TIFF (a
scanner's fax codes too), BMP, ICO, TGA, QOI and PNM (PPM, PGM, PBM, PAM), and SVG drawings (SVGZ too). A print's CMYK JPEG is shown in RGB. A photograph with an orientation is shown the right way up.

AAC is Low Complexity and HE-AAC, versions 1 and 2. Sound of more than two channels is mixed to two.
Interlaced MPEG-2 is shown as whole frames, so what moves fast has comb lines.

DTS is its core (DTS-HD and DTS-ES play it), up to 5.1. A DTS stream whose encoder used ADPCM prediction plays wrongly in
the subbands that used it: the codebook it needs isn't in the published standard.

Not yet (in medialib): VP9's 4:4:4 and 4:2:2 profiles; MPEG-4 Part 2's data partitioning, sprites and studio profiles;
10-bit, 4:2:2 and interlaced H.264. Of pictures: JPEG XL, and the alpha of an AVIF that moves (it moves without it). Color profiles
and HDR's curves aren't applied to pictures.

HDR video (PQ or HLG, like YouTube's HDR versions) is tone mapped for an SDR display (below).

AV1 and Opus are the PHI Code Library's own decoders, written in PHI for this player's first test file
(a 3840x2160 AV1 and Opus music video from YouTube), which plays in real time. A file with a codec
medialib doesn't decode yet is refused by name ("AV1 video and Opus sound aren't supported yet" was
that file's message before), and a file whose sound plays but whose video codec isn't decoded plays
its sound, saying so.

## Using it

Open a file with the **Open** button, the **O** key, by dropping it on the window, or by naming it
on the command line. Moving the mouse shows the controls; they fade out while a video plays.

| Key | Does |
|---|---|
| Space, K | play / pause |
| Left, Right | back / on 5 s (with Shift: 1 s) |
| J, L | back / on 10 s |
| Up, Down, mouse wheel | volume |
| M | mute |
| F, F11, double-click | full screen (Esc leaves it) |
| Home, End | start, end |
| 0 ... 9 | 0% ... 90% of the way through |
| R | repeat |
| G | the folder's gallery |
| O | open a file |
| Q, Ctrl+W | quit |

With a picture open, the rest of its folder's pictures are a key away, in the order of their names:

| Key | Does |
|---|---|
| Left, Right (Page Up, Page Down) | the picture before / after |
| Home, End | the first / last |
| mouse wheel, + and -, Up and Down | zoom (the wheel's where the mouse is) |
| 0 | fit it in the window |
| 1, Z | its own size, and back |
| drag | move about in it |
| R | turn it a quarter |
| Space, click | stop or go on with an animation |

With a video, click the picture to play or pause; drag along the seek bar to scrub, and the volume bar to set the
volume.

**G**, or the button of four squares, shows the folder's pictures, videos and sounds as thumbnails, a video's with
its length. A video that's playing waits meanwhile; a sound goes on. Opening or dropping a folder shows its gallery,
and with nothing open G shows your pictures folder's.

| Key | Does |
|---|---|
| arrows, Page Up, Page Down, Home, End | go from one to another |
| Enter, Space, click | open it |
| mouse wheel, the bar on the right | scroll |
| G, Esc, Backspace | back to what was open |

## How it works

```
src/phimedia.phi       the program: window, input, the interface's layout and drawing
src/player/view.phi    pictures: the folder, zooming and turning, animations
src/player/gallery.phi the gallery: the folder's files, what helpers are asked for, scrolling, drawing
src/player/thumbs.phi  a helper: makes the gallery's thumbnails
src/player/fonts.phi   the fonts an SVG's text is drawn in
src/player/play.phi    playing: the file, the sound, the decoder thread, the clock, seeking
src/player/gpu.phi     the Vulkan renderer: swapchain, textures, a batch of quads a frame
src/player/ui.phi      the drawing kit: the atlas, text (fontlib), icons (vectorlib), shapes
src/player/shaders.phi the SPIR-V for the two shaders, made by tools/make_shaders.py
```

- **A pool of threads for AV1, HEVC and H.264** (`src/player/pool.phi`, 14 threads): the AV1 decoder splits a frame's
  tiles, loop filter and motion field across them through its `run_jobs` hook (a library starts no
  threads of its own). A 4K AV1 frame takes about 18 ms this way on a Core Ultra 9 185H, where
  23.976 frames a second needs 41.7.
  HEVC's and H.264's read one picture's bits on one thread while others make the picture before it, with the busiest
  loops eight samples at a time (PHI's `vec`): about 25 ms a picture at 4K (HEVC at 25 Mbit/s, H.264 at 35), so 4K at
  30 pictures a second plays in real time, and at 60 some of its pictures are left out (below). A phone's 12-megapixel HEIC opens in about 0.3 s.
- **Colour on the GPU.** A picture goes to the GPU as its three planes (Y, U and V textures, one byte a
  sample, or two for 10-bit AV1: R16) and a second pipeline's fragment shader makes it RGB with BT.709, BT.601 or BT.2020's matrix,
  in video or full range, as the stream says (`Play.SetColours`). A 4K picture is 12 MB this way, not 33.
- **HDR made SDR on the GPU.** For a PQ or HLG stream the same shader takes the colours to light
  (HDR's white, 203 nits, as 1.0), from BT.2020's gamut to BT.709's, keeps luminance below 0.6 as it
  is and rolls off what's above so a 1000-nit highlight is the display's white (HDR's white lands at
  0.81), then applies the display's gamma (2.2). The tone curve and HDR settings are push constants
  (`Play.SetColours`); the shader's GLSL is in `tools/make_shaders.py`, which assembles its SPIR-V.
- **Three threads besides.** The main thread handles events and draws. A video decoder thread decodes
  packets in order and copies each picture's planes into one of six slots, a few ahead of the
  clock. A sound thread keeps about 300 ms of decoded sound queued in an SDL3 audio stream, so
  nothing the window does (a compositor holding it back, a dialog) can starve the sound.
- **Files of any size.** A file is mapped (`mmap`), not read in, so what's played comes off the disk as it's
  played and a film of tens of gigabytes takes no more memory than what's been looked at lately. MP4's movie box
  says where every frame is, so an MP4 of any size opens at once. A Matroska file bigger than 512 MB is opened as far
  as its first 64 MB and plays at once; the rest is read a step at a time as it plays (`MdMedia.More`, from
  `Play.Advance`), each step only what the disk has brought in already, a fourth thread reading it ahead, 1 MB at a
  time. A seek further than it's read waits there until it is, and can be paused or set playing meanwhile. A 5.7 GB MKV
  opens in about 0.15 s from a cold cache, where reading its packets' places all through it took 8 s; an MP4 the same
  size, in 0.08 s. If a file's cut short while it plays, or its disk's pulled out, it's closed with a word about it
  (`Play.NotThere`).
- **The clock** follows the sound: where the sound sent to SDL ends, less what's still queued and what
  the device holds. It runs on the wall clock and is steered gently towards that, because the device
  takes sound in blocks and the raw value moves in steps of tens of milliseconds. Each frame shows the
  newest picture that's due. After a seek, playing holds until the first picture at the new place is
  ready, so sound and picture start together.
- **Keeping up.** If a film has more pictures than the computer can decode in time, the pictures keep to the sound,
  not the other way round: one that's late already isn't decoded if no other needs it (H.264's and HEVC's say so:
  `MdVideo.Spare`), and when they're over 0.2 s behind, decoding goes on from a later key frame if there's one near.
  A film without sound shows every picture, however late.
- **Sound that's missing.** Where a recording lost some of its sound, or has none, there's silence as long, so what's
  after it is still in time with the pictures: medialib keeps the sound to the file's own times.
- **Pictures** (`src/player/view.phi`) are decoded whole when they're opened (a 20-megapixel JPEG takes about
  0.3 s), the folder's next one on a thread of its own while this one's looked at, then halved as often as needed, and drawn from the copy nearest above the size they're shown at, so a
  photograph drawn small doesn't sparkle. What's see-through shows a pattern of squares. An SVG
  is drawn as many pixels across as the display has (2048 to 4096), so zoomed far in it does soften; its pattern is
  light, as most are made to be on white. Its text is in the system's Noto (or Liberation, or DejaVu) Sans, Serif or
  Mono, whichever its font is nearest to, not that font itself.
- **The gallery's thumbnails** are made by helpers: up to six copies of this program run as `phimedia --thumbs`,
  which are asked for one file after another through pipes (`src/player/thumbs.phi` says how). They're processes
  because the decoders keep some of what they know in their library, where what's playing has it too; and a file
  that stops one stops nothing else. What's in sight is made first, then a little further on. A video's is the first
  picture from a key frame a tenth of the way in, or further on if that's all but black. The newest 400 are kept,
  in textures, and nothing's written to disk: opened again later, the gallery makes them again (a screenful of
  9-megapixel photographs takes about a second).
- **Drawing.** Every frame is a list of textured quads in one Vulkan pipeline: the vertex shader
  places pixels, the fragment shader multiplies the texture by the colour. The video is one quad of
  the video texture; the interface is quads of a 1024×1024 atlas holding a white square (flat colour),
  circles (round ends and corners, nine-sliced into rounded rectangles), icons drawn once from SVG path
  data by vectorlib, and glyphs drawn by fontlib as text first needs them. Frames are shown with
  MAILBOX where the driver has it (FIFO otherwise) and paced to the display's refresh rate.
- **The shaders** are SPIR-V assembled by `tools/make_shaders.py` (no GLSL compiler needed); its
  header says what GLSL they're equivalent to. Run it again after changing it.

## Testing

`tools/check.py` checks a build in about 15 seconds, with no window and nothing heard: it makes small files with
ffmpeg and plays them (colours, sound with a gap in it, a file read in steps, one cut short, a folder of 700
pictures). To run the player silently by hand, set `SDL_VIDEO_DRIVER=offscreen SDL_AUDIO_DRIVER=dummy`.

`phimedia --shot MS OUT [--seek S] [--pause] [--mouse X Y] [--size W H] [FILE]` plays for MS
milliseconds, writes the window's pixels to OUT (raw BGRA) and exits, printing the size and timing
counters (frames shown, skipped, and passed over undecoded; how far the picture was behind the sound; the largest
step of the clock between frames):

```
build/phimedia/phimedia --shot 3000 /tmp/shot.raw --seek 7 video.mp4
ffmpeg -f rawvideo -pixel_format bgra -video_size 1280x720 -i /tmp/shot.raw shot.png
```

Measured on an Intel Arc (Meteor Lake) laptop: 1280×720 and 1920×1080 H.264 at 30 fps and 854×480
VP8 at 25 fps show every frame with none skipped; H.264 decodes at about 6 ms a frame at
1080p (8 Mbit/s), and 1080p at 60 fps keeps up (2 of 235 skipped in 4 seconds at 15 Mbit/s). H.264 at 4K and 30 fps
(40 Mbit/s) is about 12 ms behind the sound on average; at 4K and 60 fps (59 Mbit/s), more than it can decode, it
shows between half and two thirds of the pictures, about 0.2 s behind on average and up to 1 s at worst.

## Limits

- VP9's HDR isn't made SDR (AV1's and HEVC's is): only the container says that it's HDR, and medialib doesn't read that
  yet. It looks washed out.
- Files of any size open (tested past 5 GB: MP4, MKV, AVI with OpenDML). An AVI's packets are found by reading
  it all through first, which for a file of gigabytes takes a few seconds from the disk. MPEG transport and program
  streams (.ts, .m2ts, .vob) have their streams put together in memory, so those of more than about 2 GB won't open
  yet; other kinds (MP3, FLAC, WAV, Ogg) are read as far as 4 GB.
- Seeking decodes from the key frame before the place sought; a stream with key frames far apart
  (some encoders make one every 10 s) takes a moment to seek.
- One file at a time: no playlists or subtitles yet.
- Built and tested for 64-bit Linux. The PHI code has nothing Linux-only in it, and SDL3 and Vulkan
  are on Windows too (and on macOS through MoltenVK), but it hasn't been built for those.

## A PHI 1.2 bug, fixed in 1.2.1

With PHI 1.2, in a 64-bit Linux program that calls C libraries (here SDL3 and Vulkan), an error a
**compiled** library (`.philib`) threw and caught inside itself wasn't caught: the program stopped.
medialib reports a file it can't read that way (`MdMedia.Open` throws from `OpenInner` and catches it),
so a bad file ended the player. The library's code used the wrong register for its thread's block when
the program around it calls C. PHI 1.2.1 fixed it, and its own tests now include a compiled library that
throws and catches in a program that calls C. `build.sh` still copies the libraries' sources beside the
program, as it did to work round the bug: that's how the player is built and tested.

## Licences

PHI Media is licensed under the Apache License 2.0 (`LICENSE`; `NOTICE` says what a build contains).
The libraries compiled into the program are the PHI Code Library's (Apache 2.0: its `LICENSE` and
`NOTICE` go with copies of the program) and PHI's standard library (Apache 2.0). SDL3 (zlib) and
Vulkan are the system's, and aren't shipped. The pictures in `docs/` show the PHI Code Library's
test files: MDN's CC0 `flower.mp4` and `t-rex-roar.mp3`.

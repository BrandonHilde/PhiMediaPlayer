#!/usr/bin/env python3
"""Checks a build of PHI Media, with no window and nothing heard:

    tools/check.py [build/phimedia/phimedia]

It makes its own files with ffmpeg in a folder that's taken away after, plays them with SDL's offscreen video
and its dummy sound (or, where what's heard matters, sound written to a file), and says what's not as it should be.
About twenty seconds. It needs ffmpeg and a Vulkan driver.
"""
import array
import cmath
import concurrent.futures
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

here = os.path.dirname(os.path.abspath(__file__))
program = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else here + '/../build/phimedia/phimedia')
tmp = tempfile.mkdtemp(prefix='phimedia-check-')


def at(name):
    return os.path.join(tmp, name)


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *args], check=True, stdin=subprocess.DEVNULL)


def play(name, ms, *args, sound=None, during=None):
    """Plays a file for ms; what the program said, and the picture's middle as (r, g, b)."""
    env = dict(os.environ, SDL_VIDEO_DRIVER='offscreen', SDL_AUDIO_DRIVER='disk' if sound else 'dummy')
    if sound:
        env['SDL_AUDIO_DISK_OUTPUT_FILE'] = sound
    shot = at('%s.%d.shot' % (os.path.basename(name), time.monotonic_ns()))
    p = subprocess.Popen([program, '--shot', str(ms), shot, *args, at(name)], env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if during:
        during()
    try:
        said = p.communicate(timeout=ms / 1000 + 20)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        return 'it never ended: ' + p.communicate()[0], None
    if p.returncode != 0:
        return 'it ended with %d: %s' % (p.returncode, said), None
    size = re.search(r'shot (\d+)x(\d+) format (\d+)', said)
    if not size:
        return said, None
    w, h, form = map(int, size.groups())
    with open(shot, 'rb') as f:
        f.seek((h // 2 * w + w // 2) * 4)
        middle = f.read(3)
    os.remove(shot)
    return said, tuple(middle if form == 37 else middle[::-1])      # (37: Vulkan's R8G8B8A8)


def number(said, word):
    found = re.search(r'\b%s (-?\d+)' % word, said)
    return int(found.group(1)) if found else -1


def tones(path):
    """Which second of the test sound is heard in each second: '.' for silence."""
    data = array.array('h')
    with open(path, 'rb') as f:
        got = f.read()
        data.frombytes(got[:len(got) // 4 * 4])
    heard = []
    for k in range(len(data) // 96000):
        start = k * 96000 + 43200
        x = data[start:start + 9600:2]
        if max(map(abs, x), default=0) < 200:
            heard.append('.')
            continue
        power = [abs(sum(v * cmath.exp(-2j * cmath.pi * (300 + 100 * s) * i / 48000) for i, v in enumerate(x))) for s in range(12)]
        heard.append(str(power.index(max(power))))
    return heard


# ---------------------------------------------------------------- the checks: each gives what's wrong, or None

def colours(name, *args):
    ff('-f', 'lavfi', '-i', 'color=0xD06020:s=640x360:r=10:d=2', '-pix_fmt', 'yuv420p', *args, at(name))
    said, middle = play(name, 900, '--pause', '--mouse', '5', '5')
    if middle is None or max(abs(a - b) for a, b in zip(middle, (0xD0, 0x60, 0x20))) > 4:
        return 'D0 60 20 is shown as %s' % (' '.join('%02X' % v for v in middle) if middle else said)


def colours_h264():
    return colours('c.mp4', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-colorspace', 'bt709')


def colours_vp9():
    return colours('c709.webm', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libvpx-vp9', '-cpu-used', '8',
                   '-colorspace', 'bt709', '-color_range', 'tv')


def colours_vp9_full():
    return colours('cfull.webm', '-vf', 'scale=out_color_matrix=bt709:out_range=pc', '-c:v', 'libvpx-vp9', '-cpu-used', '8',
                   '-colorspace', 'bt709', '-color_range', 'pc')


def names():
    ff('-f', 'lavfi', '-i', 'testsrc=s=320x240:r=10:d=1', '-f', 'lavfi', '-i', 'sine=d=1', '-c:v', 'mpeg4', '-c:a', 'dca',
       '-strict', '-2', '-ar', '48000', at('n.mkv'))
    said, _ = play('n.mkv', 300, '--pause')
    for word in ('Matroska', 'MPEG-4', 'DTS'):
        if word not in said:
            return 'it isn\'t called %s: %s' % (word, said)


def gap(name, codec):
    """Two seconds of the sound missing: silence as long, and the rest on time."""
    ff('-f', 'lavfi', '-i', "aevalsrc='0.2*sin(2*PI*(300+100*floor(t))*t)':s=48000:d=9", '-ac', '2', '-c:a', codec, '-f', 'matroska', at('whole.' + name))
    ff('-i', at('whole.' + name), '-c', 'copy', '-bsf:a', "noise=drop='gte(pts*tb,3)*lt(pts*tb,5)'", at(name))
    said, _ = play(name, 8300, sound=at(name + '.pcm'))
    heard = tones(at(name + '.pcm'))[:8]
    if heard[:3] + heard[5:8] != ['0', '1', '2', '5', '6', '7'] or heard[3:5] != ['.', '.']:
        return 'each second should be 0 1 2 . . 5 6 7, and is ' + ' '.join(heard)


def gap_aac():
    return gap('gap.mkv', 'aac')


def gap_opus():
    return gap('gapo.mkv', 'libopus')


def cut_short():
    """A file that's cut short while it plays: closed with a word, not the end of the program."""
    ff('-f', 'lavfi', '-i', 'testsrc2=s=1280x720:r=30:d=20', '-c:v', 'libx264', '-preset', 'ultrafast', '-b:v', '20M', at('cut.mkv'))

    def cut():
        time.sleep(1.5)
        os.truncate(at('cut.mkv'), 300000)
    said, _ = play('cut.mkv', 6000, during=cut)
    if 'cut short' not in said or 'shot ' not in said:
        return said


def mute():
    """Muted stays muted when another file's opened."""
    os.mkdir(at('two'))
    for k in ('a', 'b'):
        ff('-f', 'lavfi', '-i', 'testsrc=s=320x240:r=10:d=8', '-f', 'lavfi', '-i', 'sine=d=8', '-c:v', 'libx264', at('two/%s.mp4' % k))
    said, _ = play('two/a.mp4', 5000, '--keys', '.m.g.>.n')
    if 'opened b.mp4' not in said or 'muted true' not in said and 'muted 1' not in said:
        return said


def png(path, shade):
    def part(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    rows = b''.join(b'\0' + bytes([shade, y * 3 % 256, 90]) * 64 for y in range(48))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', 64, 48, 8, 2, 0, 0, 0)) + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b''))


def gallery():
    """A big folder on a big window: once what's near is made, it's done."""
    os.mkdir(at('many'))
    for k in range(700):
        png(at('many/%03d.png' % k), k % 256)
    said, _ = play('many', 7000, '--size', '3840', '2160')
    if number(said, 'gallery of') != 700 or not 0 < number(said, 'ms') < 5500:
        return said


def moving_avif():
    os.mkdir(at('av'))
    for name in ('one.avif', 'two.avifs', 'three.png'):
        png(at('av/' + name), 9)
    said, _ = play('av', 800)
    if number(said, 'gallery of') != 3:
        return said


def big():
    """A Matroska file over 512 MB (most of it a hole, in the middle): it opens in steps, plays past what it opened
    with, and a seek to where it's not been read yet can be stopped and set going again while it waits."""
    ff('-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25:d=20', '-f', 'lavfi', '-i', 'sine=d=20', '-c:v', 'libx264', '-g', '25',
       '-cluster_time_limit', '1000', '-live', '1', at('small.mkv'))
    with open(at('small.mkv'), 'rb') as f:
        d = f.read()
    cluster = [m.start() for m in re.finditer(b'\x1f\x43\xb6\x75', d)][3]
    hole = 700 << 20
    with open(at('big.mkv'), 'wb') as f:
        f.write(d[:cluster] + b'\xec' + struct.pack('>Q', hole | 1 << 56))
        f.seek(hole, 1)
        f.write(d[cluster:])
    said, _ = play('big.mkv', 6000)
    if not 4500000 < number(said, 'clock') < 7000000 or not 4300000 < number(said, 'shown') < 7000000:
        return 'played from the start: ' + said
    said, _ = play('big.mkv', 4000, '--seek', '12')
    if not 13000000 < number(said, 'clock') < 17000000 or number(said, 'frames') < 25:
        return 'sought: ' + said
    said, _ = play('big.mkv', 3000, '--seek', '12', '--keys', 's')
    if not 11900000 < number(said, 'clock') < 12100000 or number(said, 'shown') < 11900000:
        return 'sought and stopped: ' + said


CHECKS = [gap_aac, gap_opus, big, gallery, mute, cut_short, colours_h264, colours_vp9, colours_vp9_full, names, moving_avif]


def main():
    wrong = 0
    try:
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            for check, done in [(c, pool.submit(c)) for c in CHECKS]:
                try:
                    bad = done.result()
                except Exception as e:
                    bad = repr(e)
                wrong += bad is not None
                print('%-18s %s' % (check.__name__, 'right' if bad is None else 'WRONG: ' + bad.strip()), flush=True)
    finally:
        shutil.rmtree(tmp)
    print('all right' if wrong == 0 else '%d wrong' % wrong)
    return wrong > 0


sys.exit(main())

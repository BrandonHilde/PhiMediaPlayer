#!/usr/bin/env python3
"""Writes src/player/shaders.phi: the SPIR-V for PHI Media's two shaders, as PHI arrays of u32 words.

There is no GLSL compiler on the build machine, so the SPIR-V is assembled here by hand. The two
shaders are what this GLSL would give:

    // vertex
    layout(location = 0) in vec2 pos;          // pixels, from the top left
    layout(location = 1) in vec2 uv;
    layout(location = 2) in vec4 color;        // R8G8B8A8_UNORM
    layout(push_constant) uniform P { vec2 scale; } p;   // 2 / the target's size
    layout(location = 0) out vec2 v_uv;
    layout(location = 1) out vec4 v_color;
    void main() { gl_Position = vec4(pos * p.scale - 1.0, 0.0, 1.0); v_uv = uv; v_color = color; }

    // fragment_yuv: a video picture's three planes, made RGB by a matrix; HDR (PQ or HLG, BT.2020) made
    // SDR (BT.709): its light, its gamut, its highlights rolled off on luminance, then display gamma
    layout(set = 0, binding = 0) uniform sampler2D ty;     // R8 or R16: Y
    layout(set = 0, binding = 1) uniform sampler2D tu;     // U (Cb)
    layout(set = 0, binding = 2) uniform sampler2D tv;     // V (Cr)
    layout(push_constant) uniform Q { layout(offset = 16) vec4 r; vec4 g; vec4 b;
        vec4 hdr;              // x: 1 for PQ, y: 1 for HLG (both 0: SDR, as it is); z: 1 / (white - 0.6), white
                               // being the brightest light kept, in units of 203 nits (HDR's white);
                               // w: the knee's a, (1 - 0.6) / (white - 1)
        vec4 g0; vec4 g1; vec4 g2; } q;                  // BT.2020 to BT.709, linear (w 0)
    void main() {
        vec4 yuv1 = vec4(texture(ty, v_uv).x, texture(tu, v_uv).x, texture(tv, v_uv).x, 1.0);
        vec4 c = vec4(dot(yuv1, q.r), dot(yuv1, q.g), dot(yuv1, q.b), 0.0);
        vec4 e = clamp(c, 0.0, 1.0);
        vec4 ep = pow(e, vec4(1.0 / 78.84375));                                        // PQ
        vec4 pq = pow(max(ep - 0.8359375, 0.0) / (18.8515625 - 18.6875 * ep), vec4(1.0 / 0.1593017578125)) * (10000.0 / 203.0);
        vec4 s = mix(e * e / 3.0, (exp((e - 0.55991073) / 0.17883277) + 0.28466892) / 12.0, step(0.5, e));   // HLG
        vec4 hlg = s * pow(max(dot(s, vec4(0.2627, 0.6780, 0.0593, 0.0)), 1e-6), 0.2) * (1000.0 / 203.0);
        vec4 l2020 = pq * q.hdr.x + hlg * q.hdr.y;
        vec4 l = vec4(dot(l2020, q.g0), dot(l2020, q.g1), dot(l2020, q.g2), 0.0);
        float y = dot(l, vec4(0.2126, 0.7152, 0.0722, 0.0));       // luminance: as it is up to 0.6, then
        float t = max((y - 0.6) * q.hdr.z, 0.0);                    // a curve with the same slope there to
        float k = 0.6 + 0.4 * t * (1.0 + q.hdr.w) / (t + q.hdr.w);  // 1.0 at white (HDR's 203 nits: 0.81)
        l = l * (mix(y, k, step(0.6, y)) / max(y, 1e-6));
        vec4 h = pow(clamp(l, 0.0, 1.0), vec4(1.0 / 2.2));
        vec4 o = mix(c, h, q.hdr.x + q.hdr.y);
        out_color = vec4(o.x, o.y, o.z, 1.0) * v_color; }

    // fragment
    layout(set = 0, binding = 0) uniform sampler2D tex;
    layout(location = 0) in vec2 v_uv;
    layout(location = 1) in vec4 v_color;
    layout(location = 0) out vec4 out_color;
    void main() { out_color = texture(tex, v_uv) * v_color; }

Run it again after changing it:  python3 tools/make_shaders.py
"""

import os
import struct
import sys

# opcodes
OP_CAPABILITY = 17
OP_MEMORY_MODEL = 14
OP_ENTRY_POINT = 15
OP_EXECUTION_MODE = 16
OP_DECORATE = 71
OP_MEMBER_DECORATE = 72
OP_TYPE_VOID = 19
OP_TYPE_INT = 21
OP_TYPE_FLOAT = 22
OP_TYPE_VECTOR = 23
OP_TYPE_IMAGE = 25
OP_TYPE_SAMPLED_IMAGE = 27
OP_TYPE_STRUCT = 30
OP_TYPE_POINTER = 32
OP_TYPE_FUNCTION = 33
OP_CONSTANT = 43
OP_CONSTANT_COMPOSITE = 44
OP_FUNCTION = 54
OP_FUNCTION_END = 56
OP_VARIABLE = 59
OP_LOAD = 61
OP_STORE = 62
OP_ACCESS_CHAIN = 65
OP_COMPOSITE_CONSTRUCT = 80
OP_COMPOSITE_EXTRACT = 81
OP_IMAGE_SAMPLE_IMPLICIT_LOD = 87
OP_FSUB = 131
OP_FMUL = 133
OP_DOT = 148
OP_FADD = 129
OP_FDIV = 136
OP_VECTOR_TIMES_SCALAR = 142
OP_EXT_INST_IMPORT = 11
OP_EXT_INST = 12
GLSL_FMIN = 37
GLSL_FMAX = 40
GLSL_FCLAMP = 43
GLSL_FMIX = 46
GLSL_STEP = 48
GLSL_POW = 26
GLSL_EXP = 27
OP_LABEL = 248
OP_RETURN = 253

# enums
CAP_SHADER = 1
ADDRESSING_LOGICAL = 0
MEMORY_GLSL450 = 1
MODEL_VERTEX = 0
MODEL_FRAGMENT = 4
MODE_ORIGIN_UPPER_LEFT = 7
SC_UNIFORM_CONSTANT = 0
SC_INPUT = 1
SC_OUTPUT = 3
SC_PUSH_CONSTANT = 9
DEC_BLOCK = 2
DEC_BUILTIN = 11
DEC_LOCATION = 30
DEC_BINDING = 33
DEC_DESCRIPTOR_SET = 34
DEC_OFFSET = 35
BUILTIN_POSITION = 0
DIM_2D = 1


def text_words(s):
    data = s.encode('utf-8') + b'\0'
    while len(data) % 4:
        data += b'\0'
    return list(struct.unpack('<%dI' % (len(data) // 4), data))


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


class Module:
    def __init__(self):
        self.next_id = 1
        self.words = []

    def id(self):
        n = self.next_id
        self.next_id += 1
        return n

    def op(self, code, *operands):
        flat = []
        for o in operands:
            if isinstance(o, list):
                flat.extend(o)
            else:
                flat.append(o)
        self.words.append(((len(flat) + 1) << 16) | code)
        self.words.extend(flat)

    def finish(self):
        return [0x07230203, 0x00010000, 0, self.next_id, 0] + self.words


def vertex():
    m = Module()
    main = m.id()
    t_void, t_fn, t_float, t_v2, t_v4, t_int = (m.id() for _ in range(6))
    p_in_v2, p_in_v4, p_out_v2, p_out_v4 = (m.id() for _ in range(4))
    t_push, p_push, p_push_v2 = m.id(), m.id(), m.id()
    c_int0, c_f0, c_f1, c_one2 = (m.id() for _ in range(4))
    v_pos, v_uv, v_color, o_uv, o_color, o_position, v_push = (m.id() for _ in range(7))

    m.op(OP_CAPABILITY, CAP_SHADER)
    m.op(OP_MEMORY_MODEL, ADDRESSING_LOGICAL, MEMORY_GLSL450)
    m.op(OP_ENTRY_POINT, MODEL_VERTEX, main, text_words('main'),
         v_pos, v_uv, v_color, o_uv, o_color, o_position)
    m.op(OP_DECORATE, v_pos, DEC_LOCATION, 0)
    m.op(OP_DECORATE, v_uv, DEC_LOCATION, 1)
    m.op(OP_DECORATE, v_color, DEC_LOCATION, 2)
    m.op(OP_DECORATE, o_uv, DEC_LOCATION, 0)
    m.op(OP_DECORATE, o_color, DEC_LOCATION, 1)
    m.op(OP_DECORATE, o_position, DEC_BUILTIN, BUILTIN_POSITION)
    m.op(OP_DECORATE, t_push, DEC_BLOCK)
    m.op(OP_MEMBER_DECORATE, t_push, 0, DEC_OFFSET, 0)

    m.op(OP_TYPE_VOID, t_void)
    m.op(OP_TYPE_FUNCTION, t_fn, t_void)
    m.op(OP_TYPE_FLOAT, t_float, 32)
    m.op(OP_TYPE_VECTOR, t_v2, t_float, 2)
    m.op(OP_TYPE_VECTOR, t_v4, t_float, 4)
    m.op(OP_TYPE_INT, t_int, 32, 1)
    m.op(OP_TYPE_POINTER, p_in_v2, SC_INPUT, t_v2)
    m.op(OP_TYPE_POINTER, p_in_v4, SC_INPUT, t_v4)
    m.op(OP_TYPE_POINTER, p_out_v2, SC_OUTPUT, t_v2)
    m.op(OP_TYPE_POINTER, p_out_v4, SC_OUTPUT, t_v4)
    m.op(OP_TYPE_STRUCT, t_push, t_v2)
    m.op(OP_TYPE_POINTER, p_push, SC_PUSH_CONSTANT, t_push)
    m.op(OP_TYPE_POINTER, p_push_v2, SC_PUSH_CONSTANT, t_v2)
    m.op(OP_CONSTANT, t_int, c_int0, 0)
    m.op(OP_CONSTANT, t_float, c_f0, f32(0.0))
    m.op(OP_CONSTANT, t_float, c_f1, f32(1.0))
    m.op(OP_CONSTANT_COMPOSITE, t_v2, c_one2, c_f1, c_f1)

    m.op(OP_VARIABLE, p_in_v2, v_pos, SC_INPUT)
    m.op(OP_VARIABLE, p_in_v2, v_uv, SC_INPUT)
    m.op(OP_VARIABLE, p_in_v4, v_color, SC_INPUT)
    m.op(OP_VARIABLE, p_out_v2, o_uv, SC_OUTPUT)
    m.op(OP_VARIABLE, p_out_v4, o_color, SC_OUTPUT)
    m.op(OP_VARIABLE, p_out_v4, o_position, SC_OUTPUT)
    m.op(OP_VARIABLE, p_push, v_push, SC_PUSH_CONSTANT)

    m.op(OP_FUNCTION, t_void, main, 0, t_fn)
    m.op(OP_LABEL, m.id())
    pos = m.id()
    m.op(OP_LOAD, t_v2, pos, v_pos)
    scale_ptr = m.id()
    m.op(OP_ACCESS_CHAIN, p_push_v2, scale_ptr, v_push, c_int0)
    scale = m.id()
    m.op(OP_LOAD, t_v2, scale, scale_ptr)
    scaled = m.id()
    m.op(OP_FMUL, t_v2, scaled, pos, scale)
    moved = m.id()
    m.op(OP_FSUB, t_v2, moved, scaled, c_one2)
    x = m.id()
    m.op(OP_COMPOSITE_EXTRACT, t_float, x, moved, 0)
    y = m.id()
    m.op(OP_COMPOSITE_EXTRACT, t_float, y, moved, 1)
    position = m.id()
    m.op(OP_COMPOSITE_CONSTRUCT, t_v4, position, x, y, c_f0, c_f1)
    m.op(OP_STORE, o_position, position)
    uv = m.id()
    m.op(OP_LOAD, t_v2, uv, v_uv)
    m.op(OP_STORE, o_uv, uv)
    color = m.id()
    m.op(OP_LOAD, t_v4, color, v_color)
    m.op(OP_STORE, o_color, color)
    m.op(OP_RETURN)
    m.op(OP_FUNCTION_END)
    return m.finish()


def fragment():
    m = Module()
    main = m.id()
    t_void, t_fn, t_float, t_v2, t_v4 = (m.id() for _ in range(5))
    t_image, t_sampled, p_sampled = m.id(), m.id(), m.id()
    p_in_v2, p_in_v4, p_out_v4 = m.id(), m.id(), m.id()
    v_tex, i_uv, i_color, o_color = (m.id() for _ in range(4))

    m.op(OP_CAPABILITY, CAP_SHADER)
    m.op(OP_MEMORY_MODEL, ADDRESSING_LOGICAL, MEMORY_GLSL450)
    m.op(OP_ENTRY_POINT, MODEL_FRAGMENT, main, text_words('main'), i_uv, i_color, o_color)
    m.op(OP_EXECUTION_MODE, main, MODE_ORIGIN_UPPER_LEFT)
    m.op(OP_DECORATE, i_uv, DEC_LOCATION, 0)
    m.op(OP_DECORATE, i_color, DEC_LOCATION, 1)
    m.op(OP_DECORATE, o_color, DEC_LOCATION, 0)
    m.op(OP_DECORATE, v_tex, DEC_DESCRIPTOR_SET, 0)
    m.op(OP_DECORATE, v_tex, DEC_BINDING, 0)

    m.op(OP_TYPE_VOID, t_void)
    m.op(OP_TYPE_FUNCTION, t_fn, t_void)
    m.op(OP_TYPE_FLOAT, t_float, 32)
    m.op(OP_TYPE_VECTOR, t_v2, t_float, 2)
    m.op(OP_TYPE_VECTOR, t_v4, t_float, 4)
    # sampled type, dim, depth, arrayed, multisampled, sampled (1: with a sampler), format (Unknown)
    m.op(OP_TYPE_IMAGE, t_image, t_float, DIM_2D, 0, 0, 0, 1, 0)
    m.op(OP_TYPE_SAMPLED_IMAGE, t_sampled, t_image)
    m.op(OP_TYPE_POINTER, p_sampled, SC_UNIFORM_CONSTANT, t_sampled)
    m.op(OP_TYPE_POINTER, p_in_v2, SC_INPUT, t_v2)
    m.op(OP_TYPE_POINTER, p_in_v4, SC_INPUT, t_v4)
    m.op(OP_TYPE_POINTER, p_out_v4, SC_OUTPUT, t_v4)

    m.op(OP_VARIABLE, p_sampled, v_tex, SC_UNIFORM_CONSTANT)
    m.op(OP_VARIABLE, p_in_v2, i_uv, SC_INPUT)
    m.op(OP_VARIABLE, p_in_v4, i_color, SC_INPUT)
    m.op(OP_VARIABLE, p_out_v4, o_color, SC_OUTPUT)

    m.op(OP_FUNCTION, t_void, main, 0, t_fn)
    m.op(OP_LABEL, m.id())
    tex = m.id()
    m.op(OP_LOAD, t_sampled, tex, v_tex)
    uv = m.id()
    m.op(OP_LOAD, t_v2, uv, i_uv)
    texel = m.id()
    m.op(OP_IMAGE_SAMPLE_IMPLICIT_LOD, t_v4, texel, tex, uv)
    color = m.id()
    m.op(OP_LOAD, t_v4, color, i_color)
    result = m.id()
    m.op(OP_FMUL, t_v4, result, texel, color)
    m.op(OP_STORE, o_color, result)
    m.op(OP_RETURN)
    m.op(OP_FUNCTION_END)
    return m.finish()


def fragment_yuv():
    m = Module()
    main = m.id()
    t_void, t_fn, t_float, t_v2, t_v4, t_int = (m.id() for _ in range(6))
    t_image, t_sampled, p_sampled = m.id(), m.id(), m.id()
    p_in_v2, p_in_v4, p_out_v4 = m.id(), m.id(), m.id()
    t_push, p_push, p_push_v4 = m.id(), m.id(), m.id()
    v_ty, v_tu, v_tv, i_uv, i_color, o_color, v_push = (m.id() for _ in range(7))
    glsl = m.id()
    consts = []          # (id, type, value): scalars, then vectors made of them

    def scalar(x):
        for k, t, v in consts:
            if t == 'f' and v == x:
                return k
        k = m.id()
        consts.append((k, 'f', x))
        return k

    def vec(a, b=None, c=None, d=None):
        vals = (a, a, a, a) if b is None else (a, b, c, d)
        parts = tuple(scalar(v) for v in vals)
        for k, t, v in consts:
            if t == 'v' and v == parts:
                return k
        k = m.id()
        consts.append((k, 'v', parts))
        return k

    n_int = [m.id() for _ in range(8)]        # int constants 0 .. 7 (push constant members)

    m.op(OP_CAPABILITY, CAP_SHADER)
    m.op(OP_EXT_INST_IMPORT, glsl, text_words('GLSL.std.450'))
    m.op(OP_MEMORY_MODEL, ADDRESSING_LOGICAL, MEMORY_GLSL450)
    m.op(OP_ENTRY_POINT, MODEL_FRAGMENT, main, text_words('main'), i_uv, i_color, o_color)
    m.op(OP_EXECUTION_MODE, main, MODE_ORIGIN_UPPER_LEFT)
    m.op(OP_DECORATE, i_uv, DEC_LOCATION, 0)
    m.op(OP_DECORATE, i_color, DEC_LOCATION, 1)
    m.op(OP_DECORATE, o_color, DEC_LOCATION, 0)
    for k, v in enumerate((v_ty, v_tu, v_tv)):
        m.op(OP_DECORATE, v, DEC_DESCRIPTOR_SET, 0)
        m.op(OP_DECORATE, v, DEC_BINDING, k)
    m.op(OP_DECORATE, t_push, DEC_BLOCK)
    for k in range(7):                         # r g b hdr g0 g1 g2, from byte 16
        m.op(OP_MEMBER_DECORATE, t_push, k, DEC_OFFSET, 16 + 16 * k)

    m.op(OP_TYPE_VOID, t_void)
    m.op(OP_TYPE_FUNCTION, t_fn, t_void)
    m.op(OP_TYPE_FLOAT, t_float, 32)
    m.op(OP_TYPE_VECTOR, t_v2, t_float, 2)
    m.op(OP_TYPE_VECTOR, t_v4, t_float, 4)
    m.op(OP_TYPE_INT, t_int, 32, 1)
    m.op(OP_TYPE_IMAGE, t_image, t_float, DIM_2D, 0, 0, 0, 1, 0)
    m.op(OP_TYPE_SAMPLED_IMAGE, t_sampled, t_image)
    m.op(OP_TYPE_POINTER, p_sampled, SC_UNIFORM_CONSTANT, t_sampled)
    m.op(OP_TYPE_POINTER, p_in_v2, SC_INPUT, t_v2)
    m.op(OP_TYPE_POINTER, p_in_v4, SC_INPUT, t_v4)
    m.op(OP_TYPE_POINTER, p_out_v4, SC_OUTPUT, t_v4)
    m.op(OP_TYPE_STRUCT, t_push, *([t_v4] * 7))
    m.op(OP_TYPE_POINTER, p_push, SC_PUSH_CONSTANT, t_push)
    m.op(OP_TYPE_POINTER, p_push_v4, SC_PUSH_CONSTANT, t_v4)
    for k, c in enumerate(n_int):
        m.op(OP_CONSTANT, t_int, c, k)

    # the body first (into its own list), as its constants are found while it's written
    code = []

    def emit(opcode, *operands):
        code.append((opcode, operands))

    def new():
        return m.id()

    def ext(t, inst, *args):
        r = new()
        emit(OP_EXT_INST, t, r, glsl, inst, *args)
        return r

    def bin_(opcode, a, b, t=None):
        r = new()
        emit(opcode, t or t_v4, r, a, b)
        return r

    def dot(a, b):
        r = new()
        emit(OP_DOT, t_float, r, a, b)
        return r

    def scale(v, f):
        r = new()
        emit(OP_VECTOR_TIMES_SCALAR, t_v4, r, v, f)
        return r

    def splat(f):
        r = new()
        emit(OP_COMPOSITE_CONSTRUCT, t_v4, r, f, f, f, f)
        return r

    def member(k):
        ptr = new()
        emit(OP_ACCESS_CHAIN, p_push_v4, ptr, v_push, n_int[k])
        r = new()
        emit(OP_LOAD, t_v4, r, ptr)
        return r

    def extract(v, k):
        r = new()
        emit(OP_COMPOSITE_EXTRACT, t_float, r, v, k)
        return r

    uv = new()
    emit(OP_LOAD, t_v2, uv, i_uv)
    comps = []
    for v in (v_ty, v_tu, v_tv):
        img = new()
        emit(OP_LOAD, t_sampled, img, v)
        texel = new()
        emit(OP_IMAGE_SAMPLE_IMPLICIT_LOD, t_v4, texel, img, uv)
        comps.append(extract(texel, 0))
    yuv1 = new()
    emit(OP_COMPOSITE_CONSTRUCT, t_v4, yuv1, comps[0], comps[1], comps[2], scalar(1.0))
    qr, qg, qb, hdr, g0, g1, g2 = (member(k) for k in range(7))
    c = new()
    emit(OP_COMPOSITE_CONSTRUCT, t_v4, c, dot(yuv1, qr), dot(yuv1, qg), dot(yuv1, qb), scalar(0.0))
    e = ext(t_v4, GLSL_FCLAMP, c, vec(0.0), vec(1.0))
    # PQ
    ep = ext(t_v4, GLSL_POW, e, vec(1.0 / 78.84375))
    num = ext(t_v4, GLSL_FMAX, bin_(OP_FSUB, ep, vec(0.8359375)), vec(0.0))
    den = bin_(OP_FSUB, vec(18.8515625), bin_(OP_FMUL, vec(18.6875), ep))
    pq = bin_(OP_FMUL, ext(t_v4, GLSL_POW, bin_(OP_FDIV, num, den), vec(1.0 / 0.1593017578125)), vec(10000.0 / 203.0))
    # HLG
    lo = bin_(OP_FDIV, bin_(OP_FMUL, e, e), vec(3.0))
    hi = bin_(OP_FDIV, bin_(OP_FADD, ext(t_v4, GLSL_EXP, bin_(OP_FDIV, bin_(OP_FSUB, e, vec(0.55991073)), vec(0.17883277))), vec(0.28466892)), vec(12.0))
    sl = ext(t_v4, GLSL_FMIX, lo, hi, ext(t_v4, GLSL_STEP, vec(0.5), e))
    ys = ext(t_float, GLSL_FMAX, dot(sl, vec(0.2627, 0.6780, 0.0593, 0.0)), scalar(1e-6))
    hlg = scale(sl, bin_(OP_FMUL, ext(t_float, GLSL_POW, ys, scalar(0.2)), scalar(1000.0 / 203.0), t_float))
    l2020 = bin_(OP_FADD, scale(pq, extract(hdr, 0)), scale(hlg, extract(hdr, 1)))
    l = new()
    emit(OP_COMPOSITE_CONSTRUCT, t_v4, l, dot(l2020, g0), dot(l2020, g1), dot(l2020, g2), scalar(0.0))
    y = dot(l, vec(0.2126, 0.7152, 0.0722, 0.0))
    a = extract(hdr, 3)
    t = ext(t_float, GLSL_FMAX, bin_(OP_FMUL, bin_(OP_FSUB, y, scalar(0.6), t_float), extract(hdr, 2), t_float), scalar(0.0))
    g = bin_(OP_FDIV, bin_(OP_FMUL, t, bin_(OP_FADD, scalar(1.0), a, t_float), t_float), bin_(OP_FADD, t, a, t_float), t_float)
    k = bin_(OP_FADD, scalar(0.6), bin_(OP_FMUL, scalar(0.4), g, t_float), t_float)
    y2 = ext(t_float, GLSL_FMIX, y, k, ext(t_float, GLSL_STEP, scalar(0.6), y))
    factor = bin_(OP_FDIV, y2, ext(t_float, GLSL_FMAX, y, scalar(1e-6)), t_float)
    l = scale(l, factor)
    h = ext(t_v4, GLSL_POW, ext(t_v4, GLSL_FCLAMP, l, vec(0.0), vec(1.0)), vec(1.0 / 2.2))
    on = bin_(OP_FADD, extract(hdr, 0), extract(hdr, 1), t_float)
    o = ext(t_v4, GLSL_FMIX, c, h, splat(on))
    out = new()
    emit(OP_COMPOSITE_CONSTRUCT, t_v4, out, extract(o, 0), extract(o, 1), extract(o, 2), scalar(1.0))
    color = new()
    emit(OP_LOAD, t_v4, color, i_color)
    result = new()
    emit(OP_FMUL, t_v4, result, out, color)
    emit(OP_STORE, o_color, result)

    # the constants, then the variables, then the function
    for k, t, v in consts:
        if t == 'f':
            m.op(OP_CONSTANT, t_float, k, f32(v))
    for k, t, v in consts:
        if t == 'v':
            m.op(OP_CONSTANT_COMPOSITE, t_v4, k, *v)
    for v in (v_ty, v_tu, v_tv):
        m.op(OP_VARIABLE, p_sampled, v, SC_UNIFORM_CONSTANT)
    m.op(OP_VARIABLE, p_in_v2, i_uv, SC_INPUT)
    m.op(OP_VARIABLE, p_in_v4, i_color, SC_INPUT)
    m.op(OP_VARIABLE, p_out_v4, o_color, SC_OUTPUT)
    m.op(OP_VARIABLE, p_push, v_push, SC_PUSH_CONSTANT)
    m.op(OP_FUNCTION, t_void, main, 0, t_fn)
    m.op(OP_LABEL, m.id())
    for opcode, operands in code:
        m.op(opcode, *operands)
    m.op(OP_RETURN)
    m.op(OP_FUNCTION_END)
    return m.finish()


def phi_array(name, words):
    lines = ['\t# %d words' % len(words), '\tu32 %s:' % name]
    for i in range(0, len(words), 8):
        lines.append('\t\t' + ' '.join('0x%08X' % w for w in words[i:i + 8]))
    lines[-1] += ';'
    return '\n'.join(lines)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(root, 'src', 'player', 'shaders.phi')
    vert, frag, yuv = vertex(), fragment(), fragment_yuv()
    text = '\n'.join([
        '# The SPIR-V of PHI Media\'s shaders: written by tools/make_shaders.py, which says what they do.',
        '# Change that script and run it again, rather than this file.',
        '',
        'phi.Shaders:Library',
        '{',
        phi_array('vertex', vert),
        '',
        phi_array('fragment', frag),
        '',
        phi_array('fragment_yuv', yuv),
        '}',
        '',
    ])
    with open(out, 'w') as f:
        f.write(text)
    if '--bin' in sys.argv:
        for name, words in (('vert.spv', vert), ('frag.spv', frag)):
            with open(os.path.join(sys.argv[sys.argv.index('--bin') + 1], name), 'wb') as f:
                f.write(struct.pack('<%dI' % len(words), *words))
    print('wrote', out, len(vert), len(frag), 'and', len(yuv), 'words')


if __name__ == '__main__':
    main()

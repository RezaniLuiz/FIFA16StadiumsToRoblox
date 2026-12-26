"""Leitor dos arquivos RX3 de estadio (FIFA 16) e gravador de PNG. So usa numpy."""
import re
import struct
import zlib

import numpy as np

U = struct.unpack_from
T_NAMES, T_DECL, T_VERT, T_INDEX = 0x4C9B9EB2, 0xC28193F0, 0x00587AA1, 0x005878F4
T_NODE, T_MATERIAL, T_GROUP, T_GROUPNAME, T_TEXTURE = 0x28DA5CE2, 0x075BD958, 0x7E2480EC, 0x0DC3FFD4, 0x7A0B60DA


class RX3Error(Exception):
    pass


def _unpack(b):
    """Alguns mods guardam o RX3 dentro de um container 'chunkzip' (blocos deflate)."""
    if b[:3] == b'RX3':
        return b
    if b[:8] == b'chunkzip':
        total, _, count, align = U('>IIII', b, 12)
        out, p = [], 48
        for _ in range(count):
            p = ((p + 8 + align - 1) // align * align - 8) if align else p
            size, kind = U('>II', b, p)
            p += 8
            raw = b[p:p + size]
            out.append(raw if kind == 4 else zlib.decompress(raw, -15))
            p += size
        data = b''.join(out)
        if len(data) >= total and data[:3] == b'RX3':
            return data[:total]
    raise RX3Error('formato de arquivo desconhecido: %r' % b[:8])


class RX3:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.b = b = _unpack(f.read())
        if b[:4] != b'RX3l':
            raise RX3Error('RX3 big-endian (console) nao e suportado')
        self.sec = {}
        for i in range(U('<I', b, 12)[0]):
            kind, off, size = U('<III', b, 16 + 16 * i)
            if off + size > len(b):
                raise RX3Error('arquivo truncado')
            self.sec.setdefault(kind, []).append((off, size))

    def all(self, kind):
        return self.sec.get(kind, [])

    def cstr(self, p):
        e = self.b.index(b'\0', p)
        return self.b[p:e].decode('latin1'), e + 1

    def names(self):
        out = []
        for off, _ in self.all(T_NAMES):
            p = off + 16
            for _ in range(U('<I', self.b, off + 4)[0]):
                size = U('<I', self.b, p + 4)[0]
                out.append(self.b[p + 8:p + 8 + size].split(b'\0')[0].decode('latin1'))
                p += 8 + size
        return out


_FMT = {'3f32': ('<f4', 3), '4f32': ('<f4', 4), '2f32': ('<f4', 2), '4f16': ('<f2', 4), '2f16': ('<f2', 2), '3s10n': ('<u4', 1)}


def _column(raw, stride, count, offset, fmt):
    dtype, n = _FMT[fmt]
    size = np.dtype(dtype).itemsize * n
    a = raw.reshape(count, stride)[:, offset:offset + size]
    return np.ascontiguousarray(a).view(dtype).reshape(count, n)


def read_model(path):
    """Lista de instancias: dict(group, name, shader, tex{slot: nome}, pos, nrm, uv, uv2, tri)."""
    r = RX3(path)
    b = r.b
    meshes = []
    decls, verts, idx = r.all(T_DECL), r.all(T_VERT), r.all(T_INDEX)
    if not verts or not len(decls) == len(verts) == len(idx):
        raise RX3Error('tabelas de malha inconsistentes')
    for (d, _), (v, _), (i, _) in zip(decls, verts, idx):
        n, stride = U('<II', b, v + 4)
        count, width = U('<II', b, i + 4)
        text = b[d + 16:d + 16 + U('<I', b, d + 4)[0]].split(b'\0')[0].decode('latin1')
        raw = np.frombuffer(b, np.uint8, n * stride, v + 16)
        m = {}
        for token in text.split():
            sem, off, _, _, fmt = token.split(':')
            if sem in ('p0', 'n0', 't0', 't1') and fmt in _FMT:
                m[sem] = _column(raw, stride, n, int(off, 16), fmt)
        if 'p0' not in m:
            raise RX3Error('malha sem posicao')
        pos = m['p0'][:, :3].astype(np.float32)
        nrm = m.get('n0')
        if nrm is not None and nrm.shape[1] == 1:
            c = np.stack([(nrm[:, 0] >> s) & 1023 for s in (0, 10, 20)], 1).astype(np.int32)
            nrm = np.where(c > 511, c - 1024, c) / 511.0
        zero = np.zeros((n, 2), np.float32)
        tri = np.frombuffer(b, '<u%d' % width, count // 3 * 3, i + 16).reshape(-1, 3).astype(np.int64)
        meshes.append(dict(pos=pos, nrm=None if nrm is None else nrm.astype(np.float32),
                           uv=np.nan_to_num(m.get('t0', zero).astype(np.float32)),
                           uv2=np.nan_to_num(m.get('t1', zero).astype(np.float32)), tri=tri))
    names = r.names()
    nodes = len(r.all(T_NODE))
    tex_base = nodes + len(meshes)
    materials = []
    for off, _ in r.all(T_MATERIAL):
        shader, p = r.cstr(off + 16)
        slots = {}
        for _ in range(U('<I', b, off + 4)[0]):
            key, p = r.cstr(p)
            k = tex_base + U('<I', b, p)[0]
            p += 4
            if k < len(names):
                slots[key] = names[k]
        materials.append((shader, slots))
    groups = [r.cstr(off + 16)[0] for off, _ in r.all(T_GROUPNAME)]
    out = []
    for gi, (off, size) in enumerate(r.all(T_GROUP)):
        if size < 120:
            continue
        matrix = np.array(U('<16f', b, off + 16), np.float32).reshape(4, 4)
        for k in range(U('<I', b, off + 112)[0]):
            mi, mt = U('<II', b, off + 152 + 40 * k)
            if mi >= len(meshes) or mt >= len(materials):
                raise RX3Error('grupo aponta para malha ou material inexistente')
            m = dict(meshes[mi])
            if not np.allclose(matrix, np.eye(4), atol=1e-3):
                m['pos'] = m['pos'] @ matrix[:3, :3] + matrix[3, :3]
                if m['nrm'] is not None:
                    m['nrm'] = m['nrm'] @ matrix[:3, :3]
            m.update(group=groups[gi] if gi < len(groups) else '?', shader=materials[mt][0], tex=materials[mt][1],
                     name=names[nodes + mi] if nodes + mi < len(names) else 'malha%d' % mi)
            out.append(m)
    return out


# ---------------------------------------------------------------- texturas

def _rgb565(c):
    c = c.astype(np.int32)
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1)


def _bc4(blk):
    a0, a1 = blk[:, 0].astype(np.int32), blk[:, 1].astype(np.int32)
    pal = np.zeros((len(blk), 8), np.int32)
    pal[:, 0], pal[:, 1] = a0, a1
    big = a0 > a1
    for k in range(1, 7):
        pal[:, k + 1] = np.where(big, ((7 - k) * a0 + k * a1) // 7, ((5 - k) * a0 + k * a1) // 5 if k < 5 else (0 if k == 5 else 255))
    bits = np.zeros(len(blk), np.uint64)
    for k in range(6):
        bits |= blk[:, 2 + k].astype(np.uint64) << np.uint64(8 * k)
    ix = np.stack([(bits >> np.uint64(3 * k)) & np.uint64(7) for k in range(16)], 1).astype(np.int64)
    return np.take_along_axis(pal, ix, 1).astype(np.uint8)


def _bc1(blk, force4):
    c = np.ascontiguousarray(blk[:, :4]).view('<u2')
    c0, c1 = _rgb565(c[:, 0]), _rgb565(c[:, 1])
    pal = np.zeros((len(blk), 4, 4), np.int32)
    pal[..., 3] = 255
    pal[:, 0, :3], pal[:, 1, :3] = c0, c1
    four = (np.ones(len(blk), bool) if force4 else c[:, 0] > c[:, 1])[:, None]
    pal[:, 2, :3] = np.where(four, (2 * c0 + c1) // 3, (c0 + c1) // 2)
    pal[:, 3, :3] = np.where(four, (c0 + 2 * c1) // 3, 0)
    pal[:, 3, 3] = np.where(four[:, 0], 255, 0)
    bits = np.ascontiguousarray(blk[:, 4:8]).view('<u4')[:, 0]
    ix = np.stack([(bits >> np.uint32(2 * k)) & 3 for k in range(16)], 1).astype(np.int64)
    return np.take_along_axis(pal, ix[..., None], 1).astype(np.uint8)


def decode_texture(fmt, w, h, data):
    if fmt in (0, 1, 2, 6, 7):
        bw, bh = (w + 3) // 4, (h + 3) // 4
        size = 8 if fmt in (0, 7) else 16
        blk = np.frombuffer(data, np.uint8, bw * bh * size).reshape(-1, size)
        if fmt == 0:
            px = _bc1(blk, False)
        elif fmt in (1, 2):
            px = _bc1(blk[:, 8:], True)
            if fmt == 2:
                px[..., 3] = _bc4(blk[:, :8])
            else:
                px[..., 3] = np.stack([(blk[:, k // 2] >> (4 * (k % 2))) & 15 for k in range(16)], 1) * 17
        else:
            px = np.full((len(blk), 16, 4), 255, np.uint8)
            px[..., 0] = _bc4(blk[:, :8])
            px[..., 1] = _bc4(blk[:, 8:]) if fmt == 6 else px[..., 0]
            px[..., 2] = 255 if fmt == 6 else px[..., 0]
        return px.reshape(bh, bw, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(bh * 4, bw * 4, 4)[:h, :w]
    if fmt == 3:
        return np.frombuffer(data, np.uint8, w * h * 4).reshape(h, w, 4)[..., [2, 1, 0, 3]]
    if fmt == 4:
        g = np.frombuffer(data, np.uint8, w * h).reshape(h, w)
        return np.dstack([g, g, g, np.full_like(g, 255)])
    raise RX3Error('formato de textura %d nao suportado' % fmt)


class Textures:
    def __init__(self, path):
        self.r = RX3(path)
        self.at = {}
        for name, (off, _) in zip(self.r.names(), self.r.all(T_TEXTURE)):
            self.at.setdefault(name, off)

    def find(self, name):
        if name in self.at:
            return name
        short = re.sub(r'\.\d{3}$', '', name or '')
        return short if short in self.at else None

    def rgba(self, name, limit=None):
        """Imagem RGBA; com 'limit', usa a reducao (mipmap) ja gravada no arquivo, que e bem mais rapida."""
        off, b = self.at[name], self.r.b
        w, h, _, levels = U('<4H', b, off + 8)
        data = off + 16
        size = U('<I', b, data + 8)[0]
        while limit and levels > 1 and max(w, h) > limit and min(w, h) >= 8:
            nxt = data + 16 + size
            bw, bh = max(w // 2, 1), max(h // 2, 1)
            n = U('<I', b, nxt + 8)[0]
            if n != ((bw + 3) // 4) * ((bh + 3) // 4) * (8 if b[off + 5] == 0 else 16):
                break
            w, h, data, size, levels = bw, bh, nxt, n, levels - 1
        if not (0 < w <= 8192 and 0 < h <= 8192):
            raise RX3Error('textura %s com tamanho invalido' % name)
        return decode_texture(b[off + 5], w, h, b[data + 16:data + 16 + size])


def shrink(px, limit):
    """Reduz pela metade ate caber no limite, com media ponderada pela opacidade."""
    while max(px.shape[:2]) > limit:
        h, w = px.shape[0] // 2 * 2 or 1, px.shape[1] // 2 * 2 or 1
        f = px[:h, :w].astype(np.float32)
        a = f[..., 3:] + 1e-3
        f = np.concatenate([f[..., :3] * a, a], -1)
        if h > 1:
            f = f[0::2] + f[1::2]
        if w > 1:
            f = f[:, 0::2] + f[:, 1::2]
        n = (2 if h > 1 else 1) * (2 if w > 1 else 1)
        px = np.clip(np.concatenate([f[..., :3] / f[..., 3:], f[..., 3:] / n], -1) + .5, 0, 255).astype(np.uint8)
    return px


def write_png(path, px):
    h, w, c = px.shape
    raw = np.zeros((h, 1 + w * c), np.uint8)  # filtro 2 (diferenca vertical): arquivos bem menores
    raw[:, 0] = 2
    flat = px.reshape(h, -1)
    raw[0, 1:] = flat[0]
    raw[1:, 1:] = flat[1:] - flat[:-1]

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6 if c == 4 else 2, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(raw.tobytes(), 6)) + chunk(b'IEND', b''))

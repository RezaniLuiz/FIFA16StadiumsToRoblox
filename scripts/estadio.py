"""Converte um estadio (model.rx3 + texturas) em GLB + PNGs prontos para o Roblox."""
import json
import os
import re
import struct

import numpy as np

import rx3

MAX_TRIS = 20000          # limite do Roblox por MeshPart
STUD_CM = 28.0            # 1 stud = 28 cm
NEVER = re.compile(r'^(Sky|CollisionGeometry|Weather|TournamentDressing)', re.I)
EXTERIOR = re.compile(r'^Exterior', re.I)
SKIP_SHADER = re.compile(r'^(sky|simpleglow|rubbershadow|snowpile)', re.I)
SKIP_NAME = re.compile(r'confetti|giantflag|snow', re.I)
ALPHA_SHADER = re.compile(r'alpha|glass|concreteshadow|banner|crest|tournament', re.I)
GREY = (0.62, 0.64, 0.65)


def components(pos, tri):
    """Rotulo da ilha conectada de cada triangulo (vertices na mesma posicao contam como ligados)."""
    _, inv = np.unique(np.round(pos).astype(np.int64), axis=0, return_inverse=True)
    t = inv.reshape(-1)[tri]
    lab = np.arange(t.max() + 1)
    while True:
        low = lab[t].min(1)
        new = lab.copy()
        for k in range(3):
            np.minimum.at(new, t[:, k], low)
        new = new[new]
        if np.array_equal(new, lab):
            return lab[t[:, 0]]
        lab = new


def grid_blobs(on):
    """Rotula as manchas conectadas (8 vizinhos) de uma grade booleana."""
    lab = np.where(on, np.arange(1, on.size + 1).reshape(on.shape), 0)
    while True:
        p = np.pad(lab, 1)
        new = np.max([p[1 + i:p.shape[0] - 1 + i, 1 + j:p.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0) * on
        if np.array_equal(new, lab):
            return lab
        lab = new


SECTORS = 72


def sector(x, z):
    return np.floor((np.arctan2(z, x) / (2 * np.pi) % 1) * SECTORS).astype(int) % SECTORS


def outline(meshes, limit):
    """Contorno do estadio: raio (m) por direcao, a partir das construcoes altas ligadas ao campo."""
    use = [m for m in meshes if re.match(r'MainStadium|Roof', m['group'], re.I) and len(m['tri'])] or [m for m in meshes if len(m['tri'])]
    cell, half = 2.0, 130
    grid = np.zeros((half * 2, half * 2), bool)
    n = 7
    bary = np.array([(i / n, j / n, 1 - (i + j) / n) for i in range(n + 1) for j in range(n + 1 - i)])
    for m in use:
        p = m['pos'][m['tri']] / 100
        p = p[p[:, :, 1].max(1) > 3]
        q = np.einsum('kc,tcd->ktd', bary, p).reshape(-1, 3)[:, [0, 2]]
        q = q[np.hypot(q[:, 0], q[:, 1]) <= limit]
        c = np.floor(q / cell).astype(int) + half
        c = c[((c >= 0) & (c < half * 2)).all(1)]
        grid[c[:, 0], c[:, 1]] = True
    lab = grid_blobs(grid)
    ids, inv, count = np.unique(lab[grid], return_inverse=True, return_counts=True)
    if not len(ids):
        return np.full(SECTORS, limit)
    xy = (np.argwhere(grid) - half + .5) * cell
    gap = np.hypot(np.maximum(np.abs(xy[:, 0]) - 60, 0), np.maximum(np.abs(xy[:, 1]) - 40, 0))   # distancia ate a area do campo
    near = np.full(len(ids), 1e9)
    np.minimum.at(near, inv.reshape(-1), gap)
    good = ((near <= 25) | (count >= 0.15 * count.max()))[inv.reshape(-1)]
    r = np.zeros(SECTORS)
    np.maximum.at(r, sector(xy[good, 0], xy[good, 1]), np.hypot(xy[good, 0], xy[good, 1]))
    r = np.maximum.reduce([np.roll(r, k) for k in (-1, 0, 1)])      # direcao vazia usa a vizinha
    a = (np.arange(SECTORS) + .5) / SECTORS * 2 * np.pi               # nunca corta a area do campo (63 x 45 m)
    field = np.minimum(63 / np.maximum(np.abs(np.cos(a)), 1e-6), 45 / np.maximum(np.abs(np.sin(a)), 1e-6))
    return np.minimum(np.maximum(r, field + 5), limit) + 4


def auto_radius(meshes):
    """Raio (m) onde o estadio acaba: primeiro vazio na distribuicao de triangulos a partir do campo."""
    d = [np.hypot(*m['pos'][m['tri']].mean(1)[:, [0, 2]].T) / 100 for m in meshes if not EXTERIOR.match(m['group'])]
    h = np.histogram(np.concatenate(d), np.arange(0, 251, 5))[0].astype(float)
    total = h[:40].sum()
    for k in range(19, 38):                       # procura entre 95 m e 190 m
        if h[k:k + 2].sum() < 0.004 * total:
            return float(k * 5 + 5)
    return 190.0


def is_tree(m, tex):
    """Vegetacao: textura recortada, verde-amarelada e escura (verde de clube tem mais azul que vermelho)."""
    name = tex.find(m['tex'].get('diffuseTexture'))
    if not name or not ALPHA_SHADER.search(m['shader']):
        return False
    try:
        px = tex.cache(name)
    except (rx3.RX3Error, ValueError):
        return False
    solid = px[..., 3] > 128
    if not 0.2 < 1 - solid.mean() < 0.95:
        return False
    r, g, b = px[solid][:, :3].mean(0)
    return g > r and r > b and g > b * 1.15 and g < 140


def is_invisible(m, tex):
    """Textura toda transparente, ou plano de sombra branco: no jogo nao aparece, aqui cobriria o gramado."""
    shadow = m['shader'].startswith('concreteshadow')
    name = tex.find(m['tex'].get('diffuseTexture'))
    if not name or not ALPHA_SHADER.search(m['shader']):
        return shadow
    try:
        px = tex.cache(name)
    except (rx3.RX3Error, ValueError):
        return shadow
    return px[..., 3].max() < 8 or (shadow and px[..., :3].mean() > 215)


def crop(m, edge):
    """Remove de uma malha o que esta fora do contorno, recortando triangulos grandes na borda."""
    pos, tri = m['pos'], m['tri']
    if not len(tri):
        return

    def ratio(p):
        return np.hypot(p[..., 0], p[..., 2]) / 100 / edge[sector(p[..., 0], p[..., 2])]
    dist = ratio(pos)
    if dist.max() <= 1:
        return
    dt = dist[tri]
    lab = np.unique(components(pos, tri), return_inverse=True)[1].reshape(-1)
    mean = np.bincount(lab, dt.mean(1)) / np.bincount(lab)
    far, near = np.zeros(len(mean)), np.full(len(mean), 1e9)
    np.maximum.at(far, lab, dt.max(1))
    np.minimum.at(near, lab, np.minimum(dt.min(1), ratio(pos[tri].mean(1))))
    whole = far[lab] <= 1.06                                  # ilha perto: fica inteira
    gone = ~whole & (mean[lab] > 1) & (near[lab] > 0.75)      # ilha de fora: sai inteira
    keys = [k for k in ('pos', 'nrm', 'uv', 'uv2') if m[k] is not None]
    work = {k: m[k][tri[~whole & ~gone]] for k in keys}       # ilha que atravessa a borda: recorta
    kept = {k: [m[k][tri[whole]]] for k in keys}
    for step in range(9):
        p = work['pos']
        if not len(p):
            break
        d, c = ratio(p), p.mean(1)
        reach = np.linalg.norm(p - c[:, None], axis=2).max(1) / 100
        inside = d.max(1) <= 1
        cross = ~inside & ((np.minimum(d.min(1), ratio(c)) <= 1) | ((reach > 25) & (np.hypot(c[:, 0], c[:, 2]) / 100 - reach < edge.max())))
        big = cross & (np.linalg.norm(p - np.roll(p, 1, 1), axis=2).max(1) > 1000) & (step < 8)
        ok = inside | (~big & (ratio(c) <= 1))
        for k in keys:
            v = work[k]
            kept[k].append(v[ok])
            v = v[big]
            x, y, z = v[:, 0], v[:, 1], v[:, 2]
            xy, yz, zx = (x + y) / 2, (y + z) / 2, (z + x) / 2
            work[k] = np.concatenate([np.stack(t, 1) for t in ((x, xy, zx), (xy, y, yz), (zx, yz, z), (xy, yz, zx))])
    for k in keys:
        a = np.concatenate(kept[k])
        m[k] = a.reshape(-1, a.shape[-1])
    m['tri'] = np.arange(len(m['pos'])).reshape(-1, 3)


# ---------------------------------------------------------------- gramado

FIELD = (128.0, 88.0)      # metros cobertos pela imagem do gramado


def grass(w, h, seed):
    rng = np.random.default_rng(seed)
    v = np.zeros((h, w), np.float32)
    for k, amp in ((1, 9), (2, 6), (4, 4)):       # ruido que se repete sem emenda
        v += np.kron(rng.random((h // k, w // k), np.float32) - .5, np.ones((k, k), np.float32))[:h, :w] * amp
    px = np.empty((h, w, 4), np.float32)
    px[:] = (70, 116, 44, 255)
    px[..., :3] += v[..., None] * (0.8, 1, 0.5)
    return px


def field_image():
    """Gramado 105 x 68 m com linhas oficiais e faixas de corte (o jogo desenha isso em tempo real)."""
    w, h = 2048, 1408
    x = ((np.arange(w) + .5) / w - .5) * FIELD[0]
    y = ((np.arange(h) + .5) / h - .5) * FIELD[1]
    X, Y = np.meshgrid(x, y)
    px = grass(w, h, 1)
    px[..., :3] *= np.where(np.floor((X + 52.5) / 5.25) % 2, 1.06, 0.94)[..., None]
    aX, aY = np.abs(X), np.abs(Y)
    r = np.hypot(X, Y)
    soft = FIELD[0] / w
    line = np.zeros_like(X)

    def add(d, inside=True):                      # d = distancia ate o eixo da linha de 12 cm
        np.maximum(line, np.clip((.06 + soft / 2 - d) / soft, 0, 1) * inside, out=line)

    def box(depth, half):
        add(np.abs(aX - (52.5 - depth)), aY <= half + .06)
        add(np.abs(aY - half), (aX >= 52.5 - depth) & (aX <= 52.5))
    add(np.abs(aY - 34), aX <= 52.56)
    add(np.abs(aX - 52.5), aY <= 34.06)
    add(aX, aY <= 34)
    add(np.abs(r - 9.15))
    add(r - .05)
    box(16.5, 20.16)
    box(5.5, 9.16)
    spot = np.hypot(aX - 41.5, Y)
    add(spot - .05)
    add(np.abs(spot - 9.15), aX < 36)
    add(np.abs(np.hypot(aX - 52.5, aY - 34) - 1), (aX < 52.5) & (aY < 34))
    px[..., :3] = px[..., :3] * (1 - line[..., None]) + 238 * line[..., None]
    return np.clip(px, 0, 255).astype(np.uint8)


def paint_pitch(meshes, tex):
    done = False
    for m in meshes:
        if m['shader'] not in ('pitch', 'pitchnoline'):
            continue
        p = m['pos'] / 100
        field = m['shader'] == 'pitch'
        if field:
            m['uv'] = np.stack([p[:, 0] / FIELD[0] + .5, p[:, 2] / FIELD[1] + .5], 1).astype(np.float32)
        else:
            m['uv'] = (p[:, [0, 2]] / 16).astype(np.float32)
        m['tex'] = dict(diffuseTexture='#gramado' if field else '#grama')
        done = done or field
    tex._c['#gramado'] = field_image() if done else None
    tex._c['#grama'] = np.clip(grass(256, 256, 2), 0, 255).astype(np.uint8)
    return done


def shade(m, tex):
    """Sombra pre-calculada do jogo (ambientTexture, 2o UV) amostrada nos cantos de cada triangulo."""
    name = tex.find(m['tex'].get('ambientTexture'))
    tri = m['tri']
    if not name:
        return np.ones((len(tri), 3), np.float32)
    px = tex.rgba(name, 512)
    lum = px[..., :3].max(-1).astype(np.float32) / 255
    uv = m['uv2'][tri]
    uv = uv * 0.8 + uv.mean(1, keepdims=True) * 0.2   # puxa para dentro: evita a borda preta do atlas
    h, w = lum.shape
    x = np.floor(uv[..., 0] % 1 * w).astype(int) % w
    y = np.floor(uv[..., 1] % 1 * h).astype(int) % h
    return lum[y, x]


def build(meshes, tex, shadows):
    """Junta por grupo+textura, solda vertices repetidos e remove triangulos degenerados/duplicados."""
    buckets = {}
    for m in meshes:
        if len(m['tri']):
            name = tex.find(m['tex'].get('diffuseTexture'))
            buckets.setdefault((m['group'], name, bool(ALPHA_SHADER.search(m['shader'])), 'glass' in m['shader']), []).append(m)
    lum_all = []
    if shadows:
        for l in buckets.values():
            for m in l:
                m['ao'] = shade(m, tex)
                lum_all.append(m['ao'].reshape(-1))
        ref = max(float(np.percentile(np.concatenate(lum_all), 80)), 0.05)
    out = []
    for (group, name, alpha, glass), l in buckets.items():
        P, N, T, A = [], [], [], []
        for m in l:
            tri = m['tri']
            p = m['pos'][tri]
            face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
            size = np.linalg.norm(face, axis=1, keepdims=True)
            ok = size[:, 0] > 1e-3
            face = (face / np.maximum(size, 1e-6))[:, None]
            # a ordem dos vertices e confiavel; as normais de muitos mods nao: as ruins viram a normal da face
            nrm = m['nrm'][tri] if m['nrm'] is not None else np.zeros_like(p)
            nrm = np.where((nrm * face).sum(2, keepdims=True) > 0.05, nrm, face)
            P.append(p[ok]); N.append(nrm[ok]); T.append(m['uv'][tri][ok])
            A.append(m['ao'][ok] if shadows else np.ones((ok.sum(), 3), np.float32))
        P, N, T = (np.concatenate(a).reshape(-1, k) for a, k in ((P, 3), (N, 3), (T, 2)))
        A = np.concatenate(A).reshape(-1)
        if not len(P):
            continue
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
        key = np.concatenate([np.round(P * 2), np.round(N * 24), np.round(T * 2048)], 1).astype(np.int64)
        key = np.ascontiguousarray(key).view(np.dtype((np.void, key.shape[1] * 8))).reshape(-1)
        _, first, inv = np.unique(key, return_index=True, return_inverse=True)
        inv = inv.reshape(-1)
        ao = np.bincount(inv, A) / np.bincount(inv)
        tri = inv.reshape(-1, 3)
        tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
        if len(tri):
            same = np.take_along_axis(tri, (np.argmin(tri, 1)[:, None] + [[0, 1, 2]]) % 3, 1)   # mantem os dois lados de paredes duplas
            tri = tri[np.sort(np.unique(same, axis=0, return_index=True)[1])]
        if not len(tri):
            continue
        part = dict(group=group, tex=name, alpha=alpha, glass=glass, pos=P[first], nrm=N[first], uv=T[first], tri=tri,
                    ao=np.clip(0.35 + 0.65 * ao / ref, 0, 1) if shadows else None)
        out += split(part)
    return out


def split(p):
    """Divide pecas acima do limite no eixo mais comprido."""
    if len(p['tri']) <= MAX_TRIS:
        used, inv = np.unique(p['tri'], return_inverse=True)
        q = dict(p, tri=inv.reshape(-1, 3))
        for k in ('pos', 'nrm', 'uv', 'ao'):
            if p[k] is not None:
                q[k] = p[k][used]
        shift = np.floor(q['uv'].min(0))              # mantem o UV perto de 0..1 sem mudar a imagem
        q['uv'] = q['uv'] - shift
        return [q]
    c = p['pos'][p['tri']].mean(1)
    order = np.argsort(c[:, np.argmax(np.ptp(c, axis=0))], kind='stable')
    n = -(-len(order) // MAX_TRIS)
    return [x for ix in np.array_split(order, n) for x in split(dict(p, tri=p['tri'][ix]))]


class Tex(rx3.Textures):
    def __init__(self, path):
        super().__init__(path)
        self._c = {}

    def find(self, name):
        return name if name in self._c else super().find(name)

    def cache(self, name):
        if name not in self._c:
            self._c[name] = self.rgba(name)
        return self._c[name]


def write_glb(path, parts, images, stud_cm, floor, prefix=''):
    buf, views, acc = bytearray(), [], []

    def view(data, target=None):
        while len(buf) % 4:
            buf.append(0)
        v = dict(buffer=0, byteOffset=len(buf), byteLength=len(data))
        if target:
            v['target'] = target
        buf.extend(data)
        views.append(v)
        return len(views) - 1

    def accessor(a, comp, kind, target, **kw):
        acc.append(dict(bufferView=view(a.tobytes(), target), componentType=comp, count=len(a), type=kind, **kw))
        return len(acc) - 1

    g = dict(asset=dict(version='2.0', generator='FIFA16 para Roblox'), scene=0, samplers=[{}], images=[], textures=[], materials=[], meshes=[], nodes=[])
    mats, count = {}, {}
    for p in parts:
        mk = (p['tex'], p['mode'])
        if mk not in mats:
            pbr = dict(metallicFactor=0, roughnessFactor=0.9)
            info = images.get((p['tex'], p['mode'] != 'OPAQUE'))
            if info:
                with open(info, 'rb') as f:
                    v = view(f.read())
                g['images'].append(dict(bufferView=v, mimeType='image/png', name=os.path.splitext(os.path.basename(info))[0]))
                g['textures'].append(dict(sampler=0, source=len(g['images']) - 1))
                pbr['baseColorTexture'] = dict(index=len(g['textures']) - 1)
            else:
                pbr['baseColorFactor'] = [*GREY, 1]
            mat = dict(name=os.path.splitext(os.path.basename(info))[0] if info else 'sem_textura', pbrMetallicRoughness=pbr, alphaMode=p['mode'])
            if p['mode'] != 'OPAQUE':
                mat['doubleSided'] = True
            g['materials'].append(mat)
            mats[mk] = len(g['materials']) - 1
        pos = ((p['pos'] - [0, floor, 0]) / stud_cm).astype('<f4')
        at = dict(POSITION=accessor(pos, 5126, 'VEC3', 34962, min=pos.min(0).tolist(), max=pos.max(0).tolist()),
                  NORMAL=accessor(p['nrm'].astype('<f4'), 5126, 'VEC3', 34962),
                  TEXCOORD_0=accessor(p['uv'].astype('<f4'), 5126, 'VEC2', 34962))
        if p['ao'] is not None:
            c = np.full((len(pos), 4), 255, np.uint8)
            c[:, :3] = (p['ao'][:, None] * 255 + .5).astype(np.uint8)
            at['COLOR_0'] = accessor(c, 5121, 'VEC4', 34962, normalized=True)
        ix = accessor(p['tri'].reshape(-1).astype('<u4'), 5125, 'SCALAR', 34963)
        group = p['group'].replace('_NoShadowCast', '')
        count[group] = count.get(group, 0) + 1
        name = prefix + '%s_%02d' % (group, count[group])
        g['meshes'].append(dict(name=name, primitives=[dict(attributes=at, indices=ix, material=mats[mk])]))
        g['nodes'].append(dict(name=name, mesh=len(g['meshes']) - 1))
    for k in ('images', 'textures'):
        if not g[k]:
            del g[k]
    g['scenes'] = [dict(name='Estadio', nodes=list(range(len(g['nodes']))))]
    g.update(bufferViews=views, accessors=acc, buffers=[dict(byteLength=len(buf))])
    js = json.dumps(g, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    buf.extend(b'\0' * (-len(buf) % 4))
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(buf)) + struct.pack('<I4s', len(js), b'JSON') + js)
        f.write(struct.pack('<I4s', len(buf), b'BIN\0') + buf)


def weight(parts, images):
    files = {images[k] for k in ((p['tex'], p['mode'] != 'OPAQUE') for p in parts) if k in images}
    return sum(os.path.getsize(f) for f in files) + sum(len(p['pos']) * (32 + 4 * (p['ao'] is not None)) + p['tri'].size * 4 + 1500 for p in parts)


def write_pieces(out, parts, images, stud_cm, floor, limit):
    """Divide o estadio em varios GLB menores que o limite de envio, com um mapa das posicoes para remontar."""
    bins = []
    for p in sorted(parts, key=lambda p: (str(p['tex']), p['mode'])):
        for b in bins:
            if weight(b + [p], images) <= limit:
                b.append(p)
                break
        else:
            bins.append([p])
    os.makedirs(os.path.join(out, 'envio'), exist_ok=True)
    layout = []
    for i, b in enumerate(bins, 1):
        write_glb(os.path.join(out, 'envio', 'parte_%d.glb' % i), b, images, stud_cm, floor, 'P%d_' % i)
        count = {}
        for p in b:
            group = p['group'].replace('_NoShadowCast', '')
            count[group] = count.get(group, 0) + 1
            q = (p['pos'] - [0, floor, 0]) / stud_cm
            layout.append(dict(parte=i, nome='P%d_%s_%02d' % (i, group, count[group]), triangulos=len(p['tri']),
                               centro=[round(float(v), 3) for v in (q.min(0) + q.max(0)) / 2], tamanho=[round(float(v), 3) for v in np.ptp(q, axis=0)]))
    with open(os.path.join(out, 'envio', 'posicoes.json'), 'w', encoding='utf8') as f:
        json.dump(layout, f)


def convert(model, textures, out, radius=None, keep_exterior=False, max_tex=1024, stud_cm=STUD_CM, shadows=True, keep_trees=False, split_mb=0, drop=()):
    os.makedirs(os.path.join(out, 'texturas'), exist_ok=True)
    meshes = rx3.read_model(model)
    tex = Tex(textures)
    before = sum(len(m['tri']) for m in meshes)
    meshes = [m for m in meshes if not (NEVER.match(m['group']) or SKIP_SHADER.match(m['shader']) or SKIP_NAME.search(m['name']))]
    limit = radius or auto_radius(meshes)
    if not keep_exterior:
        meshes = [m for m in meshes if not EXTERIOR.match(m['group'])]
        edge = np.full(SECTORS, limit) if radius else outline(meshes, limit)
        for m in meshes:
            crop(m, edge)
    meshes = [m for m in meshes if not is_invisible(m, tex)]
    if not keep_trees:
        meshes = [m for m in meshes if not is_tree(m, tex)]
    has_field = paint_pitch(meshes, tex)
    parts = build(meshes, tex, shadows)
    if not parts:
        raise rx3.RX3Error('nenhuma geometria sobrou depois do corte')
    images, warnings, order = {}, [] if has_field else ['sem malha de gramado reconhecida'], {}
    for p in parts:
        p['mode'] = 'OPAQUE'
        name = p['tex']
        if not name:
            continue
        want = p['alpha']
        try:
            px = tex.cache(name)
        except (rx3.RX3Error, ValueError) as e:
            warnings.append('%s: %s' % (name, e))
            p['tex'] = None
            continue
        if want:
            a = px[..., 3]
            soft = np.mean((a > 24) & (a < 232))
            if name[0] != '#' and a.min() < 250:
                p['mode'] = 'BLEND' if p['glass'] or soft > 0.25 else 'MASK'
        k = (name, p['mode'] != 'OPAQUE')
        if k not in images:
            n = order.setdefault(name, len(order) + 1)
            f = os.path.join(out, 'texturas', 't%03d%s.png' % (n, 'a' if k[1] else ''))
            if k[1]:                                  # evita borda escura nas partes transparentes
                px = px.copy()
                clear = px[..., 3] < 8
                if clear.any() and not clear.all():
                    px[clear, :3] = px[~clear][:, :3].mean(0)
            q = rx3.shrink(px, max_tex if name != '#gramado' else 2048)
            rx3.write_png(f, q if k[1] else q[..., :3])
            images[k] = f
    pitch = [p for p in parts if p['group'] == 'Pitch']
    floor = float(np.median(pitch[0]['pos'][:, 1])) if pitch else 0.0
    if drop:
        parts = [p for p in parts if p['group'] not in drop]
        used = {p['tex'] for p in parts}
        for k in [k for k in images if k[0] not in used]:
            os.remove(images.pop(k))
    write_glb(os.path.join(out, 'estadio.glb'), parts, images, stud_cm, floor)
    if split_mb:
        write_pieces(out, parts, images, stud_cm, floor, split_mb * 1000000)
    allp = np.concatenate([p['pos'] for p in parts])
    return dict(triangulos_antes=before, triangulos_depois=int(sum(len(p['tri']) for p in parts)), pecas=len(parts),
                maior_peca=int(max(len(p['tri']) for p in parts)), texturas_png=len(images), sem_textura=sum(p['tex'] is None for p in parts),
                raio_m=limit, tamanho_studs=[round(float(v)) for v in np.ptp(allp, axis=0) / stud_cm], avisos=warnings)

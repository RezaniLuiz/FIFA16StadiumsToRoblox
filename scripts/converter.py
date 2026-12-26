"""Conversor em lote: estadios do FIFA 16 -> GLB + PNG + .blend para o Roblox.

Exemplos (pelo CONVERTER.bat):
  CONVERTER.bat                          abre o modo interativo
  CONVERTER.bat "Maracana" "Arena MRV"   converte tudo que tiver esses nomes
  CONVERTER.bat "BRA - *" --listar       so mostra o que seria convertido
"""
import argparse
import concurrent.futures as cf
import csv
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TAR = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'tar.exe')
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def long(p):
    p = os.path.abspath(p)
    return p if p.startswith('\\\\') else '\\\\?\\' + p


def plain(s):
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()


def is_game(d):
    return os.path.isdir(os.path.join(d, 'StadiumGBD')) or os.path.isdir(os.path.join(d, 'data', 'sceneassets', 'stadium'))


def find_game():
    """Procura o FIFA 16 nas raizes dos discos e nas pastas comuns de jogos (sem varrer o disco todo)."""
    if os.environ.get('FIFA16_DIR'):
        return os.environ['FIFA16_DIR']
    for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        root = letter + ':\\'
        if not os.path.isdir(root):
            continue
        for base in ('', 'Games', 'Jogos', 'Program Files', 'Program Files (x86)', 'Origin Games', r'Program Files\Origin Games',
                     r'Program Files (x86)\Origin Games', r'Program Files\EA Games'):
            try:
                for e in sorted(os.scandir(os.path.join(root, base)), key=lambda e: e.name):
                    if e.is_dir() and is_game(e.path):
                        return e.path
            except OSError:
                pass
    return None


def catalog(game):
    """Todos os estadios: pacotes do StadiumGBD e os numerados da pasta do jogo."""
    out = {}
    d = os.path.join(game, 'StadiumGBD')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        base, ext = os.path.splitext(f)
        if ext.lower() in ('.rar', '.zip'):
            out[base.strip()] = ('pacote', os.path.join(d, f))
    d = os.path.join(game, 'data', 'sceneassets', 'stadium')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        m = re.fullmatch(r'stadium_(\d+)\.rx3', f)
        if m:
            out['stadium_' + m[1]] = ('jogo', os.path.join(d, f))
    return out


def pick(cat, terms):
    names = []
    for t in terms:
        q = plain(t.strip())
        exact = [n for n in cat if plain(n) == q]
        hit = exact or [n for n in cat if (fnmatch.fnmatchcase(plain(n), q) if '*' in q else q in plain(n))]
        if not hit:
            print('  Nenhum estadio encontrado para "%s"' % t)
        names += [n for n in hit if n not in names]
    return names


def sources(kind, path, tmp, night):
    if kind == 'jogo':
        for k in ((3, 1) if night else (1, 3)):
            t = path[:-4] + '_%d_textures.rx3' % k
            if os.path.exists(t):
                return path, t
        raise RuntimeError('arquivo de texturas nao encontrado')
    listing = subprocess.run([TAR, '-tf', path], capture_output=True, creationflags=NOWIN, timeout=120).stdout.decode('utf8', 'replace')
    model, tex = choose(listing.splitlines(), night)
    if not model:
        raise RuntimeError('o pacote nao tem modelo e texturas de estadio')
    pats = ['*' + re.sub(r'([\[\]*?\\])', '?', os.path.basename(x)) for x in (model, tex)]
    subprocess.run([TAR, '-xf', path, '-C', tmp, *pats], capture_output=True, creationflags=NOWIN, timeout=600)
    found = {}
    for root, _, files in os.walk(tmp):
        for f in files:
            found.setdefault(f.lower(), os.path.join(root, f))
    try:
        return [found[os.path.basename(x).lower()] for x in (model, tex)]
    except KeyError:
        raise RuntimeError('nao foi possivel extrair o pacote (arquivo danificado?)')


def choose(files, night=False):
    """Acha modelo e texturas nas duas organizacoes usadas pelos pacotes."""
    base = {f.strip().replace('\\', '/').rsplit('/', 1)[-1].lower(): f.strip() for f in files}
    order = (3, 1) if night else (1, 3)
    if 'model.rx3' in base:
        for k in order:
            t = {1: 'texture_day.rx3', 3: 'texture_night.rx3'}[k]
            if t in base:
                return base['model.rx3'], base[t]
    for f in sorted(base):
        m = re.fullmatch(r'((?:specific)?stadium_[\d_]+?)\.rx3', f)
        for k in order if m else ():
            t = '%s_%d_textures.rx3' % (m[1], k)
            if t in base:
                return base[f], base[t]
    return None, None


def one(name, kind, path, a):
    import estadio
    start = time.time()
    final = os.path.join(a.saida, re.sub(r'[<>:"/\\|?*]', '_', name).strip(' .'))
    with tempfile.TemporaryDirectory(prefix='fifa_') as tmp:
        raw, out = os.path.join(tmp, 'r'), os.path.join(tmp, 'o')
        os.mkdir(raw)
        os.mkdir(out)
        model, tex = sources(kind, path, raw, a.noite)
        info = estadio.convert(model, tex, out, a.raio, a.manter_exterior, a.max_textura, shadows=not a.sem_sombra, keep_trees=a.manter_arvores, split_mb=a.dividir_mb,
                               drop=[g for g, off in (('Pitch', a.sem_gramado), ('AdBoard', a.sem_placas)) if off])
        info = dict(estadio=name, **info)
        if not a.sem_blender:
            p = subprocess.run([a.blender, '-b', '--factory-startup', '-noaudio', '--python-exit-code', '3', '-P', os.path.join(HERE, 'no_blender.py'),
                                '--', out, '1' if a.fbx else '0'], capture_output=True, text=True, errors='replace', creationflags=NOWIN, timeout=1200)
            if 'BLENDER_OK' not in p.stdout:
                raise RuntimeError('falha no Blender: ' + (p.stderr or p.stdout)[-600:])
        info['segundos'] = round(time.time() - start, 1)
        with open(os.path.join(out, 'info.json'), 'w', encoding='utf8') as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        os.makedirs(long(a.saida), exist_ok=True)
        if os.path.exists(long(final)):         # so chega aqui com --refazer, e so apaga pasta gerada por este conversor
            if not os.path.exists(long(os.path.join(final, 'info.json'))):
                raise RuntimeError('a pasta de saida ja existe e nao foi criada por este conversor: ' + final)
            shutil.rmtree(long(final))
        shutil.copytree(out, long(final))
    return info


def report(folder):
    rows = []
    for d in sorted(os.listdir(long(folder))):
        f = long(os.path.join(folder, d, 'info.json'))
        if os.path.exists(f):
            with open(f, encoding='utf8') as h:
                rows.append(json.load(h))
    if rows:
        with open(long(os.path.join(folder, 'relatorio.csv')), 'w', newline='', encoding='utf-8-sig') as h:
            w = csv.DictWriter(h, list(rows[0]), delimiter=';', extrasaction='ignore')
            w.writeheader()
            w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('nomes', nargs='*', help='parte do nome do estadio; aceita *')
    ap.add_argument('--jogo', default=None, help='pasta do FIFA 16 (padrao: procura sozinho)')
    ap.add_argument('--saida', default=os.path.join(os.getcwd(), 'saida'), help='pasta de saida (padrao: saida, na pasta atual)')
    ap.add_argument('--blender', default=os.environ.get('BLENDER_EXE', 'blender'))
    ap.add_argument('--listar', action='store_true', help='so lista, nao converte')
    ap.add_argument('--refazer', action='store_true', help='converte de novo os que ja existem')
    ap.add_argument('--noite', action='store_true', help='usa as texturas de noite')
    ap.add_argument('--fbx', action='store_true', help='gera tambem estadio.fbx')
    ap.add_argument('--sem-blender', action='store_true', help='so GLB e PNG (mais rapido, sem .blend e sem fotos)')
    ap.add_argument('--sem-sombra', action='store_true', help='nao grava a sombra do jogo nas cores dos vertices')
    ap.add_argument('--manter-exterior', action='store_true', help='nao remove o exterior')
    ap.add_argument('--manter-arvores', action='store_true', help='nao remove a vegetacao')
    ap.add_argument('--sem-gramado', action='store_true', help='nao inclui o gramado')
    ap.add_argument('--sem-placas', action='store_true', help='nao inclui as placas em volta do campo')
    ap.add_argument('--dividir-mb', type=float, default=0, help='gera tambem envio\\parte_N.glb com ate N MB (envio pela Open Cloud: 19)')
    ap.add_argument('--raio', type=float, help='raio do corte em metros (padrao: automatico)')
    ap.add_argument('--max-textura', type=int, default=1024, help='lado maximo dos PNG (padrao 1024)')
    ap.add_argument('--paralelo', type=int, default=2, help='quantos estadios ao mesmo tempo (padrao 2)')
    a = ap.parse_args()
    a.jogo = a.jogo or find_game()
    if not a.jogo:
        sys.exit('FIFA 16 nao encontrado. Informe a pasta: --jogo "D:\\Pasta do FIFA"')
    print('Jogo:', a.jogo)
    cat = catalog(a.jogo)
    if not cat:
        sys.exit('Nenhum estadio encontrado em ' + a.jogo)
    if not a.nomes:
        print('%d estadios disponiveis. Digite nomes separados por virgula (ex.: Maracana, Arena MRV).' % len(cat))
        try:
            a.nomes = [x for x in input('> ').split(',') if x.strip()]
        except EOFError:
            a.nomes = []
        interactive = True
    else:
        interactive = False
    names = pick(cat, a.nomes)
    for n in names:
        print('  -', n)
    print('%d estadio(s) selecionado(s).' % len(names))
    if a.listar or not names:
        return 0
    if interactive and input('Converter? (s/n) ').strip().lower() not in ('s', 'sim'):
        return 0
    todo = [n for n in names if a.refazer or not os.path.exists(long(os.path.join(a.saida, re.sub(r'[<>:"/\\|?*]', '_', n).strip(' .'), 'info.json')))]
    if len(todo) < len(names):
        print('%d ja convertido(s), pulando (use --refazer para repetir).' % (len(names) - len(todo)))
    errors = []
    with cf.ProcessPoolExecutor(max(1, min(a.paralelo, len(todo) or 1))) as ex:
        jobs = {ex.submit(one, n, *cat[n], a): n for n in todo}
        for i, j in enumerate(cf.as_completed(jobs), 1):
            n = jobs[j]
            try:
                r = j.result()
                print('[%d/%d] OK   %s: %d -> %d triangulos, %d pecas, %d PNG, %.0fs' % (
                    i, len(todo), n, r['triangulos_antes'], r['triangulos_depois'], r['pecas'], r['texturas_png'], r['segundos']), flush=True)
            except Exception as e:
                errors.append((n, ''.join(traceback.format_exception(e))))
                print('[%d/%d] ERRO %s: %s' % (i, len(todo), n, e), flush=True)
    os.makedirs(long(a.saida), exist_ok=True)
    report(a.saida)
    if errors:
        with open(long(os.path.join(a.saida, 'erros.txt')), 'w', encoding='utf8') as f:
            f.writelines('### %s\n%s\n' % e for e in errors)
    print('Pronto: %d convertido(s), %d com erro. Saida: %s' % (len(todo) - len(errors), len(errors), a.saida))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())

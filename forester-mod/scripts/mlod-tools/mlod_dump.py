import struct, sys

def cstr(b, o):
    e = b.index(b'\0', o)
    return b[o:e].decode('latin1'), e + 1

def parse(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'MLOD'
    ver, n = struct.unpack_from('<II', b, 4)
    o = 12
    lods = []
    for i in range(n):
        assert b[o:o+4] == b'P3DM', (i, o)
        o += 4
        hs, v = struct.unpack_from('<II', b, o); o += 8
        np_, nn, nf, fl2 = struct.unpack_from('<IIII', b, o); o += 16
        pts = []
        for _ in range(np_):
            x, y, z, f = struct.unpack_from('<fffI', b, o); o += 16
            pts.append((x, y, z, f))
        o += 12 * nn
        faces = []
        for _ in range(nf):
            nv, = struct.unpack_from('<I', b, o); o += 4
            vs = []
            for k in range(4):
                pi, ni, u, vv = struct.unpack_from('<IIff', b, o); o += 16
                vs.append(pi)
            fl3, = struct.unpack_from('<I', b, o); o += 4
            tex, o = cstr(b, o)
            mat, o = cstr(b, o)
            faces.append((vs[:nv], tex, mat))
        assert b[o:o+4] == b'TAGG', (i, o, b[o:o+8])
        tags = []
        while True:
            if b[o:o+4] == b'TAGG':   # the magic precedes the first tag only (not an error when absent)
                o += 4
            act = b[o]; o += 1
            name, o = cstr(b, o)
            sz, = struct.unpack_from('<I', b, o); o += 4
            data = b[o:o+sz]; o += sz
            tags.append((act, name, data))
            if name == '#EndOfFile#':
                break
        res, = struct.unpack_from('<f', b, o); o += 4
        lods.append(dict(res=res, pts=pts, faces=faces, tags=tags, np=np_, nf=nf))
    return lods

def main(path):
    lods = parse(path)
    for i, L in enumerate(lods):
        print(f"== LOD {i}: res={L['res']:g} points={L['np']} faces={L['nf']}")
        for act, name, data in L['tags']:
            if name.startswith('#'):
                if name == '#Property#':
                    k = data[:64].split(b'\0')[0].decode('latin1')
                    v = data[64:128].split(b'\0')[0].decode('latin1')
                    print(f"   prop {k} = {v}")
                elif name == '#Mass#':
                    ms = struct.unpack('<%df' % (len(data)//4), data)
                    print(f"   #Mass# total={sum(ms):.2f} over {sum(1 for m in ms if m)} points")
                elif name == '#Animation#':
                    print(f"   #Animation# {len(data)} bytes")
                else:
                    print(f"   {name} ({len(data)} bytes)")
                continue
            npnt = L['np']
            pw = data[:npnt]
            fw = data[npnt:]
            cp = sum(1 for x in pw if x)
            cf = sum(1 for x in fw if x)
            extra = ''
            if cp and not cf and cp <= 4:
                idx = [j for j, x in enumerate(pw) if x]
                extra = ' ' + ' '.join('(%.3f,%.3f,%.3f)' % L['pts'][j][:3] for j in idx)
            print(f"   sel '{name}' pts={cp} faces={cf}{extra}")


# ---- binarized (ODOL) check: what binarize actually wrote --------------------------------------------
# Usage: python mlod_dump.py <built SUG_Forester.pbo | binarized forester.p3d> [skeleton name]
# Prints the skeleton (bone, parent), every model.cfg animation as binarized (offsets/angles and the axis
# per LOD) and the skeleton bone each wheel/door/crew proxy is bound to. Heuristic reader (ODOL v56 layout
# as seen in the 0.2 build); it stops with a message rather than guessing when the layout does not match.
ANIM_TYPES = ['rotation', 'rotationX', 'rotationY', 'rotationZ', 'translation', 'translationX', 'translationY',
              'translationZ', 'direct', 'hide']


def pbo_file(path, want):
    b = open(path, 'rb').read()
    o, entries = 0, []
    while True:
        name, o = cstr(b, o)
        mime, orig, res, ts, size = struct.unpack_from('<5I', b, o); o += 20
        if name == '' and mime == 0x56657273:
            while True:
                k, o = cstr(b, o)
                if not k:
                    break
                v, o = cstr(b, o)
            continue
        if name == '':
            break
        entries.append((name, size, mime))
    for name, size, mime in entries:
        if name.lower().replace('/', '\\') == want:
            if mime == 0x43707273:
                raise SystemExit('%s is compressed in the PBO, extract it first' % name)
            return b[o:o + size]
        o += size
    raise SystemExit('%s not found in %s' % (want, path))


def odol_check(path, skel_name='SUG_Forester_Skeleton'):
    b = pbo_file(path, 'vehicles\\forester.p3d') if path.lower().endswith('.pbo') else open(path, 'rb').read()
    if b[:4] != b'ODOL':
        raise SystemExit('not a binarized (ODOL) model')
    print('ODOL version', struct.unpack_from('<I', b, 4)[0])
    o = b.find(skel_name.encode() + b'\0')
    if o < 0:
        raise SystemExit('skeleton %s not found' % skel_name)
    o += len(skel_name) + 1
    o += 1                                   # isDiscrete
    nb, = struct.unpack_from('<I', b, o); o += 4
    bones = []
    for _ in range(nb):
        n, o = cstr(b, o); p, o = cstr(b, o)
        bones.append((n, p))
    print('skeleton %s: %d bones' % (skel_name, nb))
    for i, (n, p) in enumerate(bones):
        print('   %2d %-26s parent=%s' % (i, n, p or '-'))
    anims = tail = None
    for s in range(o, min(o + 8192, len(b) - 16)):
        if b[s] != 1:
            continue
        na, t0 = struct.unpack_from('<II', b, s + 1)
        if not (0 < na < 1000 and t0 < 10):
            continue
        try:
            q, res = s + 5, []
            for _ in range(na):
                t, = struct.unpack_from('<I', b, q); q += 4
                if t >= 8:
                    raise ValueError('direct/hide animation: layout not handled')
                n, q = cstr(b, q); src, q = cstr(b, q)
                if not (n.isprintable() and src.isprintable() and n):
                    raise ValueError
                lim = struct.unpack_from('<4f', b, q); q += 16
                q += 4                                   # sourceAddress
                par = struct.unpack_from('<2f', b, q); q += 8
                res.append((t, n, src, lim, par))
            nl, = struct.unpack_from('<I', b, q); q += 4
            if not 0 < nl < 64:
                raise ValueError
            for _ in range(nl):
                nbl, = struct.unpack_from('<I', b, q); q += 4
                if nbl not in (0, nb):
                    raise ValueError
                for _ in range(nbl):
                    c, = struct.unpack_from('<I', b, q); q += 4 + 4 * c
            a2b = []
            for _ in range(nl):
                row = []
                for t, n, src, lim, par in res:
                    bi, = struct.unpack_from('<i', b, q); q += 4
                    if bi >= nb:
                        raise ValueError
                    ax = None
                    if bi != -1:
                        ax = struct.unpack_from('<6f', b, q); q += 24
                    row.append((bi, ax))
                a2b.append(row)
            anims, tail = res, a2b
            break
        except (ValueError, struct.error, UnicodeDecodeError):
            continue
    if anims is None:
        print('animations: layout not recognised, skipped')
    else:
        print('animations: %d (axis = first point, direction to the second; LOD 0 shown)' % len(anims))
        for k, (t, n, src, lim, par) in enumerate(anims):
            bi, ax = tail[0][k]
            kind = 'angle' if t < 4 else 'offset'
            axs = 'none' if ax is None else 'pos(%.3f,%.3f,%.3f) dir(%.3f,%.3f,%.3f)' % ax
            flag = ''
            if 4 <= t <= 7 and par[0] == 0 and par[1] == 0:
                flag = '   <-- ZERO OFFSETS: this animation does nothing'
            print('   %-18s %-12s src=%-16s %s0=%.4f %s1=%.4f bone=%s axis %s%s' % (
                n, ANIM_TYPES[t], src, kind, par[0], kind, par[1], bones[bi][0] if bi >= 0 else '-', axs, flag))
    print('proxies (model path -> bound skeleton bone), every LOD that has them:')
    seen = 0
    for m in re.finditer(rb'(\\[\x21-\x7e]{3,200}?)\x00', b):
        e = m.end()
        if e + 64 > len(b):
            continue
        tr = struct.unpack_from('<12f', b, e)
        if not all(abs(sum(tr[r * 3 + c] ** 2 for c in range(3)) - 1.0) < 1e-3 for r in range(3)):
            continue
        seq, sel, bone, sec = struct.unpack_from('<4i', b, e + 48)
        if not (0 <= seq < 1000 and -1 <= bone < nb and 0 <= sel < 100000):
            continue
        name = m.group(1).decode('latin1')
        bn = bones[bone][0] if bone >= 0 else '-'
        warn = ''
        if 'wheel' in name.lower().rsplit('\\', 1)[-1] and not re.fullmatch(r'wheel_\d_\d', bn):
            warn = '   <-- wheel proxy not on a wheel_X_Y bone'
        print('   %s.%03d at (%.3f,%.3f,%.3f) bone=%s%s' % (name, seq, tr[9], tr[10], tr[11], bn, warn))
        seen += 1
    print('   (%d proxy entries)' % seen)


if __name__ == '__main__':
    import re
    p = sys.argv[1]
    if p.lower().endswith('.pbo') or open(p, 'rb').read(4) == b'ODOL':
        odol_check(p, *sys.argv[2:3])
    else:
        main(p)



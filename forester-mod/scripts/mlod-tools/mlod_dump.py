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
            if b[o:o+4] == b'TAGG':
                o += 4
            else:
                print('   [no TAGG magic at', o, ']')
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

main(sys.argv[1])



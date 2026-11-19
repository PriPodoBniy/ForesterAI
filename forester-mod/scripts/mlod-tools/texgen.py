"""Procedural texture generator for SUG_Forester (numpy only).

Usage: python texgen.py <out_dir_png>
Writes PNGs named like the final PAA files (<name>.png); convert with ImageToPAA afterwards.
"""
import sys, os, zlib, struct
import numpy as np

rng = np.random.default_rng(1234)


def write_png(path, arr):
    a = np.clip(arr, 0, 255).astype(np.uint8)
    h, w = a.shape[:2]
    ch = a.shape[2]
    ctype = {3: 2, 4: 6}[ch]
    raw = b''.join(b'\0' + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ctype, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)


def blur(a, n=1):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
    return a


def noise(size, scale=1, octaves=3):
    out = np.zeros((size, size))
    amp = 1.0
    tot = 0
    for o in range(octaves):
        s = max(2, size // (scale * 2 ** (octaves - 1 - o)))
        g = rng.random((s, s))
        g = np.kron(g, np.ones((size // s + 1, size // s + 1)))[:size, :size]
        out += blur(g, 2) * amp
        tot += amp
        amp *= 0.5
    return out / tot


def color_tex(size, rgb, var=0.0, scale=4, alpha=None):
    n = noise(size, scale) - 0.5
    img = np.zeros((size, size, 4 if alpha is not None else 3))
    for i in range(3):
        img[..., i] = rgb[i] + n * var * 255
    if alpha is not None:
        img[..., 3] = alpha
    return img


def normal_tex(size, strength=0.15, scale=3):
    n = noise(size, scale)
    dx = np.roll(n, -1, 1) - np.roll(n, 1, 1)
    dy = np.roll(n, -1, 0) - np.roll(n, 1, 0)
    nx = -dx * strength * size / 8
    ny = -dy * strength * size / 8
    nz = np.ones_like(nx)
    l = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    img = np.stack([nx / l, ny / l, nz / l], -1) * 0.5 + 0.5
    return img * 255


def main(out):
    os.makedirs(out, exist_ok=True)
    S = 256
    # ---- paint: dark metallic blue
    base = (24, 40, 92)
    paint = color_tex(512, base, 0.05, 6)
    flakes = (rng.random((512, 512)) > 0.985) * 40
    paint += flakes[..., None]
    write_png(f'{out}/forester_paint_co.png', paint)
    write_png(f'{out}/forester_paint_nohq.png', normal_tex(512, 0.03, 8))
    smdi = np.zeros((512, 512, 4)); smdi[..., 0] = 215; smdi[..., 1] = 90; smdi[..., 2] = 0; smdi[..., 3] = 255
    write_png(f'{out}/forester_paint_smdi.png', smdi)
    # damaged / destroyed paint: scratched, rusty
    dmg = color_tex(512, (62, 70, 100), 0.18, 5)
    write_png(f'{out}/forester_paint_damage_co.png', dmg)
    dst = color_tex(512, (92, 62, 44), 0.30, 4)
    write_png(f'{out}/forester_paint_destruct_co.png', dst)
    # ---- chassis / underbody: dark gray metal
    write_png(f'{out}/forester_chassis_co.png', color_tex(S, (38, 38, 40), 0.10, 4))
    write_png(f'{out}/forester_chassis_nohq.png', normal_tex(S, 0.06, 4))
    smdi = np.zeros((S, S, 4)); smdi[..., 0] = 110; smdi[..., 1] = 60; smdi[..., 3] = 255
    write_png(f'{out}/forester_chassis_smdi.png', smdi)
    write_png(f'{out}/forester_chassis_destruct_co.png', color_tex(S, (70, 52, 40), 0.3, 4))
    # ---- interior: grey cloth + plastic
    write_png(f'{out}/forester_interior_co.png', color_tex(S, (72, 70, 66), 0.14, 3))
    write_png(f'{out}/forester_interior_nohq.png', normal_tex(S, 0.12, 2))
    smdi = np.zeros((S, S, 4)); smdi[..., 0] = 70; smdi[..., 1] = 0; smdi[..., 3] = 255
    write_png(f'{out}/forester_interior_smdi.png', smdi)
    write_png(f'{out}/forester_interior_as.png', np.full((S, S, 3), 255.0))
    # ---- glass (colour + alpha), exterior and interior pass share the same texture
    write_png(f'{out}/forester_glass_ca.png', color_tex(S, (70, 90, 96), 0.03, 6, alpha=105))
    smdi = np.zeros((S, S, 4)); smdi[..., 0] = 255; smdi[..., 1] = 0; smdi[..., 3] = 255
    write_png(f'{out}/forester_glass_smdi.png', smdi)
    write_png(f'{out}/forester_glass_destruct_ca.png', color_tex(S, (130, 140, 140), 0.25, 3, alpha=190))
    # ---- wheel: tyre rubber and aluminium rim
    write_png(f'{out}/forester_tyre_co.png', color_tex(S, (22, 22, 22), 0.08, 3))
    write_png(f'{out}/forester_tyre_nohq.png', normal_tex(S, 0.20, 2))
    smdi = np.zeros((S, S, 4)); smdi[..., 0] = 60; smdi[..., 1] = 0; smdi[..., 3] = 255
    write_png(f'{out}/forester_tyre_smdi.png', smdi)
    write_png(f'{out}/forester_rim_co.png', color_tex(S, (150, 152, 158), 0.06, 4))
    write_png(f'{out}/forester_rim_nohq.png', normal_tex(S, 0.04, 4))
    smdi = np.zeros((S, S, 4)); smdi[..., 0] = 230; smdi[..., 1] = 200; smdi[..., 3] = 255
    write_png(f'{out}/forester_rim_smdi.png', smdi)
    print('textures written to', out)


if __name__ == '__main__':
    main(sys.argv[1])

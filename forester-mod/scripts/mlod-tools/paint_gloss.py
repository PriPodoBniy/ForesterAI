"""Paint gloss presets: the ONE table that texgen.py (paint smdi) and build_config.py (paint rvmats) both read.

The in-game test showed the body paint blown out to white with pale mirror-like blotches (sky / trees from the env map):
forester_paint.rvmat had specular {0.55,0.55,0.6} / specularPower 240 and the smdi had G (specular intensity) 200,
B (glossiness) 190, on a (176,179,181) silver. Reference numbers of the vanilla CivilianSedan paint are NOT available
here, so these presets are a FIRST ESTIMATE of a realistic dull-metallic car paint, to be tuned in game:

    preset  rvmat specular  rvmat power  smdi G  smdi B   effective G*spec      note
    low     0.10            60           100     90       0.04  (old 0.43)      almost matt, soft sheen only
    mid     0.20            100          150     140      0.12                  DEFAULT: dull metallic, broad soft highlight
    high    0.32            150          190     175      0.24                  glossy, still ~1.8x below the old value

Switch (both tools must use the SAME preset, otherwise rvmat and texture disagree):
    texgen.py  --paint-gloss low|mid|high      (or env SUG_PAINT_GLOSS)    -> forester_paint_smdi.png
    build_config.py <PBO dir> --paint-gloss .. (or env SUG_PAINT_GLOSS)    -> forester_paint*.rvmat
Quickest retest without regenerating anything: edit specular/specularPower of PBO/SUG_Forester/data/forester_paint.rvmat
(the smdi G/B only scale it).
"""
import os

DEFAULT = 'mid'
PRESETS = {
    #         rvmat specular rgb      power  smdi G  smdi B
    'low':  dict(spec=(0.10, 0.10, 0.11), power=60, smdi_g=100.0, smdi_b=90.0),
    'mid':  dict(spec=(0.20, 0.20, 0.22), power=100, smdi_g=150.0, smdi_b=140.0),
    'high': dict(spec=(0.32, 0.32, 0.35), power=150, smdi_g=190.0, smdi_b=175.0),
}
ALBEDO = 0.85           # factor on the factory sRGB body colours (texgen scheme_cols): a lit light silver clipped to white


def name_from(argv=(), cli=None):
    """cli value > '--paint-gloss X' in argv > env SUG_PAINT_GLOSS > DEFAULT."""
    n = cli
    if n is None:
        argv = list(argv)
        if '--paint-gloss' in argv and argv.index('--paint-gloss') + 1 < len(argv):
            n = argv[argv.index('--paint-gloss') + 1]
    n = n or os.environ.get('SUG_PAINT_GLOSS') or DEFAULT
    if n not in PRESETS:
        raise SystemExit('unknown paint gloss %r, use one of %s' % (n, '/'.join(sorted(PRESETS))))
    return n


def damaged(p):
    """specular / power of forester_paint_damage and _destruct, same ratios as before (0.55 -> 0.3 -> 0.1; 240 -> 120 -> 40)."""
    d = dict(spec=tuple(round(c * 0.55, 3) for c in p['spec']), power=max(20, round(p['power'] * 0.5)))
    x = dict(spec=tuple(round(c * 0.18, 3) for c in p['spec']), power=max(10, round(p['power'] * 0.17)))
    return d, x

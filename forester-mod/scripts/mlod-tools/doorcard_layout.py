"""Door cards / closing panels: their region in the interior atlas forester_interior_co (shared by build_assets.py and
texgen.py, like paint_gloss.py). Interior workstream (branch forester/interior), report docs/reports/interior.md.

UV convention of the model: u to the right, v DOWN (v = 0 is the top row of the image), no flip anywhere.
REGION was empty in the source UV layout (largest free rectangle of the interior UV set 0: 2048-px cells x 0..543,
y 560..943); build_assets.py asserts that no source interior face has a UV inside REGION, texgen.py leaves REGION out
of the position bake and paints its tiles procedurally (2D, by the names below).

Card tiles map the door-card surface: u = position along the card (0 = front edge of the card at that height,
1 = rear edge), v = absolute height (final model frame, pre-scale units, y = 0 on the ground): v = 0 at CARD_Y_TOP,
v = 1 at CARD_Y_BOT. texgen draws the horizontal bands of the trim at the heights below, so the texture lines up with
the geometry (armrest, pocket) of every door. Swatch tiles are uniform materials; the geometry maps each face into the
inner part of its tile (TILE_PAD texels kept free for mip/bilinear bleed).
"""
ATLAS = 2048


def _px(x0, y0, x1, y1):
    return (x0 / float(ATLAS), y0 / float(ATLAS), x1 / float(ATLAS), y1 / float(ATLAS))


REGION = _px(8, 568, 536, 936)
TILES = {
    'card_front': _px(8, 568, 392, 760),     # 384 x 192: front door card (~1.9 x 1.1 model units -> ~5 mm per texel)
    'card_rear':  _px(8, 768, 312, 928),     # 304 x 160: rear door card
    'grille':     _px(400, 568, 528, 696),   # 128 x 128: round speaker grille (u, v = circle param, centre = tile centre)
    'switch':     _px(400, 704, 464, 760),   # glossy black switch pad
    'handle':     _px(472, 704, 528, 760),   # satin grey: inner door handle lever, pull handle
    'armrest':    _px(320, 768, 392, 840),   # soft vinyl armrest
    'bezel':      _px(320, 848, 392, 920),   # black recess / bezel
    'plastic':    _px(400, 768, 464, 832),   # dark grained plastic (card edges, sill ledge, pocket ends)
    'pocket':     _px(472, 768, 528, 832),   # map pocket, slightly darker
    'carpet':     _px(400, 840, 464, 904),   # dark needle-felt carpet (floor / trunk / liners seen from inside)
    'liner':      _px(472, 840, 528, 904),   # near-black textured liner (firewall, wheel-well liners, jambs, backing plates)
    # visual-2 (docs/reports/visual-2.md): engine-bay parts of engine_build.py, in the free strip under carpet / liner
    'metal':      _px(400, 906, 448, 934),   # cast aluminium: engine block, heads, intake plenum, pulleys
    'reservoir':  _px(452, 906, 496, 934),   # milky translucent-looking plastic: coolant / brake fluid reservoirs
    'accent':     _px(500, 906, 532, 934),   # yellow-orange: oil filler cap, dipstick handle
}
TILE_PAD = 3                                  # texels (of ATLAS) kept free inside each tile edge

CARD_Y_TOP = 1.84            # final frame, pre-scale model units (belt line ~1.79)
CARD_Y_BOT = 0.58            # door bottom ~0.60
# horizontal bands painted on the card tiles (final y, pre-scale): from the top
CARD_BANDS = (
    ('cap', 1.735, 9.0),          # upper hard plastic cap (window sill trim) above y 1.735
    ('upper', 1.48, 1.735),       # upper card: grained plastic
    ('insert', 1.17, 1.48),       # fabric insert around the armrest / pull handle (matches the seat cloth)
    ('lower', 0.70, 1.17),        # lower card: grained plastic (speaker, pocket)
    ('kick', -9.0, 0.70),         # scuff strip at the bottom, darker
)

# colours (sRGB) consistent with texgen INT_COL (seat fabric 66,68,74; plastic 60,60,63; dash 46,46,49)
COL = {
    'cap': (40, 40, 43), 'upper': (52, 52, 55), 'insert': (64, 66, 72), 'lower': (50, 50, 53), 'kick': (34, 34, 36),
    'grille': (30, 30, 32), 'grille_hole': (12, 12, 13), 'switch': (16, 16, 18), 'switch_mark': (120, 122, 126),
    'handle': (92, 94, 98), 'armrest': (58, 58, 62), 'bezel': (20, 20, 22), 'plastic': (48, 48, 51),
    'pocket': (40, 40, 43), 'carpet': (36, 36, 38), 'liner': (26, 26, 28),
    'metal': (118, 120, 122), 'reservoir': (188, 184, 168), 'accent': (222, 168, 34),
}
# (specular, glossiness) of the smdi, as texgen INT_SPEC
SPEC = {
    'cap': (50, 55), 'upper': (45, 60), 'insert': (14, 25), 'lower': (45, 60), 'kick': (35, 45),
    'grille': (30, 40), 'switch': (120, 160), 'handle': (140, 150), 'armrest': (40, 50), 'bezel': (60, 70),
    'plastic': (45, 60), 'pocket': (40, 50), 'carpet': (10, 20), 'liner': (20, 30),
    'metal': (90, 70), 'reservoir': (60, 90), 'accent': (80, 110),
}


def tile_inner(name):
    """(u0, v0, u1, v1) of the usable part of a tile."""
    u0, v0, u1, v1 = TILES[name]
    p = TILE_PAD / float(ATLAS)
    return (u0 + p, v0 + p, u1 - p, v1 - p)


def in_region(u, v):
    u0, v0, u1, v1 = REGION
    return u0 <= u <= u1 and v0 <= v <= v1

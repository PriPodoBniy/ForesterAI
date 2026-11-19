r"""Static checks for the SUG_Forester_Sounds addon (no game, no DayZ Tools needed). Stdlib only.

Usage:  python -I check_sounds.py [path/to/PBO/SUG_Forester_Sounds]
Exit code 0 = no errors (warnings allowed), 1 = errors.

Checks (active config.cpp, #include "..." files expanded):
  - $PBOPREFIX$ is SUG_Forester_Sounds; braces balanced (comments stripped)
  - CfgPatches requires "SUG_Forester" (so the patch applies after the main addon)
  - every soundset name in soundSetsFilter[] / soundSetsInt[] is either defined in this config's CfgSoundSets
    or listed as status 'ok' in vanilla_soundsets.txt (status 'single' = ERROR when active: verify first)
  - every soundShaders[] entry of our own soundsets is defined in our CfgSoundShaders or is a known vanilla name
  - every samples[] path (SUG_Forester_Sounds\...) exists as .ogg (or .wss) on disk: no missing audio
Draft (stageB_draft.hpp.txt, informational): lists sample files it would need and which are still missing.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PBO = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'PBO', 'SUG_Forester_Sounds'))
PREFIX = 'SUG_Forester_Sounds'

errors, warnings, infos = [], [], []


def strip_comments(t):
    t = re.sub(r'/\*.*?\*/', '', t, flags=re.S)
    return re.sub(r'//[^\n]*', '', t)


def load_vanilla():
    ok, single = set(), set()
    with open(os.path.join(HERE, 'vanilla_soundsets.txt'), encoding='utf-8') as f:
        for line in f:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                (ok if parts[1] == 'ok' else single).add(parts[0].lower())
    return ok, single


def class_block(t, name):
    """Body text of the first 'class <name>' block, or ''."""
    m = re.search(r'\bclass\s+%s\b[^{;]*\{' % re.escape(name), t)
    if not m:
        return ''
    i, depth = m.end() - 1, 0
    for j in range(i, len(t)):
        if t[j] == '{':
            depth += 1
        elif t[j] == '}':
            depth -= 1
            if depth == 0:
                return t[i + 1:j]
    return t[i + 1:]


def array_items(t, name):
    out = []
    for m in re.finditer(r'\b%s\[\]\s*=\s*\{(.*?)\};' % re.escape(name), t, re.S):
        out += re.findall(r'"([^"]+)"', m.group(1))
    return out


def defined_classes(t, section):
    body = class_block(t, section)
    return {n.lower() for n in re.findall(r'\bclass\s+(\w+)\s*(?::\s*\w+\s*)?\{', body)}


def sample_paths(t):
    return re.findall(r'"(\\?%s\\[^"]+)"' % PREFIX, t, re.I)


def sample_exists(p):
    rel = p.lstrip('\\').split('\\', 1)[1].replace('\\', os.sep)
    base = os.path.join(PBO, rel)
    return any(os.path.exists(base + ext) for ext in ('', '.ogg', '.wss'))


def read_with_includes(path, depth=0):
    """Config text with #include "file" expanded (relative to the including file), comments stripped."""
    t = strip_comments(open(path, encoding='utf-8', errors='replace').read())

    def inc(m):
        p = os.path.join(os.path.dirname(path), m.group(1).replace('\\', os.sep))
        if depth > 8 or not os.path.exists(p):
            errors.append('#include "%s" not found (from %s)' % (m.group(1), os.path.basename(path)))
            return ''
        return read_with_includes(p, depth + 1)
    return re.sub(r'^\s*#include\s+"([^"]+)"', inc, t, flags=re.M)


def check_config(path, vanilla_ok, vanilla_single):
    t = read_with_includes(path)
    if t.count('{') != t.count('}'):
        errors.append('config.cpp: braces unbalanced %d/%d' % (t.count('{'), t.count('}')))
    req = [r.lower() for r in array_items(class_block(t, 'CfgPatches'), 'requiredAddons')]
    if 'sug_forester' not in req:
        errors.append('config.cpp: requiredAddons must contain "SUG_Forester"')
    own_sets = defined_classes(t, 'CfgSoundSets')
    own_shaders = defined_classes(t, 'CfgSoundShaders')
    used = array_items(t, 'soundSetsFilter') + array_items(t, 'soundSetsInt')
    if not used:
        warnings.append('config.cpp: no soundSetsFilter[]/soundSetsInt[] entries found')
    for s in used:
        k = s.lower()
        if k in own_sets or k in vanilla_ok:
            continue
        if k in vanilla_single:
            errors.append('active soundset %s has only one public source: verify on P: first (vanilla_soundsets.txt)' % s)
        else:
            errors.append('active soundset %s is neither defined here nor in vanilla_soundsets.txt' % s)
    for sh in array_items(class_block(t, 'CfgSoundSets'), 'soundShaders'):
        if sh.lower() not in own_shaders and sh.lower() not in vanilla_ok:
            errors.append('soundShader %s not defined in CfgSoundShaders and not a listed vanilla name' % sh)
    samples = sample_paths(t)
    for p in samples:
        if not sample_exists(p):
            errors.append('missing audio file for samples[] entry %s (.ogg expected)' % p)
    for p in re.findall(r'"([^"]+\.(?:ogg|wss|wav))"', t, re.I):
        warnings.append('samples[] entries normally omit the extension: %s' % p)
    return len(used), len(samples)


def check_draft(path):
    t = strip_comments(open(path, encoding='utf-8', errors='replace').read())
    if t.count('{') != t.count('}'):
        errors.append('%s: braces unbalanced' % os.path.basename(path))
    paths = sorted(set(sample_paths(t)))
    missing = [p for p in paths if not sample_exists(p)]
    infos.append('stage B draft: %d sample files referenced, %d present, %d missing (expected until the owner consents to downloads)'
                 % (len(paths), len(paths) - len(missing), len(missing)))
    for p in missing:
        infos.append('  needs %s.ogg' % p.lstrip('\\'))


def main():
    pre = os.path.join(PBO, '$PBOPREFIX$')
    if not os.path.exists(pre) or open(pre, encoding='utf-8').read().strip() != PREFIX:
        errors.append('$PBOPREFIX$ missing or not "%s"' % PREFIX)
    vanilla_ok, vanilla_single = load_vanilla()
    nused, nsamples = check_config(os.path.join(PBO, 'config.cpp'), vanilla_ok, vanilla_single)
    draft = os.path.join(PBO, 'stageB_draft.hpp.txt')
    if os.path.exists(draft):
        check_draft(draft)
    print('checked %s: %d soundsets in class Sounds, %d own sample refs' % (PBO, nused, nsamples))
    for i in infos:
        print('INFO ', i)
    for w in warnings:
        print('WARN ', w)
    for e in errors:
        print('ERROR', e)
    print('RESULT: %s (%d errors, %d warnings)' % ('FAIL' if errors else 'OK', len(errors), len(warnings)))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())

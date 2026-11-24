r"""make_loops.py - cut DayZ-ready engine loops and one-shots with ffmpeg (stdlib only, any python 3.8+).

Output format (DayZ): .ogg Vorbis, mono, 44.1 kHz, quality 6 (q5-7 recommended), loops without fades.
Nothing is downloaded by this tool: it only processes local files you already have.

Commands
  loop     SRC OUT --start S --dur D [--xfade 0.25] [--lufs -16] [--src-rpm R --target-rpm T] [--cyl 4] [--snap]
           Cut D seconds (SOURCE time) from S, mono, 44.1 kHz, optional pitch alignment R -> T (resample, like a
           tape speed change: pitch and length change together), then make it seamless: the last --xfade seconds
           of the window are crossfaded into its head (equal-power), so the result is --xfade shorter than the
           (pitched) window and its end flows into its start. --snap trims the loop to a whole number of firing
           periods (needs --target-rpm or --src-rpm). Loudness: plain gain to --lufs integrated (EBU R128, measured
           by ffmpeg loudnorm), lowered if the true peak would exceed --tp (default -1 dBTP). Plain gain keeps
           the seam intact (a dynamic normaliser would not).
  oneshot  SRC OUT --start S --dur D [--fade-in 0.005] [--fade-out 0.05] [--lufs -16] [--src-rpm/--target-rpm]
           Start / stop / door / BOV style one-shots: short fades against clicks, same format + gain.
  rpm      SRC [--start S --dur D] [--cyl 4]
           Rough RPM estimate from the firing frequency (4-stroke: f = rpm/60 * cyl/2) by autocorrelation.
           Boxer engines have strong half-order rumble: the estimate can be half/double. Confirm by ear.
  info     FILE...            codec / channels / rate / duration via ffprobe
  batch    MANIFEST.json --src-dir DIR [--out-root DIR]
           Runs every manifest entry whose cut points are filled in; lists entries still waiting for cut points.
  selftest [--keep DIR]
           Generates SYNTHETIC engine-like audio with ffmpeg (sines + noise, stereo 48 kHz), runs loop/oneshot/rpm
           on it and checks format, length, seam continuity, loudness and pitch. Exit code 0 = all PASS.

ffmpeg/ffprobe are taken from PATH, or from env FFMPEG / FFPROBE.
"""
import argparse
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from array import array

SR = 44100
FFMPEG = os.environ.get('FFMPEG') or shutil.which('ffmpeg') or 'ffmpeg'
FFPROBE = os.environ.get('FFPROBE') or shutil.which('ffprobe') or 'ffprobe'


class ToolError(RuntimeError):
    pass


def run(cmd, data=None):
    p = subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise ToolError('%s failed (%d): %s' % (os.path.basename(cmd[0]), p.returncode, p.stderr.decode('utf-8', 'replace')[-800:]))
    return p.stdout, p.stderr.decode('utf-8', 'replace')


def to_bytes(buf):
    if sys.byteorder != 'little':
        buf = array('f', buf)
        buf.byteswap()
    return buf.tobytes()


def from_bytes(b):
    a = array('f')
    a.frombytes(b[:len(b) - len(b) % 4])
    if sys.byteorder != 'little':
        a.byteswap()
    return a


# ---- ffmpeg I/O ------------------------------------------------------------------------------------------
def decode(src, start=None, dur=None, ratio=1.0, sr=SR):
    """Mono float32 samples at sr. ratio != 1 resamples (pitch*ratio, length/ratio)."""
    af = 'aresample=%d' % sr
    if abs(ratio - 1.0) > 1e-9:
        af += ',asetrate=%.6f,aresample=%d' % (sr * ratio, sr)
    cmd = [FFMPEG, '-v', 'error', '-nostdin']
    if start is not None:
        cmd += ['-ss', '%.6f' % start]
    if dur is not None:
        cmd += ['-t', '%.6f' % dur]
    cmd += ['-i', src, '-af', af, '-ac', '1', '-f', 'f32le', '-acodec', 'pcm_f32le', '-']
    out, _ = run(cmd)
    return from_bytes(out)


def encode_ogg(buf, out, quality=6, sr=SR):
    d = os.path.dirname(os.path.abspath(out))
    os.makedirs(d, exist_ok=True)
    run([FFMPEG, '-v', 'error', '-nostdin', '-y', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
         '-c:a', 'libvorbis', '-q:a', str(quality), '-ar', str(sr), '-ac', '1', out], to_bytes(buf))


def measure_loudness(buf, sr=SR):
    """(integrated LUFS, true peak dBTP) of the buffer, via ffmpeg loudnorm analysis."""
    _, err = run([FFMPEG, '-v', 'info', '-nostdin', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
                  '-af', 'loudnorm=print_format=json', '-f', 'null', '-'], to_bytes(buf))
    m = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', err, re.S)
    if not m:
        raise ToolError('could not parse loudnorm output')
    j = json.loads(m[-1])
    return float(j['input_i']), float(j['input_tp'])


def probe(path):
    out, _ = run([FFPROBE, '-v', 'error', '-show_entries', 'stream=codec_name,channels,sample_rate:format=duration',
                  '-of', 'json', path])
    j = json.loads(out)
    s = j['streams'][0]
    return {'codec': s.get('codec_name'), 'channels': int(s.get('channels', 0)), 'rate': int(s.get('sample_rate', 0)),
            'duration': float(j['format'].get('duration', 0)), 'bytes': os.path.getsize(path)}


# ---- DSP (pure python) -----------------------------------------------------------------------------------
def firing_hz(rpm, cyl=4):
    return rpm / 60.0 * cyl / 2.0


def crossfade_loop(seg, xfade_n, curve='equalpower'):
    """Seamless loop: head [0,X) is crossfaded with the tail [L, L+X); output length L = len - X."""
    n = len(seg)
    if xfade_n <= 0 or xfade_n * 2 >= n:
        raise ToolError('crossfade %d samples does not fit a %d sample window' % (xfade_n, n))
    L = n - xfade_n
    out = array('f', seg[:L])
    for i in range(xfade_n):
        t = (i + 0.5) / xfade_n
        if curve == 'linear':
            gi, go = t, 1.0 - t
        else:
            gi, go = math.sin(t * math.pi / 2), math.cos(t * math.pi / 2)
        out[i] = seg[i] * gi + seg[L + i] * go
    return out


def apply_gain(buf, db):
    g = 10 ** (db / 20.0)
    return array('f', (max(-1.0, min(1.0, v * g)) for v in buf))


def normalise(buf, lufs, tp_max=-1.0, looped=False):
    measured = buf
    if looped and 0 < len(buf) < round(0.4 * SR):
        # Короткий луп в игре повторяется. Окну R128 не хватает одиночного цикла короче 400 мс.
        measured = buf * math.ceil(SR / len(buf))
    li, tp = measure_loudness(measured)
    gain = lufs - li if math.isfinite(li) else 0.0
    if math.isfinite(tp):
        gain = min(gain, tp_max - tp)
    return apply_gain(buf, gain), gain


def fades(buf, fin_n, fout_n):
    out = array('f', buf)
    n = len(out)
    for i in range(min(fin_n, n)):
        out[i] *= i / float(fin_n)
    for i in range(min(fout_n, n)):
        out[n - 1 - i] *= i / float(fout_n)
    return out


def estimate_rpm(src, start=None, dur=None, cyl=4, rpm_lo=500, rpm_hi=9000):
    """RPM from the firing period: normalised autocorrelation on an 8 kHz mono decode."""
    sr = 8000
    x = decode(src, start, dur if dur else 2.0, sr=sr)
    x = x[:min(len(x), 12000)]
    if len(x) < 2000:
        raise ToolError('need at least 0.25 s of audio for an rpm estimate')
    mean = sum(x) / len(x)
    x = [v - mean for v in x]
    lag_lo = max(2, int(sr / firing_hz(rpm_hi, cyl)))
    lag_hi = int(sr / firing_hz(rpm_lo, cyl)) + 1
    N = len(x) - lag_hi
    if N < 1000:
        raise ToolError('window too short for the rpm range')
    e0 = sum(v * v for v in x[:N]) or 1e-12
    r = {}
    for lag in range(lag_lo, lag_hi + 1):
        s = 0.0
        for i in range(N):
            s += x[i] * x[i + lag]
        e1 = sum(v * v for v in x[lag:lag + N]) or 1e-12
        r[lag] = s / math.sqrt(e0 * e1)
    best = max(r.values())
    # smallest lag that is a local maximum close to the global one (avoids picking 2x, 3x the period)
    lag = next(l for l in range(lag_lo + 1, lag_hi) if r[l] >= 0.9 * best and r[l] >= r[l - 1] and r[l] >= r[l + 1])
    a, b, c = r[lag - 1], r[lag], r[lag + 1]
    den = a - 2 * b + c
    frac = 0.5 * (a - c) / den if den else 0.0
    period = (lag + frac) / sr
    return 60.0 / (period * cyl / 2.0), b


# ---- commands --------------------------------------------------------------------------------------------
def pitch_ratio(a):
    if a.src_rpm and a.target_rpm:
        return float(a.target_rpm) / float(a.src_rpm)
    if a.src_rpm or a.target_rpm:
        raise ToolError('--src-rpm and --target-rpm go together')
    return 1.0


def make_loop(src, out, start, dur, xfade=0.25, lufs=-16.0, tp=-1.0, src_rpm=None, target_rpm=None, cyl=4,
              snap=False, quality=6, curve='equalpower'):
    ratio = (float(target_rpm) / float(src_rpm)) if (src_rpm and target_rpm) else 1.0
    seg = decode(src, start, dur, ratio)
    xn = int(round(xfade * SR))
    if snap:
        rpm = target_rpm or src_rpm
        if not rpm:
            raise ToolError('--snap needs --target-rpm or --src-rpm')
        per = SR / firing_hz(float(rpm), cyl)
        L = len(seg) - xn
        L2 = int(round(math.floor(L / per) * per))
        if L2 > xn:
            seg = seg[:L2 + xn]
    loop = crossfade_loop(seg, xn, curve)
    loop, gain = normalise(loop, lufs, tp, looped=True)
    encode_ogg(loop, out, quality)
    return {'out': out, 'samples': len(loop), 'seconds': len(loop) / SR, 'ratio': ratio, 'gain_db': gain}


def make_oneshot(src, out, start, dur, fade_in=0.005, fade_out=0.05, lufs=-16.0, tp=-1.0, src_rpm=None,
                 target_rpm=None, quality=6):
    ratio = (float(target_rpm) / float(src_rpm)) if (src_rpm and target_rpm) else 1.0
    seg = decode(src, start, dur, ratio)
    seg = fades(seg, int(fade_in * SR), int(fade_out * SR))
    seg, gain = normalise(seg, lufs, tp)
    encode_ogg(seg, out, quality)
    return {'out': out, 'samples': len(seg), 'seconds': len(seg) / SR, 'ratio': ratio, 'gain_db': gain}


def cmd_loop(a):
    print(json.dumps(make_loop(a.src, a.out, a.start, a.dur, a.xfade, a.lufs, a.tp, a.src_rpm, a.target_rpm, a.cyl,
                               a.snap, a.quality, a.curve)))


def cmd_oneshot(a):
    pitch_ratio(a)
    print(json.dumps(make_oneshot(a.src, a.out, a.start, a.dur, a.fade_in, a.fade_out, a.lufs, a.tp, a.src_rpm,
                                  a.target_rpm, a.quality)))


def cmd_rpm(a):
    rpm, conf = estimate_rpm(a.src, a.start, a.dur, a.cyl)
    print('estimated rpm %.0f (autocorrelation %.2f, %d cyl; half/double is possible on a boxer)' % (rpm, conf, a.cyl))


def cmd_info(a):
    for f in a.files:
        print(f, json.dumps(probe(f)))


def cmd_batch(a):
    man = json.load(open(a.manifest, encoding='utf-8'))
    root = a.out_root or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(a.manifest)), '..', '..'))
    done, waiting = 0, []
    for e in man['entries']:
        need = ['source', 'start', 'dur'] + (['src_rpm'] if e.get('target_rpm') else [])
        miss = [k for k in need if e.get(k) in (None, '')]
        if miss:
            waiting.append('%s (missing %s)' % (e['name'], ', '.join(miss)))
            continue
        src = os.path.join(a.src_dir, e['source'])
        if not os.path.exists(src):
            waiting.append('%s (source file %s not found)' % (e['name'], src))
            continue
        out = os.path.join(root, e['out'].replace('\\', os.sep).replace('/', os.sep))
        tp = e.get('tp', -1.0)
        if e.get('mode', 'loop') == 'loop':
            r = make_loop(src, out, e['start'], e['dur'], e.get('xfade', 0.25), e.get('lufs', -16), tp,
                          e.get('src_rpm'), e.get('target_rpm'), e.get('cyl', 4), e.get('snap', False))
        else:
            r = make_oneshot(src, out, e['start'], e['dur'], e.get('fade_in', 0.005), e.get('fade_out', 0.05),
                             e.get('lufs', -16), tp, e.get('src_rpm'), e.get('target_rpm'))
        done += 1
        print('OK  ', e['name'], json.dumps(r))
    for w in waiting:
        print('WAIT', w)
    print('batch: %d written, %d waiting' % (done, len(waiting)))


# ---- self test -------------------------------------------------------------------------------------------
def synth(path, rpm, seconds=6.0, cyl=4):
    """Stereo 48 kHz engine-like test tone: firing harmonics, slow wobble, pink noise. Purely synthetic."""
    f = firing_hz(rpm, cyl)
    tone = '(0.45*sin(2*PI*{f}*t)+0.25*sin(2*PI*{f2}*t+1)+0.15*sin(2*PI*{f3}*t+2)+0.08*sin(2*PI*{f4}*t))' \
           '*(0.85+0.15*sin(2*PI*3.3*t))'.format(f=f, f2=2 * f, f3=3 * f, f4=4 * f)
    run([FFMPEG, '-v', 'error', '-nostdin', '-y',
         '-f', 'lavfi', '-i', 'aevalsrc=%s|%s:s=48000:d=%g' % (tone, tone, seconds),
         '-f', 'lavfi', '-i', 'anoisesrc=c=pink:a=0.08:r=48000:d=%g:seed=7' % seconds,
         '-filter_complex', '[1]aformat=channel_layouts=stereo[n];[0][n]amix=inputs=2:normalize=0',
         '-c:a', 'pcm_s16le', path])


def seam_stats(buf):
    d = [abs(buf[i + 1] - buf[i]) for i in range(len(buf) - 1)]
    seam = abs(buf[0] - buf[-1])
    d.sort()
    return seam, d[int(0.99 * (len(d) - 1))], statistics.median(d)


def cmd_selftest(a):
    work = a.keep or tempfile.mkdtemp(prefix='sug_make_loops_')
    os.makedirs(work, exist_ok=True)
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print('%s  %-34s %s' % ('PASS' if ok else 'FAIL', name, detail))

    try:
        src = os.path.join(work, 'synthetic_3000rpm.wav')
        synth(src, 3000)
        rpm, conf = estimate_rpm(src, 1.0, 1.5)
        check('rpm estimate on source', abs(rpm - 3000) / 3000 < 0.03, '%.0f rpm (expected 3000, r=%.2f)' % (rpm, conf))

        loop_out = os.path.join(work, 'loop_2500.ogg')
        r = make_loop(src, loop_out, 1.0, 2.25, xfade=0.25, lufs=-16, src_rpm=3000, target_rpm=2500, snap=True)
        info = probe(loop_out)
        check('loop format', info['codec'] == 'vorbis' and info['channels'] == 1 and info['rate'] == SR,
              '%s %d ch %d Hz %d bytes' % (info['codec'], info['channels'], info['rate'], info['bytes']))
        expect = 2.25 / (2500 / 3000.0) - 0.25
        check('loop length', expect - 1.0 / firing_hz(2500) - 0.02 <= info['duration'] <= expect + 0.02,
              '%.3f s (window %.3f s after pitch, minus 0.25 s crossfade, snapped to firing period)' % (info['duration'], expect + 0.25))
        dec = decode(loop_out)
        seam, p99, med = seam_stats(dec)
        check('loop seam continuity', seam <= p99, 'jump at seam %.4f vs 99th pct of sample steps %.4f (median %.4f)' % (seam, p99, med))
        # the same window cut naively (no crossfade) for comparison
        raw = decode(src, 1.0, 2.0, 2500 / 3000.0)
        rs, rp99, _ = seam_stats(raw)
        print('      (naive cut without crossfade: seam jump %.4f vs 99th pct %.4f)' % (rs, rp99))
        li, tp = measure_loudness(dec)
        check('loop loudness', abs(li + 16) <= 1.0 or tp >= -1.6, '%.1f LUFS, true peak %.1f dBTP (target -16 / max -1)' % (li, tp))
        tmpwav = os.path.join(work, 'loop_2500_decoded.wav')
        run([FFMPEG, '-v', 'error', '-nostdin', '-y', '-i', loop_out, tmpwav])
        rpm2, conf2 = estimate_rpm(tmpwav, 0.2, 1.5)
        check('pitch aligned to 2500 rpm', abs(rpm2 - 2500) / 2500 < 0.03, '%.0f rpm (r=%.2f)' % (rpm2, conf2))
        # play the loop twice in a row: seam must not be louder than the body
        twice = dec + dec
        k = len(dec)
        win = [abs(twice[i + 1] - twice[i]) for i in range(k - 50, k + 50)]
        check('loop x2 joint', max(win) <= p99 * 1.5, 'max step around joint %.4f' % max(win))

        one_out = os.path.join(work, 'oneshot.ogg')
        make_oneshot(src, one_out, 0.5, 1.0, fade_in=0.005, fade_out=0.05)
        info = probe(one_out)
        d1 = decode(one_out)
        check('oneshot format+length', info['codec'] == 'vorbis' and info['channels'] == 1 and abs(info['duration'] - 1.0) < 0.02,
              '%.3f s, %d bytes' % (info['duration'], info['bytes']))
        check('oneshot fades', abs(d1[0]) < 0.02 and abs(d1[-1]) < 0.02, 'first %.4f last %.4f' % (d1[0], d1[-1]))

        short = decode(src, 1.0, 0.2)
        normalized, _ = normalise(short, -20.0, looped=True)
        li, _ = measure_loudness(normalized * 5)
        check('short loop loudness', abs(li + 20) <= 0.5, '%.1f LUFS when repeated' % li)
        normalized, _ = normalise(short, -16.0, -8.0)
        _, tp = measure_loudness(normalized)
        check('short oneshot peak ceiling', tp <= -7.9, '%.1f dBTP (max -8)' % tp)
    finally:
        if not a.keep:
            shutil.rmtree(work, ignore_errors=True)
    ok = all(results)
    print('SELFTEST: %s (%d/%d checks)%s' % ('OK' if ok else 'FAIL', sum(results), len(results),
                                             '' if not a.keep else ', files kept in ' + work))
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)

    def common(sp, loop):
        sp.add_argument('src')
        sp.add_argument('out')
        sp.add_argument('--start', type=float, required=True, help='seconds into the source')
        sp.add_argument('--dur', type=float, required=True, help='window length in source seconds')
        sp.add_argument('--lufs', type=float, default=-16.0)
        sp.add_argument('--tp', type=float, default=-1.0, help='max true peak dBTP')
        sp.add_argument('--src-rpm', type=float)
        sp.add_argument('--target-rpm', type=float)
        sp.add_argument('--quality', type=int, default=6)
        if loop:
            sp.add_argument('--xfade', type=float, default=0.25)
            sp.add_argument('--cyl', type=int, default=4)
            sp.add_argument('--snap', action='store_true')
            sp.add_argument('--curve', choices=['equalpower', 'linear'], default='equalpower')
        else:
            sp.add_argument('--fade-in', type=float, default=0.005)
            sp.add_argument('--fade-out', type=float, default=0.05)

    common(sub.add_parser('loop'), True)
    common(sub.add_parser('oneshot'), False)
    sp = sub.add_parser('rpm')
    sp.add_argument('src')
    sp.add_argument('--start', type=float)
    sp.add_argument('--dur', type=float)
    sp.add_argument('--cyl', type=int, default=4)
    sp = sub.add_parser('info')
    sp.add_argument('files', nargs='+')
    sp = sub.add_parser('batch')
    sp.add_argument('manifest')
    sp.add_argument('--src-dir', required=True)
    sp.add_argument('--out-root', help='default: forester-mod (manifest out paths are relative to it)')
    sp = sub.add_parser('selftest')
    sp.add_argument('--keep', help='keep generated files in this directory')
    a = p.parse_args(argv)
    try:
        r = {'loop': cmd_loop, 'oneshot': cmd_oneshot, 'rpm': cmd_rpm, 'info': cmd_info, 'batch': cmd_batch,
             'selftest': cmd_selftest}[a.cmd](a)
        return r or 0
    except (ToolError, FileNotFoundError) as e:
        print('ERROR', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

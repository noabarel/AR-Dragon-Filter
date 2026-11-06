"""Make the working plate from an original iPhone clip (the original is only read).

    python tools/make_plate.py "iPhoneShots/טסט מצולם מיראז׳/IMG_4577.MOV" IMG_4577_25p [--hdr]

plates/<name>.mov: ProRes 422 HQ-ish (profile 2), 1080×1920, 25 fps conform (every frame kept, the
action plays faster by 25/source fps), no audio, Rec.709. --hdr tone-maps an HLG / BT.2020 clip
(iPhone HDR video) to SDR with zscale + mobius.
"""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
FF = os.path.expandvars(r'%LOCALAPPDATA%/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
                        r'/ffmpeg-9.0.2-full_build/bin/ffmpeg.exe')
HDR_TO_SDR = ('zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,'
              'zscale=t=bt709:m=bt709:r=tv,')


def main(src, name, hdr):
    src = os.path.join(ROOT, src) if not os.path.isabs(src) else src
    out = os.path.join(ROOT, 'plates', name + '.mov')
    if os.path.abspath(out) == os.path.abspath(src) or os.path.exists(out):
        sys.exit(f'refusing to write {out} (exists or is the source)')
    vf = 'setpts=N/(25*TB),' + (HDR_TO_SDR if hdr else '') + 'scale=1080:1920:flags=lanczos,format=yuv422p10le'
    subprocess.run([FF, '-v', 'error', '-i', src, '-map', '0:v:0', '-vf', vf, '-r', '25', '-an',
                    '-c:v', 'prores_ks', '-profile:v', '2', '-vendor', 'apl0',
                    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out], check=True)
    print('->', os.path.relpath(out, ROOT))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    main(args[0], args[1], '--hdr' in sys.argv)

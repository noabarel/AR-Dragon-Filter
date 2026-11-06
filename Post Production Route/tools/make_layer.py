"""Turn the rendered PNG sequence into the deliverables:

  renders/<name>_dragon.mov    ProRes 4444 with alpha, 25 fps — the layer for Premiere / After Effects
  renders/<name>_preview.mp4   H.264, the layer over the plate — a quick look, not for the edit

    python tools/make_layer.py IMG_6732_25p          (the screen layer, render dir IMG_6732_25p)
    python tools/make_layer.py IMG_6732_25p_world    (the world layer, over the same plate)
"""
import glob, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
FF = os.path.expandvars(r'%LOCALAPPDATA%/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
                        r'/ffmpeg-9.0.2-full_build/bin/ffmpeg.exe')
RENDER_DIR = 'C:/Users/noaba/dragon_render'


def run(args):
    print(' '.join(os.path.basename(a) if os.sep in a or '/' in a else a for a in args[:3]), '…')
    subprocess.run([FF, '-v', 'error', '-y', *args], check=True)


def main(name):
    plate = name[:-len('_world')] if name.endswith('_world') else name
    seq = os.path.join(RENDER_DIR, name, '%04d.png')
    n = len(glob.glob(os.path.join(RENDER_DIR, name, '*.png')))
    out_dir = os.path.join(ROOT, 'renders')
    os.makedirs(out_dir, exist_ok=True)
    mov = os.path.join(out_dir, name + '_dragon.mov')
    mp4 = os.path.join(out_dir, name + '_preview.mp4')
    # the layer: every rendered frame, with its alpha
    run(['-framerate', '25', '-start_number', '0', '-i', seq,
         '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16',
         '-vendor', 'apl0', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', mov])
    # the check: the layer over the plate, frame for frame
    run(['-i', os.path.join(ROOT, 'plates', plate + '.mov'), '-i', mov,
         '-filter_complex', '[0:v][1:v]overlay=format=auto:shortest=1,format=yuv420p',
         '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-r', '25', mp4])
    print(f'{n} frames -> {mov}\n            {mp4}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'IMG_6732_25p')

"""Build a folder to drag onto Netlify Drop (app.netlify.com/drop): just what the live filter needs.

    python make_deploy.py <name>        →  deploy/<name>/

Never drag the whole project folder: it holds large local media that isn't in git.
deploy/ is gitignored; delete old builds whenever you like.
"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FILES = ['index.html', 'pose-worker.js', 'manifest.webmanifest', '_headers', 'icons',
         '3DAssets/dragon_animated/dragon_animated.glb']


def main(name):
    out = os.path.join(ROOT, 'deploy', name)
    if os.path.exists(out):
        shutil.rmtree(out)
    for rel in FILES:
        src, dst = os.path.join(ROOT, rel), os.path.join(out, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f'{os.path.relpath(out, ROOT)}  ({size / 1e6:.1f} MB) — drag this whole folder onto Netlify Drop')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

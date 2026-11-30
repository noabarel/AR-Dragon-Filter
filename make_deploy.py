"""Build a folder to deploy to Netlify: just what the live filter needs.

    python make_deploy.py <name>           →  deploy/<name>/   the test build (debug panel, tuning)
    python make_deploy.py <name> --prod    →  deploy/<name>/   the prod build: no debug UI, fixed
                                                               settings, worker engine, back camera

Both come from the same index.html: --prod only marks <html data-build="prod">.
Test → the ar-dragon project; prod → dragon-ar-prod (see AGENTS.md for deploying with the connector).
Never deploy the whole project folder: it holds large local media that isn't in git.
deploy/ is gitignored; delete old builds whenever you like.
"""
import os, shutil, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FILES = ['index.html', 'pose-worker.js', 'manifest.webmanifest', '_headers', 'icons',
         '3DAssets/dragon_animated/dragon_animated.glb']
HTML_TAG = '<html lang="he">'


def main(name, prod):
    out = os.path.join(ROOT, 'deploy', name)
    if os.path.exists(out):
        shutil.rmtree(out)
    for rel in FILES:
        src, dst = os.path.join(ROOT, rel), os.path.join(out, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
    if prod:
        page = os.path.join(out, 'index.html')
        html = open(page, encoding='utf-8').read()
        if html.count(HTML_TAG) != 1:
            sys.exit(f'expected exactly one {HTML_TAG} in index.html')
        open(page, 'w', encoding='utf-8', newline='').write(html.replace(HTML_TAG, '<html lang="he" data-build="prod">'))
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f'{os.path.relpath(out, ROOT)}  ({size / 1e6:.1f} MB, {"PROD" if prod else "test"} build)')


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--prod']
    if len(args) != 1:
        sys.exit(__doc__)
    main(args[0], '--prod' in sys.argv)

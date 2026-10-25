"""Local server for the Dragon Director tool.

Serves Post Production Route/ over http://localhost:5181/director/ and saves the director's
work to director/directions/<plate>.json (the previous save is kept as <plate>.prev.json).

    C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/director_server.py
"""
import json, os, shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Post Production Route/
DIRECTIONS = os.path.join(ROOT, 'director', 'directions')
PORT = 5181


def direction_path(plate):
    safe = ''.join(c for c in plate if c.isalnum() or c in '-_')
    return os.path.join(DIRECTIONS, safe + '.json')


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith('/api/') or self.path.endswith(('.json', '.html', '.js')):
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def _json(self, code, obj):
        body = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == '/api/direction':
            plate = parse_qs(url.query).get('plate', [''])[0]
            p = direction_path(plate)
            if not os.path.exists(p):
                return self._json(404, {'error': 'no direction saved yet'})
            with open(p, encoding='utf-8') as fh:
                return self._json(200, json.load(fh))
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != '/api/direction':
            return self._json(404, {'error': 'unknown endpoint'})
        plate = parse_qs(url.query).get('plate', [''])[0]
        length = int(self.headers.get('Content-Length', 0))
        try:
            data = json.loads(self.rfile.read(length).decode('utf-8'))
        except ValueError:
            return self._json(400, {'error': 'not valid JSON'})
        os.makedirs(DIRECTIONS, exist_ok=True)
        p = direction_path(plate)
        if os.path.exists(p):
            shutil.copyfile(p, p.replace('.json', '.prev.json'))
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        return self._json(200, {'saved': os.path.relpath(p, ROOT)})

    def log_message(self, fmt, *args):  # keep the console quiet apart from saves and errors
        if self.command == 'POST' or (args and str(args[1])[0] in '45'):
            super().log_message(fmt, *args)


if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Handler, directory=ROOT))
    print(f'Dragon Director: http://localhost:{PORT}/director/')
    server.serve_forever()

"""Recompute the four validation sessions and serve the visual demo locally.

Usage: python live_demo_server.py [--port 8765] [--no-browser]
Server only binds to 127.0.0.1; never exposes student data to the network.
"""
from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build_browser_demo import ROOT, build, read_payload
from demo_validation import run_demo


class Handler(BaseHTTPRequestHandler):
    payload_bytes = b''
    page_bytes = b''
    audit_bytes = b''

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path in ('/', '/OPEN_DEMO.html'):
            self.respond(200, self.page_bytes, 'text/html; charset=utf-8')
        elif path == '/api/data':
            self.respond(200, self.payload_bytes, 'application/json; charset=utf-8')
        elif path == '/api/health':
            self.respond(200, json.dumps({
                'status': 'ok',
                'source': 'validation only',
                'simulation_seed': 444,
                'events': 124,
                'scenarios': 4,
                'ml_inference': 'precomputed validation event scores',
                'risk_engine': 'Python recalculated at startup',
            }).encode('utf-8'), 'application/json; charset=utf-8')
        elif path == '/api/export/audit':
            self.respond(200, self.audit_bytes, 'text/csv; charset=utf-8',
                         filename='person1_audit_demo.csv')
        else:
            self.respond(404, b'Not found', 'text/plain; charset=utf-8')

    def respond(self, code, data, content_type, filename=None):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError, BrokenPipeError):
            pass

    def log_message(self, format, *args):
        if self.path not in ('/api/health',):
            super().log_message(format, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default=8765, type=int, help='localhost port (default 8765)')
    parser.add_argument('--no-browser', action='store_true', help='do not open browser automatically')
    a = parser.parse_args()
    print('Recalculating the four demo sessions using data included in the package...', flush=True)
    _, highlights = run_demo(
        ROOT / 'data/events.csv',
        ROOT / 'data/sessions.csv',
        ROOT / 'data/ml_risk_validation_new.csv',
        ROOT / 'person4_config_reference.json',
        ROOT / 'results',
    )
    build()
    Handler.payload_bytes = json.dumps(read_payload(), ensure_ascii=False, allow_nan=False).encode('utf-8')
    Handler.page_bytes = (ROOT / 'OPEN_DEMO.html').read_bytes()
    Handler.audit_bytes = (ROOT / 'results/person1_audit_demo.csv').read_bytes()
    server = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    url = f'http://127.0.0.1:{a.port}/'
    print(f'\nREADY — Open this URL in your browser: {url}', flush=True)
    print('Click the four scenario cards, then Play or Jump to key event.', flush=True)
    print('Press Ctrl+C in this terminal to stop the local demo server.\n', flush=True)
    if not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever(poll_interval=0.1)
    except KeyboardInterrupt:
        print('\nServer stopped.')
    finally:
        server.server_close()
    assert len(highlights) == 4


if __name__ == '__main__':
    main()

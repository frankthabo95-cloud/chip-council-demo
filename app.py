import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer

HTML = '<!doctype html><title>Chip Council Demo</title><h1>Chip Council Demo</h1><p>Live on Render free tier. No secrets.</p><p><a href="/health">/health</a></p>'

class H(BaseHTTPRequestHandler):
  def do_GET(self):
    if self.path == '/health':
      body = json.dumps({'status':'ok','service':'chip-council-demo'}).encode()
      self.send_response(200); self.send_header('Content-Type','application/json')
    else:
      body = HTML.encode()
      self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8')
    self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
  def log_message(self, *a): pass

if __name__ == '__main__':
  port = int(os.environ.get('PORT','10000'))
  HTTPServer(('0.0.0.0', port), H).serve_forever()

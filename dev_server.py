"""Small local server using the same BaseHTTPRequestHandler as Vercel."""
from http.server import ThreadingHTTPServer

from api.chat import handler

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), handler)
    print("Wayfarer Travel Desk: http://127.0.0.1:8000")
    server.serve_forever()

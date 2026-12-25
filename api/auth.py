"""Vercel authentication endpoint."""
from app import Handler
class handler(Handler):
    def do_GET(self):
        self.path="/api/auth"
        super().do_GET()
    def do_POST(self):
        self.path="/api/auth"
        super().do_POST()

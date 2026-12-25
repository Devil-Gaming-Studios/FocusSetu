"""Vercel Python function for /api/demo."""
from app import Handler

class handler(Handler):
    """Reuse the tested HTTP implementation on Vercel."""
    # This endpoint is explicitly bound by file-based routing.
    def do_GET(self):
        self.path = "/api/demo"
        super().do_GET()

    def do_POST(self):
        self.path = "/api/demo"
        super().do_POST()

"""Vercel Python function for /api/plan."""
from app import Handler

class handler(Handler):
    """Reuse the tested HTTP implementation on Vercel."""
    # This endpoint is explicitly bound by file-based routing.
    def do_GET(self):
        self.path = "/api/plan"
        super().do_GET()

    def do_POST(self):
        self.path = "/api/plan"
        super().do_POST()

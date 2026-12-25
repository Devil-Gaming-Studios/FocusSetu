"""Vercel durable leaderboard and community function."""
from app import Handler
class handler(Handler):
    def do_GET(self):
        self.path="/api/leaderboard"
        super().do_GET()
    def do_POST(self):
        self.path="/api/leaderboard"
        super().do_POST()

import os, threading, logging
from urllib.parse import quote
from django.shortcuts import redirect

PROTECTED = {"/cart.html"}                      # static pages that need a login
ASSETS = (".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".mp4", ".ico", ".woff2")
OPEN = {"/admin-login", "/login", "/register", "/api/me", "/api/login", "/api/register", "/api/logout", "/api/webhook"}

def prepare_database():
    """Creates/updates all tables (same as `python manage.py migrate`) and makes sure the owner/admin account exists."""
    from django.core.management import call_command
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    ex = MigrationExecutor(connection)
    if ex.migration_plan(ex.loader.graph.leaf_nodes()):
        print("\n[Essenza] Setting up the database (first start) ...", flush=True)
        call_command("migrate", interactive=False, verbosity=1)
    from .apps import make_admin
    make_admin(None)

class AuthGuard:
    """1) prepares the database on the first request  2) sends visitors who are not logged in to /login
    (cart is protected; PRIVATE_SITE=1 locks the whole site)."""
    def __init__(self, get_response): self.get_response, self.ready, self.tries, self.lock = get_response, False, 0, threading.Lock()
    def __call__(self, request):
        if not self.ready and self.tries < 3:
            with self.lock:
                if not self.ready:
                    self.tries += 1
                    try: prepare_database(); self.ready = True
                    except Exception: logging.exception("database setup failed")
        p = request.path
        if not request.user.is_authenticated:
            private = os.getenv("PRIVATE_SITE", "0") == "1" and p not in OPEN and not p.startswith(("/static/", "/django-admin/")) and not p.endswith(ASSETS)
            if p in PROTECTED or private:
                return redirect(f"/login?next={quote(p)}")
        return self.get_response(request)

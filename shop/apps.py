import os, secrets
from django.apps import AppConfig
from django.db.models.signals import post_migrate

def make_admin(sender=None, **kw):
    """Makes sure the owner (staff) account exists. Customers can never become staff by registering.
    - ADMIN_EMAIL + ADMIN_PASSWORD in .env: that account is created/updated.
    - no password set and no admin yet: a random password is created and printed ONCE in the terminal running the server."""
    from django.contrib.auth.models import User
    email, pw = (os.getenv("ADMIN_EMAIL") or "mohdshafeeqkp7@gmail.com").lower(), os.getenv("ADMIN_PASSWORD")
    shown = False
    if not pw:
        if sender is not None or User.objects.filter(is_staff=True).exists(): return   # (migrate step) / already have an admin
        pw, shown = secrets.token_urlsafe(9), True
    u, _ = User.objects.get_or_create(username=email[:150], defaults={"email": email, "first_name": "Admin"})
    u.email, u.is_staff, u.is_superuser = email, True, True
    u.set_password(pw); u.save()
    if shown:
        try:
            from django.conf import settings
            open(settings.BASE_DIR / "ADMIN_LOGIN.txt", "w").write(f"Admin login (use the normal Login button)\nEmail   : {email}\nPassword: {pw}\n\nDelete this file after you have noted the password.\n")
        except OSError: pass
    if shown: print("\n" + "=" * 62 + f"\n  ADMIN LOGIN CREATED  ->  use the normal Login button; also saved in ADMIN_LOGIN.txt\n    Email   : {email}\n    Password: {pw}\n  (shown only once. To choose your own, set ADMIN_PASSWORD in .env)\n" + "=" * 62 + "\n", flush=True)

class ShopConfig(AppConfig):
    name = "shop"
    def ready(self): post_migrate.connect(make_admin, sender=self)

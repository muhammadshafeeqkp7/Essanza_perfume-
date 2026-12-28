import os, json, hmac, hashlib, base64, logging, secrets, smtplib, threading
from datetime import timedelta
from email.message import EmailMessage
from functools import wraps
import requests
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError, OperationalError
from django.db.models import F, Sum
from django.http import JsonResponse, HttpResponse, Http404
from django.shortcuts import render, redirect
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_POST
from .models import Product, Profile, Order, OrderItem, Message

E_ = os.getenv
KEY, SECRET = E_("RAZORPAY_KEY_ID"), E_("RAZORPAY_KEY_SECRET")
OWNER_EMAIL = E_("OWNER_EMAIL") or "mohdshafeeqkp7@gmail.com"
SHIP = ["PLACED", "PACKED", "SHIPPED", "OUT FOR DELIVERY", "DELIVERED"]
SHIP_ALL = SHIP + ["CANCELLED"]
PAY = ["PENDING", "PAID", "COD", "DEMO - NOT PAID", "REFUNDED"]
LOW = 5

class ApiError(Exception):
    def __init__(self, msg, status=400): self.msg, self.status = msg, status
def api(fn):
    @wraps(fn)
    def w(request, *a, **k):
        try: return fn(request, *a, **k)
        except ApiError as e: return JsonResponse({"error": e.msg, **({"login": "/login"} if e.status == 401 else {})}, status=e.status)
        except OperationalError as e:  # database problems: the message tells exactly what is wrong (e.g. "no such table")
            logging.exception("Database error in %s", fn.__name__)
            return JsonResponse({"error": f"Database problem: {e}. Please stop the server, start it again and retry."}, status=500)
        except Exception as e:  # never send an HTML error page to the browser: log it and say what happened
            logging.exception("API error in %s", fn.__name__)
            return JsonResponse({"error": f"Server error ({type(e).__name__}): {e}" if settings.DEBUG else f"Server error ({type(e).__name__}). Please try again."}, status=500)
    return w
def body(request, *fields):
    try: d = json.loads(request.body or b"{}")
    except ValueError: d = {}
    if not isinstance(d, dict) or not all(str(d.get(f, "")).strip() for f in fields): raise ApiError("Please fill all required fields")
    return d

def need_user(request):
    if not request.user.is_authenticated: raise ApiError("Please login to continue", 401)
def need_staff(request):
    need_user(request)
    if not request.user.is_staff: raise ApiError("Admins only", 403)
def safe_next(request, d=None):
    n = (d or request.GET).get("next", "") if hasattr(d or request.GET, "get") else ""
    return n if n.startswith("/") and not n.startswith("//") and url_has_allowed_host_and_scheme(n, {request.get_host()}) else ""
# ---- notifications: Gmail + WhatsApp/SMS (Twilio). Failures are logged, never break an order. ----
def _notify(subject, text, customer, owner):
    user, pw = E_("GMAIL_USER"), E_("GMAIL_APP_PASSWORD")
    if user and pw:
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as s:
                s.login(user, pw)
                for to in ({OWNER_EMAIL} if owner else set()) | ({customer} if customer else set()):
                    m = EmailMessage(); m["From"], m["To"], m["Subject"] = f"Essenza <{user}>", to, subject; m.set_content(text); s.send_message(m)
        except Exception: logging.exception("email failed")
    sid, tok = E_("TWILIO_SID"), E_("TWILIO_TOKEN")
    if owner and sid and tok and E_("TWILIO_FROM") and E_("OWNER_PHONE"):
        try:
            requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, tok), timeout=15,
                          data={"From": E_("TWILIO_FROM"), "To": E_("OWNER_PHONE"), "Body": f"{subject}\n{text}"[:1500]})
        except Exception: logging.exception("whatsapp/sms failed")
    key = E_("CALLMEBOT_APIKEY")
    if owner and key and E_("OWNER_PHONE"):
        try: requests.get("https://api.callmebot.com/whatsapp.php", params={"phone": E_("OWNER_PHONE").replace("whatsapp:", ""), "text": f"{subject}\n{text}"[:1500], "apikey": key}, timeout=15)
        except Exception: logging.exception("callmebot failed")
def notify(subject, text, customer=None, owner=True):
    threading.Thread(target=_notify, args=(subject, text, customer, owner), daemon=True).start()

# ---- helpers ----
def decorate(o):
    n = SHIP.index(o.ship) if o.ship in SHIP else 0
    o.steps = [{"name": s.title(), "cls": ("done " if i <= n else "") + ("now" if i == n else ""), "mark": "✓" if i < n else i + 1} for i, s in enumerate(SHIP)]
    o.can_cancel, o.is_cancelled = o.ship in ("PLACED", "PACKED"), o.ship == "CANCELLED"
    o.pay_cls = "ok" if o.pay in ("PAID", "REFUNDED") else "warn"
    o.refund_due = o.is_cancelled and o.pay == "PAID"
    return o

def refund(o):
    if not (KEY and SECRET and o.rzp_payment_id and o.pay == "PAID"): return False
    try:
        r = requests.post(f"https://api.razorpay.com/v1/payments/{o.rzp_payment_id}/refund", auth=(KEY, SECRET), json={"amount": o.total * 100}, timeout=15)
    except requests.RequestException: return False
    if r.ok: o.pay = "REFUNDED"; o.save(update_fields=["pay"])
    return r.ok

def cancel_order(o, by):
    with transaction.atomic():
        o = Order.objects.select_for_update().get(pk=o.pk)
        if o.ship == "CANCELLED": return o
        for it in o.items.all():
            if it.product_id: Product.objects.filter(pk=it.product_id).update(stock=F("stock") + it.qty)
        o.ship, o.cancelled_by = "CANCELLED", by; o.save(update_fields=["ship", "cancelled_by"])
    if o.pay == "PAID": refund(o)
    return o

def expire_pending():  # unpaid online orders free their stock after 30 minutes
    for o in Order.objects.filter(pay="PENDING", ship__in=["PLACED", "PACKED"], created__lt=timezone.now() - timedelta(minutes=30)):
        cancel_order(o, "timeout")

def mark_paid(rzp_id, pay_id, base):
    for o in Order.objects.filter(rzp_id=rzp_id):
        o.pay, o.rzp_payment_id = "PAID", pay_id; o.save(update_fields=["pay", "rzp_payment_id"])
        if o.ship == "CANCELLED":
            notify(f"Refund {'sent' if refund(o) else 'NEEDED'} - cancelled order #{o.pk} was paid", f"{o.name} Rs {o.total}"); continue
        notify(f"Payment received - Order #{o.pk}", f"{o.name} paid Rs {o.total}\nTrack: {base}/track/{o.token}", o.email)

# ---- shop API ----
@ensure_csrf_cookie
def products(request):
    expire_pending()
    P = list(Product.objects.order_by("id").values("id", "name", "group", "cat", "notes", "description", "price", "img", "stock"))
    return JsonResponse({"products": P, "demo": not (KEY and SECRET), "user": (request.user.first_name or request.user.username) if request.user.is_authenticated else None})

@ensure_csrf_cookie
def me(request):
    u = request.user
    ph = getattr(getattr(u, "profile", None), "phone", "") if u.is_authenticated else ""
    return JsonResponse({"user": (u.first_name or u.username) if u.is_authenticated else None, "email": u.email if u.is_authenticated else "", "phone": ph, "staff": bool(u.is_authenticated and u.is_staff), "csrf": get_token(request)})

@require_POST
@api
def contact(request):
    need_user(request)
    d = body(request, "name", "email", "message")
    Message.objects.create(name=d["name"][:100], phone=str(d.get("phone", ""))[:20], email=d["email"][:254], message=d["message"][:3000])
    notify("New enquiry - Essenza", f"{d['name']} | {d.get('phone','')} | {d['email']}\n\n{d['message']}")
    return JsonResponse({"ok": True})

@require_POST
@api
def order(request):
    need_user(request)
    d = body(request, "name", "phone", "address")
    try:
        cart = {int(i): int(q) for i, q in d["cart"].items()}
        assert cart and all(0 < q <= 10 for q in cart.values())
    except Exception: raise ApiError("Bag is empty or invalid (max 10 per item)")
    expire_pending()
    pay, rzp, base = "COD", None, request.build_absolute_uri("/").rstrip("/")
    with transaction.atomic():  # any error below rolls back the stock changes
        prods = {p.id: p for p in Product.objects.select_for_update().filter(id__in=cart)}
        if len(prods) != len(cart): raise ApiError("Some items are no longer available")
        for i, q in cart.items():
            if prods[i].stock < q: raise ApiError(f"{prods[i].name} is sold out" if not prods[i].stock else f"{prods[i].name}: only {prods[i].stock} left")
        total = sum(prods[i].price * q for i, q in cart.items())  # prices always come from the server
        if d.get("method") == "online":
            pay = "PENDING" if KEY and SECRET else "DEMO - NOT PAID"
            if pay == "PENDING":
                r = requests.post("https://api.razorpay.com/v1/orders", auth=(KEY, SECRET), timeout=15, json={"amount": total * 100, "currency": "INR"})
                if not r.ok: raise ApiError("Payment gateway error", 502)
                rzp = r.json()["id"]
        o = Order.objects.create(token=secrets.token_urlsafe(9), user=request.user, name=d["name"][:100],
                                 phone=str(d["phone"])[:20], email=str(d.get("email", ""))[:254], address=d["address"][:500], total=total, pay=pay, rzp_id=rzp)
        for i, q in cart.items():
            p = prods[i]; OrderItem.objects.create(order=o, product=p, name=p.name, price=p.price, qty=q, img=p.img)
            Product.objects.filter(pk=i).update(stock=F("stock") - q)
    lines = "\n".join(f"- {prods[i].name} x{q}  Rs {prods[i].price*q}" for i, q in cart.items())
    notify(f"New order #{o.pk} ({pay})", f"{o.name} | {o.phone}\n{o.address}\n\n{lines}\n\nTotal Rs {total}\nTrack: {base}/track/{o.token}", o.email)
    return JsonResponse({"id": o.pk, "total": total, "status": pay, "rzp_id": rzp, "key": KEY if rzp else None, "track": f"/track/{o.token}"})

@require_POST
@api
def cancel(request):  # customer cancels (only before the parcel is shipped); only the order's owner (or admin) may cancel
    need_user(request)
    d = body(request, "token")
    o = Order.objects.filter(token=d["token"]).first()
    if not o or (o.user_id != request.user.id and not request.user.is_staff): raise ApiError("Order not found", 404)
    if o.ship not in ("PLACED", "PACKED", "CANCELLED"): raise ApiError("This order has already been shipped, so it can't be cancelled here. Please WhatsApp us on +91 75929 26221.")
    was = o.ship; o = cancel_order(o, "customer")
    if was != "CANCELLED":
        msg = {"PAID": "Order cancelled. Your refund will be processed to the original payment method." if o.pay == "REFUNDED" else "Order cancelled. We will refund your payment shortly."}.get(o.pay, "Order cancelled.")
        notify(f"Order #{o.pk} CANCELLED by customer", f"{o.name} | {o.phone}\nPayment: {o.pay}" + ("\nREFUND NEEDED - please refund manually." if o.pay == "PAID" else ""), o.email)
    else: msg = "This order is already cancelled."
    return JsonResponse({"ok": True, "message": msg})

@require_POST
@api
def verify(request):
    need_user(request)
    d = body(request, "razorpay_order_id", "razorpay_payment_id", "razorpay_signature")
    good = hmac.new((SECRET or "").encode(), f"{d['razorpay_order_id']}|{d['razorpay_payment_id']}".encode(), hashlib.sha256).hexdigest()
    if not SECRET or not hmac.compare_digest(good, str(d["razorpay_signature"])): raise ApiError("Payment verification failed")
    mark_paid(d["razorpay_order_id"], d["razorpay_payment_id"], request.build_absolute_uri("/").rstrip("/")); return JsonResponse({"ok": True})

@csrf_exempt
@require_POST
def webhook(request):  # Razorpay Dashboard -> Webhooks -> payment.captured (covers closed-tab payments)
    sec = E_("RAZORPAY_WEBHOOK_SECRET")
    sig = hmac.new((sec or "").encode(), request.body, hashlib.sha256).hexdigest()
    if not sec or not hmac.compare_digest(sig, request.headers.get("X-Razorpay-Signature", "")): return HttpResponse(status=400)
    try:
        ev = json.loads(request.body)
        if ev.get("event") == "payment.captured":
            e = ev["payload"]["payment"]["entity"]; mark_paid(e["order_id"], e["id"], request.build_absolute_uri("/").rstrip("/"))
    except (ValueError, KeyError): return HttpResponse(status=400)
    return HttpResponse(status=200)

# ---- user panel ----
@require_POST
@api
def register(request):
    d = body(request, "name", "email", "phone", "password")
    email, phone = d["email"].lower().strip(), str(d["phone"]).strip()
    try: validate_email(email)
    except ValidationError: raise ApiError("Please enter a valid email address")
    if not (10 <= len(phone.replace(" ", "").lstrip("+")) <= 15 and phone.replace(" ", "").lstrip("+").isdigit()): raise ApiError("Please enter a valid phone number")
    if len(d["name"].strip()) < 2: raise ApiError("Please enter your full name")
    if len(d["password"]) < 8: raise ApiError("Password must be at least 8 characters")
    try:
        with transaction.atomic():  # user + profile are created together or not at all
            u = User.objects.create_user(username=email[:150], email=email, password=d["password"], first_name=d["name"].strip()[:150])
            Profile.objects.create(user=u, phone=phone[:20])
    except IntegrityError:
        if User.objects.filter(username=email[:150], is_staff=True).exists(): raise ApiError("This email is the owner (admin) account. Please login with the admin password.")
        raise ApiError("This email is already registered. Please login.")
    login(request, u, backend="django.contrib.auth.backends.ModelBackend")
    return JsonResponse({"ok": True, "next": safe_next(request, d) or "/"})

@require_POST
@api
def login_view(request):
    d = body(request, "email", "password")
    ident = d["email"].strip()
    by_mail = User.objects.filter(email__iexact=ident).first()
    u = authenticate(request, username=(by_mail.username if by_mail else ident[:150]), password=d["password"])
    if not u: raise ApiError("Wrong email or password")
    if d.get("admin") and not u.is_staff: raise ApiError("This is not an admin account. Customers can login from the Login page.")
    login(request, u, backend="django.contrib.auth.backends.ModelBackend")
    return JsonResponse({"ok": True, "next": "/admin" if u.is_staff else (safe_next(request, d) or "/")})

@require_POST
def logout_view(request): logout(request); return JsonResponse({"ok": True})

@ensure_csrf_cookie
def auth_page(request, mode):
    if request.user.is_authenticated: return redirect(safe_next(request) or "/")
    return render(request, "auth.html", {"mode": mode, "next": safe_next(request)})
def login_page(request): return auth_page(request, "login")
def register_page(request): return auth_page(request, "register")

@ensure_csrf_cookie
def account(request):
    u = request.user
    if not u.is_authenticated: return redirect("/login?next=/account")
    expire_pending()
    return render(request, "account.html", {"name": u.first_name or u.username, "orders": [decorate(o) for o in Order.objects.filter(user=u).prefetch_related("items").order_by("-id")]})

@ensure_csrf_cookie
def track(request, token):  # the long random token is the "key", so guests can open the link from their email
    if not request.user.is_authenticated: return redirect(f"/login?next=/track/{token}")
    o = Order.objects.filter(token=token).prefetch_related("items").first()
    if not o or (o.user_id != request.user.id and not request.user.is_staff): raise Http404  # you can only see your own orders
    return render(request, "track.html", {"o": decorate(o)})

# ---- admin panel (HTTP Basic, password from ADMIN_PASSWORD) ----
def staff_page(request):
    if not request.user.is_authenticated: return redirect("/login?next=/admin")
    if not request.user.is_staff: return render(request, "forbidden.html", status=403)

@ensure_csrf_cookie
def admin_login_page(request):  # old address, forwards to the normal Login page
    return redirect("/admin" if request.user.is_authenticated and request.user.is_staff else "/login?next=/admin")

@ensure_csrf_cookie
def admin_panel(request):
    denied = staff_page(request)
    if denied: return denied
    expire_pending()
    live = OrderItem.objects.exclude(order__ship="CANCELLED")
    sold = {r["product"]: r for r in live.values("product").annotate(units=Sum("qty"), rev=Sum(F("qty") * F("price")))}
    rows = []
    for p in Product.objects.order_by("id"):
        s = sold.get(p.id, {}); rows.append(dict(p=p, units=s.get("units") or 0, rev=s.get("rev") or 0))
    rows.sort(key=lambda r: (-r["units"], r["p"].id))
    top = max([r["units"] for r in rows] + [1])
    for r in rows: r["pct"] = round(r["units"] * 100 / top)
    secs = []
    for g, label in Product.GROUPS:
        rs = [r for r in rows if r["p"].group == g]
        secs.append(dict(label=label, units=sum(r["units"] for r in rs), rev=sum(r["rev"] for r in rs),
                         orders=live.filter(product__group=g).values("order").distinct().count(), items=len(rs)))
    mx = max([s["units"] for s in secs] + [1]); best = max(s["units"] for s in secs)
    for s in secs: s["pct"], s["best"] = round(s["units"] * 100 / mx), bool(best) and s["units"] == best
    orders = [decorate(o) for o in Order.objects.prefetch_related("items").order_by("-id")]
    stats = dict(orders=len(orders), todo=sum(o.ship in ("PLACED", "PACKED") for o in orders), cancelled=sum(o.is_cancelled for o in orders),
                 refunds=sum(o.refund_due for o in orders), units=sum(r["units"] for r in rows),
                 revenue=Order.objects.exclude(ship="CANCELLED").filter(pay__in=["PAID", "COD"]).aggregate(t=Sum("total"))["t"] or 0,
                 users=User.objects.filter(is_staff=False).count(), low=sum(r["p"].stock <= LOW for r in rows), stock=sum(r["p"].stock for r in rows))
    return render(request, "panel.html", dict(stats=stats, sections=secs, rows=rows, orders=orders, SHIP=SHIP_ALL, PAY=PAY, LOW=LOW,
                                              messages=Message.objects.order_by("-id")))

@require_POST
@api
def admin_order(request):
    need_staff(request)
    d = body(request, "id", "pay", "ship")
    if d["pay"] not in PAY or d["ship"] not in SHIP_ALL: raise ApiError("Bad status")
    o = Order.objects.filter(pk=int(d["id"])).first() or (_ for _ in ()).throw(ApiError("Order not found", 404))
    if o.ship == "CANCELLED" and d["ship"] != "CANCELLED": raise ApiError("Cancelled orders cannot be reopened")
    if d["ship"] == "CANCELLED" and o.ship != "CANCELLED": o = cancel_order(o, "admin")
    else: o.ship = d["ship"]
    if o.pay != "REFUNDED": o.pay = d["pay"]
    o.courier, o.tracking, o.note = str(d.get("courier", ""))[:60], str(d.get("tracking", ""))[:60], str(d.get("note", ""))[:200]
    o.save(); sent = bool(d.get("notify") and o.email)
    if sent:
        notify(f"Your Essenza order #{o.pk}: {o.ship.title()}", f"Hi {o.name},\n\nStatus: {o.ship}\n" + (f"Courier: {o.courier}\n" if o.courier else "")
               + (f"Tracking no: {o.tracking}\n" if o.tracking else "") + (f"Where is it: {o.note}\n" if o.note else "")
               + f"\nTrack your order: {request.build_absolute_uri('/')}track/{o.token}\n\nThank you for shopping with Essenza.", o.email, owner=False)
    return JsonResponse({"ok": True, "emailed": sent})

@require_POST
@api
def admin_stock(request):
    need_staff(request)
    d = body(request, "id", "stock")
    try: n = int(d["stock"]); assert 0 <= n <= 100000
    except Exception: raise ApiError("Stock must be a number from 0 to 100000")
    Product.objects.filter(pk=int(d["id"])).update(stock=n); return JsonResponse({"ok": True})


def csrf_failed(request, reason=""):  # friendly JSON instead of Django's HTML 403 page
    if request.path.startswith(("/api/", "/admin/")):
        return JsonResponse({"error": "Security check failed. Please refresh this page (Ctrl+F5) and try again."}, status=403)
    return HttpResponse("Security check failed. Please go back, refresh the page (Ctrl+F5) and try again.", status=403)

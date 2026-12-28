# Essenza (Django)
Your original HTML pages are in `public/` (same layout, colours and style). Django serves them from the site root and adds the shop backend.
## Run on your computer
    pip install -r requirements.txt
    cp .env.example .env            # fill in values (DEBUG=1 for local)
    python manage.py migrate        # optional: the database is also created automatically on the first request
    python manage.py runserver      # http://127.0.0.1:8000
Optional: `python manage.py createsuperuser` then open /django-admin/ to edit perfumes (name, price, description, photo, stock).
## Host (Render / Railway / PythonAnywhere)
Build: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
Start: `gunicorn essenza.wsgi`
Environment: DEBUG=0, SECRET_KEY, ADMIN_PASSWORD, ALLOWED_HOSTS=yourdomain.com, CSRF_TRUSTED_ORIGINS=https://yourdomain.com, HTTPS=1, plus the keys from .env.example.
SQLite needs a persistent disk (set DB_PATH to a file on it) or orders and stock reset on every deploy. For bigger traffic move to PostgreSQL.
## Pages and who can open them
- Anyone: `/` shop, `/mens.html`, `/womens.html`, `/unisex.html`, `/contact.html` (Enquire Now page), `/login`, `/register`
- Logged-in customers only: Add to Bag, `/cart.html`, checkout, `/account` (my orders), `/track/<token>` (only your own orders), cancel, sending an enquiry
- Admin only (staff account): the `/admin` panel and its actions (reached by logging in as the owner). Customers get "Admins only" (403).
- Top bar on every page: Login, Register, Enquire Now, Bag. After login it shows your name, Logout, and (for the owner) the **Admin Panel** button.
- Set `PRIVATE_SITE=1` to lock the whole site behind login.
## Admin panel
There is no separate admin address to type. Use the normal **Login** button with the owner email and password: you are taken to the Admin Panel, and an **Admin Panel** link/button appears in the navbar (only for the admin; customers never see it).
- Choose your own password: put `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`.
- Or leave `ADMIN_PASSWORD` empty: on the first start a random password is created, printed once in the terminal and saved in `ADMIN_LOGIN.txt` (delete that file after noting it).
Customers cannot open the panel (they get "Admins only").
## How stock and cancelling work
Ordering reduces stock; cancelling (customer or admin) puts it back. Customers can cancel until the order is shipped. Unpaid online orders are cancelled automatically after 30 minutes so stock is not blocked. A cancelled paid Razorpay order is refunded automatically; if that fails the admin panel shows "Refund needed".
## Payments / messages
Razorpay keys (use test keys first) and webhook `https://YOURDOMAIN/api/webhook` (event payment.captured). Gmail App Password in `.env` for email. WhatsApp: Twilio, or free CallMeBot key (`CALLMEBOT_APIKEY`). Without either, every enquiry shows a one-tap "Also send this on WhatsApp" button.

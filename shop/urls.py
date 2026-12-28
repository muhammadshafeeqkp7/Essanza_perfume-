from django.urls import path
from . import views as v
urlpatterns = [
    path("api/products", v.products), path("api/me", v.me), path("api/contact", v.contact),
    path("api/order", v.order), path("api/cancel", v.cancel), path("api/verify", v.verify), path("api/webhook", v.webhook),
    path("api/register", v.register), path("api/login", v.login_view), path("api/logout", v.logout_view),
    path("login", v.login_page), path("register", v.register_page), path("account", v.account), path("track/<str:token>", v.track),
    path("admin-login", v.admin_login_page), path("admin", v.admin_panel), path("admin/order", v.admin_order), path("admin/stock", v.admin_stock),
]

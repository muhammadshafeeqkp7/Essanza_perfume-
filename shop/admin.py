from django.contrib import admin
from .models import Product, Order, OrderItem, Message
@admin.register(Product)
class P(admin.ModelAdmin): list_display = ("name", "group", "price", "stock"); list_editable = ("price", "stock"); list_filter = ("group",)
class Items(admin.TabularInline): model = OrderItem; extra = 0
@admin.register(Order)
class O(admin.ModelAdmin): list_display = ("id", "name", "total", "pay", "ship", "created"); inlines = [Items]
admin.site.register(Message)

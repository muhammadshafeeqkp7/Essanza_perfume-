from django.contrib.auth.models import User
from django.db import models

class Product(models.Model):
    GROUPS = [("signature", "Signature (Home)"), ("men", "Men"), ("women", "Women"), ("unisex", "Unisex"), ("limited", "Limited Edition")]
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=80)
    group = models.CharField(max_length=12, choices=GROUPS)
    cat = models.CharField("fragrance family", max_length=20)
    notes = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    price = models.PositiveIntegerField()
    img = models.TextField()
    stock = models.PositiveIntegerField(default=25)
    def __str__(self): return self.name

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=20, blank=True)

class Order(models.Model):
    token = models.CharField(max_length=32, unique=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=100); phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True); address = models.TextField()
    total = models.PositiveIntegerField()
    pay = models.CharField(max_length=20); ship = models.CharField(max_length=20, default="PLACED")
    courier = models.CharField(max_length=60, blank=True); tracking = models.CharField(max_length=60, blank=True)
    note = models.CharField(max_length=200, blank=True); cancelled_by = models.CharField(max_length=10, blank=True)
    rzp_id = models.CharField(max_length=40, blank=True, null=True); rzp_payment_id = models.CharField(max_length=40, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"Order #{self.pk}"

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=80); price = models.PositiveIntegerField(); qty = models.PositiveIntegerField()
    img = models.TextField()
    @property
    def subtotal(self): return self.price * self.qty

class Message(models.Model):
    name = models.CharField(max_length=100); phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(); message = models.TextField(); created = models.DateTimeField(auto_now_add=True)

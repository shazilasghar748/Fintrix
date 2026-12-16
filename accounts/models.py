# Project authors: Umamah Syed (231346) and Shazil Asghar (231324).
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        INVESTIGATOR = "INVESTIGATOR", "Investigator"
        ADMIN = "ADMIN", "Admin"
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    display_name = models.CharField(max_length=100, blank=True)
    # Transfer PIN, stored as a salted hash. Blank means no PIN has been set.
    transfer_pin = models.CharField(max_length=128, blank=True)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def set_transfer_pin(self, pin):
        self.transfer_pin = make_password(pin)

    def check_transfer_pin(self, pin):
        return bool(self.transfer_pin) and check_password(pin, self.transfer_pin)

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("FINTRIX", {"fields": ("role", "display_name")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("FINTRIX", {"fields": ("role", "display_name")}),)

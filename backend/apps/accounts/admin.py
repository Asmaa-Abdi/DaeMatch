from typing import Any, cast

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import DeveloperProfile, Skill, User


@admin.register(User)
class DAEMatchUserAdmin(UserAdmin):
    fieldsets = cast(Any, UserAdmin.fieldsets) + (
        ("DAEMatch", {"fields": ("role", "location")}),
    )
    add_fieldsets = cast(Any, UserAdmin.add_fieldsets) + (
        ("DAEMatch", {"fields": ("email", "role", "location")}),
    )


admin.site.register(DeveloperProfile)
admin.site.register(Skill)
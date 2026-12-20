from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import ProviderIdentity

User = get_user_model()

# Links can be looked at and removed, not made or edited by hand: a link only
# comes from a sign-in at the provider.
READ_ONLY = ["issuer", "subject", "display_name", "created_at", "last_sign_in_at"]


class ProviderIdentityInline(admin.TabularInline):
    model = ProviderIdentity
    extra = 0
    fields = READ_ONLY
    readonly_fields = READ_ONLY

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ProviderIdentity)
class ProviderIdentityAdmin(admin.ModelAdmin):
    list_display = ["user", "display_name", "issuer", "last_sign_in_at"]
    fields = ["user", *READ_ONLY]
    readonly_fields = ["user", *READ_ONLY]
    search_fields = ["user__username", "user__email", "display_name"]

    def has_add_permission(self, request):
        return False


admin.site.unregister(User)


@admin.register(User)
class UserWithProviderAdmin(UserAdmin):
    inlines = [*UserAdmin.inlines, ProviderIdentityInline]

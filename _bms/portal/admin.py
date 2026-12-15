from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.utils.html import format_html
from . import models as m, services

admin.site.site_header = "BRINGUP · Operations"


class ReadOnly(admin.ModelAdmin):
    def has_delete_permission(self, *args):
        return False

    def has_change_permission(self, *args):
        return False

    def has_add_permission(self, *args):
        return False


class Append(ReadOnly):
    def has_add_permission(self, request):
        return request.user.has_perm("portal.add_" + self.model._meta.model_name)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        services.audit(request.user, "edit" if change else "add", obj)


@admin.register(m.Entry)
class Ledger(Append):
    list_display = ["external", "date", "amount", "method", "claim", "confirmed"]
    list_filter = ["confirmed", "method", "date"]
    search_fields = ["external", "memo", "claim__ref"]
    actions = ["verify", "generate"]

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("portal.change_entry") and (
            not obj or not obj.confirmed
        )

    def get_readonly_fields(self, request, obj=None):
        return ["source", "external", "date", "amount", "method", "memo"] if obj else []

    def run(self, request, queryset, fn):
        try:
            fn(request.user, queryset)
        except ValidationError as e:
            self.message_user(request, " ".join(e.messages), messages.ERROR)

    @admin.action(description="Confirm selected payments")
    def verify(self, request, queryset):
        self.run(request, queryset, services.confirm)

    @admin.action(description="Approve PDF drafts by donor and year")
    def generate(self, request, queryset):
        self.run(request, queryset, services.issue)


@admin.register(m.Receipt)
class Documents(ReadOnly):
    list_display = ["id", "created", "donor", "void", "download"]
    actions = ["cancel"]

    def download(self, obj):
        return format_html('<a href="/receipt/{}">PDF</a>', obj.pk)

    @admin.action(description="Void selected receipts")
    def cancel(self, request, queryset):
        services.void(request.user, queryset)


@admin.register(m.Donor)
class Donors(Append):
    search_fields = ["name", "email"]
    list_display = ["name", "member", "email"]


@admin.register(m.Claim)
class Reports(Append):
    list_display = ["ref", "donor", "amount", "date", "method", "fund"]
    search_fields = ["ref", "donor__name"]


@admin.register(m.Audit)
class Logs(ReadOnly):
    list_display = ["at", "action", "target", "actor"]


@admin.register(m.Member)
class Members(ReadOnly):
    list_display = ["__str__", "profile", "joined"]
    search_fields = [
        "=id",
        "profile__user__email",
        "profile__phone",
        "profile__user__last_name",
    ]


admin.site.register([m.Profile, m.Consent], ReadOnly)
admin.site.register(m.Event)


@admin.register(m.Volunteer)
class Hours(admin.ModelAdmin):
    list_display = ["member", "event", "minutes"]
    readonly_fields = ["member", "event"]

    def has_add_permission(self, request):
        return False

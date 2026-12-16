from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

ROLES = {
    "BMS Finance Operator": {
        "view_donor",
        "add_donor",
        "view_claim",
        "add_claim",
        "view_entry",
        "add_entry",
        "change_entry",
    },
    "BMS Finance Approver": {
        "view_entry",
        "confirm_entry",
        "view_receipt",
        "issue_receipt",
    },
    "BMS Receipt Cancellation": {"view_receipt", "void_receipt"},
    "BMS Summary Reviewer": {"export_summary"},
}


class Command(BaseCommand):
    help = "Create missing finance groups without modifying existing grants or users."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        for name, codes in ROLES.items():
            permissions = Permission.objects.filter(
                content_type__app_label="portal", codename__in=codes
            )
            if permissions.count() != len(codes):
                raise CommandError("Missing permissions. Run migrate first.")
            group, new = Group.objects.get_or_create(name=name)
            if new:
                group.permissions.set(permissions)
                created += 1
            elif set(group.permissions.all()) != set(permissions):
                raise CommandError(
                    f"Existing grants differ for {name}. No changes saved."
                )
        self.stdout.write(f"Created {created} finance groups. No users assigned.")

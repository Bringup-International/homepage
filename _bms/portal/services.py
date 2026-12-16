import csv, io
import hashlib
import json
from collections import Counter, defaultdict
from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.timezone import localdate
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from .models import Entry, Receipt, Allocation, Audit


def audit(actor, action, obj, *, reason=""):
    Audit.objects.create(
        actor=actor, action=action, target=f"{obj._meta.label}:{obj.pk}", reason=reason
    )


@transaction.atomic
def plan_import(user, stream):
    return ingest(user, stream, preview=True)


@transaction.atomic
def ingest(user, stream, *, preview=False, expected=None):
    if not user.has_perm("portal.add_entry"):
        raise PermissionDenied
    reader = csv.DictReader(stream)
    columns = ["source", "external", "date", "amount", "method", "memo"]
    if reader.fieldnames != columns:
        raise ValidationError("Expected " + ",".join(columns))
    rows = {}
    used = {}
    duplicates = 0
    for row in reader:
        if None in row or None in row.values():
            raise ValidationError("Invalid columns")
        item = Entry(**{k: v.strip() for k, v in row.items()})
        item.full_clean(validate_constraints=False)
        key = (item.source, item.external)
        previous = (
            rows.get(key)
            or Entry.objects.filter(source=item.source, external=item.external).first()
        )
        if previous:
            if any(getattr(previous, key) != getattr(item, key) for key in columns):
                raise ValidationError("Conflicting transaction")
            duplicates += 1
            continue
        item.claim, item.import_exception = item.match_result()
        if item.claim_id and item.claim_id in used:
            used[item.claim_id].import_exception = Entry.ExceptionReason.MULTIPLE
            item.import_exception = Entry.ExceptionReason.MULTIPLE
            used[item.claim_id].claim = None
            item.claim = None
        elif item.claim_id:
            used[item.claim_id] = item
        rows[key] = item
    if not rows and not duplicates:
        raise ValidationError("No transactions")
    plan = dict(
        new=len(rows),
        duplicates=duplicates,
        total=sum(row.amount for row in rows.values()),
        unmatched=sum(row.claim_id is None for row in rows.values()),
        matches=[
            (key, row.claim_id, row.import_exception) for key, row in rows.items()
        ],
        reasons=dict(
            Counter(
                row.get_import_exception_display()
                for row in rows.values()
                if row.import_exception
            )
        ),
    )
    if preview:
        return plan
    if expected is not None and expected != plan:
        raise ValidationError("Stale preview")
    for item in rows.values():
        item.save()
        audit(user, "import", item)

    return len(rows)


def require_independent_review(user, rows):
    """Check the entire selection before changing any ledger state."""
    targets = {f"portal.Entry:{row.pk}" for row in rows}
    claims = {f"portal.Claim:{row.claim_id}" for row in rows if row.claim_id}
    history = Audit.objects.filter(target__in=targets | claims)
    if history.filter(
        actor=user, action__in=["add", "import", "edit", "report"]
    ).exists():
        raise ValidationError(
            "An independent reviewer must approve these transactions."
        )
    recorded = set(
        history.filter(action__in=["add", "import"]).values_list("target", flat=True)
    )
    if not targets.issubset(recorded):
        raise ValidationError(
            "Missing transaction intake history. Review the ledger first."
        )
    if any(
        row.claim_id
        and row.claim.donor.member_id
        and row.claim.donor.member.profile.user_id == user.pk
        for row in rows
    ):
        raise ValidationError("You cannot approve your own donation.")


@transaction.atomic
def confirm(user, entries):
    if not user.has_perm("portal.confirm_entry"):
        raise PermissionDenied
    rows = list(entries.select_for_update().filter(confirmed=False))
    require_independent_review(user, rows)
    for item in rows:
        if not item.claim_id:
            raise ValidationError("Assign a claim first")
        item.full_clean()
        item.confirmed = True
        item.save()
        audit(user, "confirmed", item)


def pdf(receipt):
    data = receipt.snapshot
    buf = io.BytesIO()
    page = Canvas(buf, pagesize=(612, 792))
    pdfmetrics.registerFont(UnicodeCIDFont("HYSMyeongJo-Medium"))
    for i in range(0, len(data["items"]), 32):
        page.setFont("Helvetica-Bold", 16)
        page.drawString(40, 742, "BRINGUP INTERNATIONAL")
        page.setFont("Helvetica", 11)
        page.drawString(
            40,
            715,
            f"TEST ONLY - Donation acknowledgment #{receipt.pk}  /  {data['issued']}  /  Page {i // 32 + 1}",
        )
        page.setFont("HYSMyeongJo-Medium", 10)
        for j in range(0, len(data["name"]), 45):
            page.drawString(40, 690 - j // 45 * 13, data["name"][j : j + 45])
        page.setFont("Courier", 10)
        for j, (date, method, fund, amount) in enumerate(data["items"][i : i + 32]):
            page.drawString(
                40, 620 - j * 16, f"{date}   {method:10} {fund:16} USD {amount:>14}"
            )
        page.drawString(40, 80, "Document total USD " + data["total"])
        page.drawString(40, 54, "Local draft only. Not valid for tax purposes.")
        page.showPage()
    page.save()
    return buf.getvalue()


def receipt_plan(user, entries):
    if not user.has_perm("portal.issue_receipt"):
        raise PermissionDenied
    groups = defaultdict(list)
    selected = list(entries.order_by("date", "pk"))
    require_independent_review(user, selected)
    for e in selected:
        if (
            not e.confirmed
            or not e.claim_id
            or e.allocation_set.filter(active=True).exists()
        ):
            raise ValidationError("Unconfirmed or already issued")
        groups[e.claim.donor, e.date.year].append(e)
    if not groups:
        raise ValidationError("No transactions selected")
    batch = []
    for (donor, year), rows in groups.items():
        data = dict(
            donor_id=donor.pk,
            entry_ids=[e.pk for e in rows],
            previous_receipts=sorted(
                set(
                    Allocation.objects.filter(entry__in=rows, active=False).values_list(
                        "receipt_id", flat=True
                    )
                )
            ),
            name=donor.name,
            year=year,
            issued=str(localdate()),
            total=str(sum(e.amount for e in rows)),
            items=[[str(e.date), e.method, e.claim.fund, str(e.amount)] for e in rows],
        )
        batch.append(data)
    return batch


def review_digest(batch):
    return hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()


@transaction.atomic
def issue(user, entries, *, expected=None):
    batch = receipt_plan(user, entries.select_for_update())
    if expected is not None and review_digest(batch) != expected:
        raise ValidationError("Selection or details changed. Review again.")
    for data in batch:
        r = Receipt.objects.create(
            donor_id=data["donor_id"], snapshot=data, document=b""
        )
        r.document = pdf(r)
        r.save()
        Allocation.objects.bulk_create(
            [Allocation(receipt=r, entry_id=pk) for pk in data["entry_ids"]]
        )
        audit(user, "issued", r)
    return len(batch)


@transaction.atomic
def void(user, receipts, *, reason, expected=None):
    if not user.has_perm("portal.void_receipt"):
        raise PermissionDenied
    reason = reason.strip()
    if not reason or len(reason) > 300 or "\x00" in reason:
        raise ValidationError("Enter a reason of 1–300 characters.")
    rows = list(receipts.select_for_update().order_by("pk").defer("document"))
    if not rows or any(r.void for r in rows):
        raise ValidationError("Select active receipts only.")
    if expected is not None and [r.pk for r in rows] != expected:
        raise ValidationError("Selection changed. Review again.")
    for r in rows:
        r.void = True
        r.save()
        r.allocation_set.update(active=False)
        audit(user, "void", r, reason=reason)
    return len(rows)

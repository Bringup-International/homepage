import csv, io
from collections import defaultdict
from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.timezone import localdate
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from .models import Entry, Receipt, Allocation, Audit


def audit(actor, action, obj):
    Audit.objects.create(
        actor=actor, action=action, target=f"{obj._meta.label}:{obj.pk}"
    )


@transaction.atomic
def ingest(user, stream):
    if not user.has_perm("portal.add_entry"):
        raise PermissionDenied
    reader = csv.DictReader(stream)
    columns = ["source", "external", "date", "amount", "method", "memo"]
    if reader.fieldnames != columns:
        raise ValidationError("Expected " + ",".join(columns))
    count = 0
    for row in reader:
        if None in row or None in row.values():
            raise ValidationError("Invalid columns")
        item = Entry(**{k: v.strip() for k, v in row.items()})
        item.full_clean(validate_constraints=False)
        previous = Entry.objects.filter(
            source=item.source, external=item.external
        ).first()
        if previous:
            if any(getattr(previous, key) != getattr(item, key) for key in columns):
                raise ValidationError("Conflicting transaction")
            continue
        item.claim = item.candidate()
        item.save()
        audit(user, "import", item)
        count += 1
    return count


@transaction.atomic
def confirm(user, entries):
    if not user.has_perm("portal.confirm_entry"):
        raise PermissionDenied
    for item in entries.select_for_update().filter(confirmed=False):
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


@transaction.atomic
def issue(user, entries):
    if not user.has_perm("portal.issue_receipt"):
        raise PermissionDenied
    groups = defaultdict(list)
    for e in entries.select_for_update().order_by("date", "pk"):
        if not e.confirmed or e.allocation_set.filter(active=True).exists():
            raise ValidationError("Unconfirmed or already issued")
        groups[e.claim.donor, e.date.year].append(e)
    for (donor, year), rows in groups.items():
        data = dict(
            name=donor.name,
            year=year,
            issued=str(localdate()),
            total=str(sum(e.amount for e in rows)),
            items=[[str(e.date), e.method, e.claim.fund, str(e.amount)] for e in rows],
        )
        r = Receipt.objects.create(donor=donor, snapshot=data, document=b"")
        r.document = pdf(r)
        r.save()
        Allocation.objects.bulk_create([Allocation(receipt=r, entry=e) for e in rows])
        audit(user, "issued", r)
    return len(groups)


@transaction.atomic
def void(user, receipts):
    if not user.has_perm("portal.issue_receipt"):
        raise PermissionDenied
    for r in receipts.select_for_update().filter(void=False):
        r.void = True
        r.save()
        r.allocation_set.update(active=False)
        audit(user, "void", r)

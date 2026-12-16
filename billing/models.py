from django.db import models
from django.utils import timezone
from decimal import Decimal
from django.core.validators import MinValueValidator


# ============================================================
# PRODUCT MASTER
# ============================================================
class Product(models.Model):
    """Product master — HSN code, rate, unit"""
    UNIT_CHOICES = [
        ('KGS', 'KGS'),
        ('PCS', 'PCS'),
        ('MTR', 'MTR'),
        ('LTR', 'LTR'),
        ('BOX', 'BOX'),
    ]

    name = models.CharField(max_length=200)
    hsn_code = models.CharField(max_length=20, default='39159029')
    description = models.TextField(blank=True, null=True)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default='KGS')
    rate = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=18)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.hsn_code})"


# ============================================================
# CUSTOMER / BUYER
# ============================================================
class Customer(models.Model):
    """Customer / Buyer details"""
    name = models.CharField(max_length=200)
    gstin = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    state_code = models.CharField(max_length=5, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


# ============================================================
# GST INVOICE (HEADER)
# ============================================================
class Invoice(models.Model):
    """GST Invoice header"""
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('issued', 'Issued'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ]

    invoice_number = models.CharField(max_length=50, unique=True)
    invoice_date = models.DateField(default=timezone.now)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='invoices')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')

    # Totals (auto-calculated)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_freight = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_taxable = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_cgst = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_sgst = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_igst = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    amount_in_words = models.CharField(max_length=500, blank=True, null=True)

    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-invoice_date', '-id']

    def __str__(self):
        return f"{self.invoice_number} — {self.customer.name}"

    # ---------- AUTO CALCULATE TOTALS ----------
    def calculate_totals(self):
        """Recalculate all totals from items"""
        items = self.items.all()
        subtotal = Decimal('0.00')
        total_freight = Decimal('0.00')
        total_taxable = Decimal('0.00')
        total_cgst = Decimal('0.00')
        total_sgst = Decimal('0.00')
        total_igst = Decimal('0.00')

        for item in items:
            subtotal += item.amount
            total_freight += item.freight
            total_taxable += item.taxable_value
            total_cgst += item.cgst_amount
            total_sgst += item.sgst_amount
            total_igst += item.igst_amount

        self.subtotal = subtotal
        self.total_freight = total_freight
        self.total_taxable = total_taxable
        self.total_cgst = total_cgst
        self.total_sgst = total_sgst
        self.total_igst = total_igst
        self.grand_total = total_taxable + total_cgst + total_sgst + total_igst
        self.amount_in_words = self._number_to_words(self.grand_total)

        # Only update totals fields — no infinite loop risk
        self.save(update_fields=[
            'subtotal', 'total_freight', 'total_taxable',
            'total_cgst', 'total_sgst', 'total_igst',
            'grand_total', 'amount_in_words',
        ])

    # ---------- NUMBER TO WORDS (Indian format) ----------
    @staticmethod
    def _number_to_words(amount):
        """Convert number to Indian words (Lakh/Crore)"""
        try:
            amount = Decimal(amount)
        except Exception:
            return ""

        rupees = int(amount)
        paise = int((amount - rupees) * 100)

        def two_digits(n):
            ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven',
                    'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen',
                    'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen']
            tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty',
                    'Seventy', 'Eighty', 'Ninety']
            if n < 20:
                return ones[n]
            return tens[n // 10] + (' ' + ones[n % 10] if n % 10 else '')

        def three_digits(n):
            h = n // 100
            r = n % 100
            out = ''
            if h:
                out += two_digits(h) + ' Hundred'
            if r:
                out += (' ' if out else '') + two_digits(r)
            return out

        if rupees == 0:
            words = 'Zero'
        else:
            parts = []
            crore = rupees // 10000000
            rupees %= 10000000
            lakh = rupees // 100000
            rupees %= 100000
            thousand = rupees // 1000
            rupees %= 1000
            hundred = rupees

            if crore:
                parts.append(two_digits(crore) + ' Crore')
            if lakh:
                parts.append(two_digits(lakh) + ' Lakh')
            if thousand:
                parts.append(two_digits(thousand) + ' Thousand')
            if hundred:
                parts.append(three_digits(hundred))

            words = ' '.join(parts)

        result = f"Rupees {words}"
        if paise:
            result += f" and {two_digits(paise)} Paise"
        result += " Only"
        return result


# ============================================================
# GST INVOICE ITEM (LINE ITEM)
# ============================================================
class InvoiceItem(models.Model):
    """One line item in invoice — exactly matches photo columns"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    s_no = models.PositiveIntegerField(default=1)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='invoice_items')
    description = models.CharField(max_length=300, blank=True, null=True)

    no_of_package = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    qty = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])
    unit = models.CharField(max_length=10, default='KGS')
    rate = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])
    freight = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Computed fields (saved for record)
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    taxable_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=9)
    cgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=9)
    sgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    igst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        ordering = ['s_no', 'id']

    def save(self, *args, **kwargs):
        # Safe Decimal conversion
        qty = Decimal(str(self.qty or 0))
        rate = Decimal(str(self.rate or 0))
        freight = Decimal(str(self.freight or 0))

        # Auto-calculate amount
        self.amount = (qty * rate).quantize(Decimal('0.01'))
        self.taxable_value = (self.amount + freight).quantize(Decimal('0.01'))

        # GST split: IGST > 0 => IGST only, else CGST + SGST
        igst_rate = Decimal(str(self.igst_rate or 0))
        cgst_rate = Decimal(str(self.cgst_rate or 0))
        sgst_rate = Decimal(str(self.sgst_rate or 0))

        if igst_rate > 0:
            self.igst_amount = (self.taxable_value * igst_rate / Decimal('100')).quantize(Decimal('0.01'))
            self.cgst_amount = Decimal('0.00')
            self.sgst_amount = Decimal('0.00')
        else:
            self.cgst_amount = (self.taxable_value * cgst_rate / Decimal('100')).quantize(Decimal('0.01'))
            self.sgst_amount = (self.taxable_value * sgst_rate / Decimal('100')).quantize(Decimal('0.01'))
            self.igst_amount = Decimal('0.00')

        # Auto-fill unit/description ONLY if product exists
        if self.product_id:
            if not self.unit:
                self.unit = self.product.unit
            if not self.description:
                self.description = self.product.description or self.product.name

        # Auto s_no if blank/0
        if not self.s_no:
            if self.invoice_id:
                last = InvoiceItem.objects.filter(invoice_id=self.invoice_id).order_by('-s_no').first()
                self.s_no = (last.s_no + 1) if last else 1
            else:
                self.s_no = 1

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.invoice.invoice_number} — {self.product.name} — {self.qty} {self.unit}"
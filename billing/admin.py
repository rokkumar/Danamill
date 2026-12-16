from django.contrib import admin
from django.utils.html import format_html
from .models import Product, Customer, Invoice, InvoiceItem


# ============================================================
# INVOICE ITEM INLINE (Invoice ke andar items add/edit)
# ============================================================
class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1
    fields = (
        's_no', 'product', 'description', 'no_of_package', 'qty',
        'unit', 'rate', 'freight', 'amount', 'taxable_value',
        'cgst_rate', 'cgst_amount', 'sgst_rate', 'sgst_amount',
        'igst_rate', 'igst_amount',
    )
    readonly_fields = (
        'amount', 'taxable_value', 'cgst_amount', 'sgst_amount', 'igst_amount',
    )
    autocomplete_fields = ['product']


# ============================================================
# PRODUCT ADMIN
# ============================================================
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'hsn_code', 'unit', 'rate', 'gst_rate',
        'is_active', 'updated_at',
    )
    list_filter = ('unit', 'is_active', 'gst_rate')
    search_fields = ('name', 'hsn_code', 'description')
    list_editable = ('is_active',)
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('name',)

    fieldsets = (
        ('Basic Info', {
            'fields': ('name', 'hsn_code', 'description')
        }),
        ('Pricing & Unit', {
            'fields': ('unit', 'rate', 'gst_rate', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# CUSTOMER ADMIN
# ============================================================
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'gstin', 'phone', 'email', 'state',
        'is_active', 'created_at',
    )
    list_filter = ('is_active', 'state')
    search_fields = ('name', 'gstin', 'phone', 'email')
    list_editable = ('is_active',)
    readonly_fields = ('created_at',)
    ordering = ('name',)

    fieldsets = (
        ('Basic Info', {
            'fields': ('name', 'gstin', 'is_active')
        }),
        ('Contact', {
            'fields': ('phone', 'email', 'address')
        }),
        ('Location', {
            'fields': ('state', 'state_code')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# INVOICE ADMIN
# ============================================================
@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        'invoice_number', 'invoice_date', 'customer',
        'status', 'grand_total_display', 'created_at',
    )
    list_filter = ('status', 'invoice_date', 'customer')
    search_fields = ('invoice_number', 'customer__name', 'customer__gstin')
    readonly_fields = (
        'subtotal', 'total_freight', 'total_taxable',
        'total_cgst', 'total_sgst', 'total_igst',
        'grand_total', 'amount_in_words',
        'created_at', 'updated_at',
    )
    inlines = [InvoiceItemInline]
    date_hierarchy = 'invoice_date'
    list_per_page = 25
    ordering = ('-invoice_date', '-id')

    fieldsets = (
        ('Invoice Info', {
            'fields': ('invoice_number', 'invoice_date', 'customer', 'status')
        }),
        ('Totals (auto-calculated)', {
            'fields': (
                'subtotal', 'total_freight', 'total_taxable',
                'total_cgst', 'total_sgst', 'total_igst',
                'grand_total', 'amount_in_words',
            ),
        }),
        ('Notes', {
            'fields': ('notes',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    # ---------- LIST DISPLAY: formatted grand total ----------
    @admin.display(description='Grand Total', ordering='grand_total')
    def grand_total_display(self, obj):
        return format_html(
            '<strong style="color:#16a34a;">₹ {}</strong>',
            f"{obj.grand_total:,.2f}"
        )

    # ---------- AUTO INVOICE NUMBER ----------
    def save_model(self, request, obj, form, change):
        if not obj.invoice_number:
            last = Invoice.objects.order_by('-id').first()
            next_id = (last.id + 1) if last else 1
            obj.invoice_number = f"INV-{next_id:05d}"
        super().save_model(request, obj, form, change)

    # ---------- RECALCULATE TOTALS AFTER ITEMS SAVE ----------
    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if form.instance.pk:
            form.instance.calculate_totals()
            form.instance.refresh_from_db()


# ============================================================
# INVOICE ITEM ADMIN (standalone list)
# ============================================================
@admin.register(InvoiceItem)
class InvoiceItemAdmin(admin.ModelAdmin):
    list_display = (
        'invoice', 's_no', 'product', 'qty', 'unit',
        'rate', 'amount', 'taxable_value',
        'cgst_amount', 'sgst_amount', 'igst_amount',
    )
    list_filter = ('invoice__status', 'unit', 'product')
    search_fields = (
        'invoice__invoice_number', 'product__name',
        'product__hsn_code', 'description',
    )
    readonly_fields = (
        'amount', 'taxable_value',
        'cgst_amount', 'sgst_amount', 'igst_amount',
    )
    autocomplete_fields = ['invoice', 'product']
    list_per_page = 50
    ordering = ('-invoice__invoice_date', 's_no')
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from .models import Invoice, InvoiceItem, Customer, Product
from .forms import InvoiceForm, InvoiceItemFormSet, CustomerForm


# ============================================================
# INVOICE — LIST
# ============================================================
def invoice_list(request):
    """List all invoices"""
    invoices = Invoice.objects.select_related('customer').order_by('-invoice_date', '-id')
    return render(request, 'billing/invoice_list.html', {
        'invoices': invoices,
    })


# ============================================================
# INVOICE — CREATE
# ============================================================
def invoice_create(request):
    """Create new invoice with items"""
    if request.method == 'POST':
        form = InvoiceForm(request.POST)
        formset = InvoiceItemFormSet(request.POST)

        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    invoice = form.save(commit=False)

                    # Auto-generate invoice number if blank
                    if not invoice.invoice_number:
                        last = Invoice.objects.order_by('-id').first()
                        next_id = (last.id + 1) if last else 1
                        invoice.invoice_number = f"INV-{next_id:05d}"

                    invoice.save()

                    # Save items with invoice reference
                    formset.instance = invoice
                    formset.save()

                    # Recalculate totals
                    invoice.calculate_totals()

                messages.success(
                    request,
                    f"Invoice {invoice.invoice_number} created successfully!"
                )
                return redirect('billing:invoice_detail', pk=invoice.pk)

            except Exception as e:
                messages.error(request, f"Error creating invoice: {e}")
        else:
            messages.error(request, "Please fix the errors below.")

    else:
        form = InvoiceForm()
        formset = InvoiceItemFormSet()

    return render(request, 'billing/invoice_form.html', {
        'form': form,
        'formset': formset,
        'title': 'Create New Invoice',
        'products': Product.objects.filter(is_active=True),
    })


# ============================================================
# INVOICE — DETAIL
# ============================================================
def invoice_detail(request, pk):
    """View invoice (printable)"""
    invoice = get_object_or_404(Invoice, pk=pk)
    items = invoice.items.select_related('product').all()

    return render(request, 'billing/invoice_detail.html', {
        'invoice': invoice,
        'items': items,
    })


# ============================================================
# INVOICE — EDIT
# ============================================================
def invoice_edit(request, pk):
    """Edit existing invoice"""
    invoice = get_object_or_404(Invoice, pk=pk)

    if request.method == 'POST':
        form = InvoiceForm(request.POST, instance=invoice)
        formset = InvoiceItemFormSet(request.POST, instance=invoice)

        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    invoice = form.save(commit=False)

                    # Ensure invoice number (if blank, keep existing)
                    if not invoice.invoice_number:
                        invoice.invoice_number = f"INV-{invoice.pk:05d}"

                    invoice.save()

                    formset.instance = invoice
                    formset.save()

                    invoice.calculate_totals()

                messages.success(request, "Invoice updated successfully!")
                return redirect('billing:invoice_detail', pk=invoice.pk)

            except Exception as e:
                messages.error(request, f"Error updating invoice: {e}")
        else:
            messages.error(request, "Please fix the errors below.")

    else:
        form = InvoiceForm(instance=invoice)
        formset = InvoiceItemFormSet(instance=invoice)

    return render(request, 'billing/invoice_form.html', {
        'form': form,
        'formset': formset,
        'title': f'Edit {invoice.invoice_number}',
        'products': Product.objects.filter(is_active=True),
    })


# ============================================================
# INVOICE — DELETE
# ============================================================
def invoice_delete(request, pk):
    """Delete invoice (with confirmation)"""
    invoice = get_object_or_404(Invoice, pk=pk)

    if request.method == 'POST':
        invoice_number = invoice.invoice_number
        invoice.delete()
        messages.success(request, f"Invoice {invoice_number} deleted.")
        return redirect('billing:invoice_list')

    return render(request, 'billing/invoice_confirm_delete.html', {
        'invoice': invoice,
    })


# ============================================================
# INVOICE — PRINT (clean view)
# ============================================================
def invoice_print(request, pk):
    """Clean print view (no sidebar/header)"""
    invoice = get_object_or_404(Invoice, pk=pk)
    items = invoice.items.select_related('product').all()

    return render(request, 'billing/invoice_print.html', {
        'invoice': invoice,
        'items': items,
    })


# ============================================================
# PRODUCT — LIST
# ============================================================
def product_list(request):
    """List all active products"""
    products = Product.objects.filter(is_active=True).order_by('name')
    return render(request, 'billing/product_list.html', {
        'products': products,
    })


# ============================================================
# PRODUCT — CREATE
# ============================================================
def product_create(request):
    """Add new product (simple form handling)"""
    if request.method == 'POST':
        name = (request.POST.get('name') or '').strip()
        if not name:
            messages.error(request, "Product name is required.")
            return render(request, 'billing/product_form.html')

        # Parse rate + gst safely
        try:
            rate = float(request.POST.get('rate') or 0)
            gst = float(request.POST.get('gst_rate') or 18)
        except ValueError:
            messages.error(request, "Rate and GST must be valid numbers.")
            return render(request, 'billing/product_form.html')

        if rate < 0 or gst < 0:
            messages.error(request, "Rate and GST cannot be negative.")
            return render(request, 'billing/product_form.html')

        hsn = (request.POST.get('hsn_code') or '39159029').strip()
        unit = request.POST.get('unit') or 'KGS'

        Product.objects.create(
            name=name,
            hsn_code=hsn,
            description=request.POST.get('description', ''),
            unit=unit,
            rate=rate,
            gst_rate=gst,
        )
        messages.success(request, f"Product '{name}' added successfully!")
        return redirect('billing:product_list')

    return render(request, 'billing/product_form.html')


# ============================================================
# CUSTOMER — LIST
# ============================================================
def customer_list(request):
    """List all active customers"""
    customers = Customer.objects.filter(is_active=True).order_by('name')
    return render(request, 'billing/customer_list.html', {
        'customers': customers,
    })


# ============================================================
# CUSTOMER — CREATE
# ============================================================
def customer_create(request):
    """Add new customer (form validation)"""
    if request.method == 'POST':
        form = CustomerForm(request.POST)
        if form.is_valid():
            customer = form.save()
            messages.success(request, f"Customer '{customer.name}' added successfully!")
            return redirect('billing:customer_list')
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = CustomerForm()

    return render(request, 'billing/customer_form.html', {
        'form': form,
    })
from django import forms
from django.forms import inlineformset_factory, BaseInlineFormSet
from .models import Invoice, InvoiceItem, Customer, Product


# ============================================================
# CUSTOM WIDGET — Product Select with data attributes
# ============================================================
class ProductSelect(forms.Select):
    """
    Custom Select widget jo har Product option par data-* attributes add karta hai.
    Ye invoice form ke auto-fill JS ke liye zaroori hai:
        data-rate  -> product.rate
        data-unit  -> product.unit
        data-gst   -> product.gst_rate
        data-desc  -> product.description or product.name
    """

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)

        # value is a ModelChoiceIteratorValue (Django 3.1+)
        instance = getattr(value, 'instance', None)
        if instance is not None:
            option['attrs']['data-rate'] = str(instance.rate)
            option['attrs']['data-unit'] = instance.unit
            option['attrs']['data-gst'] = str(instance.gst_rate)
            option['attrs']['data-desc'] = instance.description or instance.name

        return option


# ============================================================
# CUSTOM INVOICE ITEM FORM — ProductSelect yahan inject hota hai
# ============================================================
class InvoiceItemForm(forms.ModelForm):
    """Single invoice item form — ProductSelect + compact widgets"""

    class Meta:
        model = InvoiceItem
        fields = (
            's_no', 'product', 'description', 'no_of_package',
            'qty', 'unit', 'rate', 'freight',
            'cgst_rate', 'sgst_rate', 'igst_rate',
        )
        widgets = {
            's_no': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'style': 'width:60px'
            }),
            'product': ProductSelect(attrs={
                'class': 'form-select form-select-sm product-select'
            }),
            'description': forms.TextInput(attrs={
                'class': 'form-control form-control-sm'
            }),
            'no_of_package': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01'
            }),
            'qty': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01'
            }),
            'unit': forms.TextInput(attrs={
                'class': 'form-control form-control-sm', 'style': 'width:65px'
            }),
            'rate': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01'
            }),
            'freight': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01'
            }),
            'cgst_rate': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01', 'style': 'width:70px'
            }),
            'sgst_rate': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01', 'style': 'width:70px'
            }),
            'igst_rate': forms.NumberInput(attrs={
                'class': 'form-control form-control-sm', 'step': '0.01', 'style': 'width:70px'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Product dropdown: only active products
        self.fields['product'].queryset = Product.objects.filter(is_active=True).order_by('name')

        # Default values for new (unsaved) rows
        if not self.instance.pk:
            self.fields['cgst_rate'].initial = 9
            self.fields['sgst_rate'].initial = 9
            self.fields['igst_rate'].initial = 0
            self.fields['unit'].initial = 'KGS'
            self.fields['freight'].initial = 0
            self.fields['no_of_package'].initial = 0

        # Required fields
        self.fields['qty'].required = True
        self.fields['rate'].required = True
        self.fields['product'].required = True


# ============================================================
# CUSTOM FORMSET — empty extra forms clean karta hai
# ============================================================
class BaseInvoiceItemFormSet(BaseInlineFormSet):
    """
    - Empty rows (jisme product select nahi hua) delete kar deta hai
    - s_no auto-assign karta hai agar blank ho
    """

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        active_forms = 0
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            # Skip completely empty rows
            if not form.cleaned_data:
                continue
            if not form.cleaned_data.get('product'):
                continue
            active_forms += 1

        if active_forms == 0:
            raise forms.ValidationError(
                "At least one invoice item (product + qty + rate) is required."
            )

    def save_new(self, form, commit=True):
        instance = super().save_new(form, commit=False)
        # Auto s_no agar blank
        if not instance.s_no:
            instance.s_no = 1
        if commit:
            instance.save()
        return instance


# ============================================================
# INVOICE ITEM FORMSET
# ============================================================
InvoiceItemFormSet = inlineformset_factory(
    Invoice,
    InvoiceItem,
    form=InvoiceItemForm,
    formset=BaseInvoiceItemFormSet,
    extra=2,
    can_delete=True,
    min_num=1,
    validate_min=False,
    max_num=200,
    validate_max=False,
)


# ============================================================
# CUSTOMER FORM
# ============================================================
class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'gstin', 'address', 'phone', 'email', 'state', 'state_code']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Customer Name'}),
            'gstin': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'GSTIN (optional)'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Address'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Phone'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'State'}),
            'state_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'State Code'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].required = True
        self.fields['gstin'].required = False
        self.fields['phone'].required = False
        self.fields['email'].required = False


# ============================================================
# INVOICE FORM (HEADER)
# ============================================================
class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ['invoice_number', 'invoice_date', 'customer', 'status', 'notes']
        widgets = {
            'invoice_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Auto-generate if blank',
            }),
            'invoice_date': forms.DateInput(attrs={
                'class': 'form-control', 'type': 'date'
            }),
            'customer': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Only active customers
        self.fields['customer'].queryset = Customer.objects.filter(is_active=True).order_by('name')
        self.fields['customer'].required = True
        self.fields['customer'].empty_label = '— Select Customer —'

        # Invoice number optional (auto-generate in view)
        self.fields['invoice_number'].required = False

        # Date required
        self.fields['invoice_date'].required = True
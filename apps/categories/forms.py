from django import forms
from .models import Category


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "flow_type", "parent", "color", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "aurum-input", "placeholder": "Ex.: Supermercado"}),
            "flow_type": forms.Select(attrs={"class": "aurum-input"}),
            "parent": forms.Select(attrs={"class": "aurum-input"}),
            "color": forms.TextInput(attrs={"class": "aurum-input", "type": "color", "style": "height: 42px; padding: 0.25rem;"}),
            "is_active": forms.CheckboxInput(attrs={"class": "aurum-checkbox"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        parent_qs = Category.objects.filter(user=user, parent__isnull=True, is_active=True)
        if self.instance and self.instance.pk:
            parent_qs = parent_qs.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = parent_qs
        self.fields["parent"].required = False
        self.fields["parent"].empty_label = "Nenhuma (Categoria Principal)"

    def clean(self):
        cleaned = super().clean()
        self.instance.user = self.user
        parent = cleaned.get("parent")
        flow_type = cleaned.get("flow_type")
        if parent and flow_type and parent.flow_type != flow_type:
            self.add_error("parent", "A categoria principal selecionada possui natureza diferente.")
        return cleaned

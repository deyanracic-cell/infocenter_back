from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet


class AtLeastOneFormSet(BaseInlineFormSet):
    """
    Обязательная форма
    """
    def clean(self):
        super(AtLeastOneFormSet, self).clean()
        non_empty_forms = 0
        for form in self:
            if form.cleaned_data:
                non_empty_forms += 1
        if non_empty_forms - len(self.deleted_forms) < 1:
            raise ValidationError("Одна из форм должна быть заполнена")

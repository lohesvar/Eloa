from decimal import Decimal

from django import forms


class DailyProgressForm(forms.Form):
    log_date = forms.DateField(required=False)
    actual_value = forms.DecimalField(
        max_digits=12,
        decimal_places=4,
        min_value=Decimal("0"),
    )
    notes = forms.CharField(required=False, max_length=5000)
    mark_task_complete = forms.BooleanField(required=False)


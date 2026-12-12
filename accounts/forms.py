from django import forms


class LegacyLoginForm(forms.Form):
    username = forms.CharField(max_length=80)
    password = forms.CharField(
        max_length=256,
        strip=False,
        widget=forms.PasswordInput,
    )

from django import forms

from rentals.models import Transport


class VehicleForm(forms.ModelForm):
    vehicle_type = forms.ChoiceField(
        label="Тип транспорта", choices=[("", "Выберите тип транспорта"), *Transport.Type.choices]
    )

    class Meta:
        model = Transport
        fields = ("serial_number", "vehicle_type")
        widgets = {"serial_number": forms.TextInput(attrs={"placeholder": "Например, SC-01"})}
        error_messages = {"serial_number": {"unique": "Этот серийный номер уже используется."}}


class QuoteForm(forms.Form):
    vehicle_type = forms.ChoiceField(label="Тип транспорта", choices=Transport.Type.choices)
    minutes = forms.IntegerField(label="Длительность, мин", min_value=1, max_value=5_300_000_000)
    hour = forms.IntegerField(
        label="Час окончания",
        min_value=0,
        max_value=23,
        required=False,
        help_text="Местный час от 0 до 23. Для электровелосипеда обязателен.",
    )

    def clean(self):
        cleaned = super().clean()
        if (
            cleaned.get("vehicle_type") == Transport.Type.EBIKE
            and cleaned.get("hour") is None
            and "hour" not in self.errors
        ):
            self.add_error("hour", "Укажите час окончания для электровелосипеда.")
        return cleaned

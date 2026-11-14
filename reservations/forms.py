from django import forms
from django.core.exceptions import ValidationError
import random
from datetime import timedelta

from .models import Booking
from pistas.models import Pista

class BookingForm(forms.ModelForm):
    court_type = forms.ChoiceField(
        label="Tipo de pista",
        choices=[
            ("INDOOR", "Indoor"),
            ("OUTDOOR", "Outdoor"),
        ]
    )

    recurrente = forms.BooleanField(
        label="Reserva recurrente?",
        required=False
    )

    semanas = forms.IntegerField(
        label="Número de semanas",
        required=False,
        min_value=1
    )

    class Meta:
        model = Booking
        fields = ["start_datetime", "end_datetime"]

        widgets = {
            "start_datetime": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local", "step": "60"}
            ),
            "end_datetime": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local", "step": "60"}
            ),
        }

    def clean(self):
        self.cleaned_data = super().clean()

        if self.cleaned_data["recurrente"] == True:
            if self.cleaned_data["semanas"] == None:
                raise ValidationError("Debes introducir el número de semanas")

        return self.cleaned_data

    def generar_fechas_recurrentes(self):
        reservas = []
        start_datetime = self.cleaned_data["start_datetime"]
        end_datetime = self.cleaned_data["end_datetime"]
        semanas = self.cleaned_data["semanas"]

        for i in range(semanas):
            horarios = start_datetime, end_datetime
            reservas.append(horarios)
            start_datetime = start_datetime + timedelta(days=7)
            end_datetime = end_datetime + timedelta(days=7)

        return reservas

    def comprobar_pista_disponible(self, start_datetime, end_datetime):
        court_type = self.cleaned_data["court_type"]

        reservas_solapadas = Booking.objects.filter(
            court__type=court_type,
            start_datetime__lt=end_datetime,
            end_datetime__gt=start_datetime,
            type="ACTIVE",
        )

        pistas_ocupadas = reservas_solapadas.values_list(
            "court_id",
            flat=True
        )

        pistas_disponibles = Pista.objects.filter(type=court_type).exclude(
            id__in=pistas_ocupadas
        )

        return pistas_disponibles
    
    def comprobar_reservas_recurrentes(self):
        reservas = self.generar_fechas_recurrentes()
        disponibles = []
        no_disponibles = []

        for inicio,fin in reservas:
            pistas_disponibles = self.comprobar_pista_disponible(inicio,fin)

            if pistas_disponibles.exists():
                disponibles.append((inicio, fin))

            else:
                no_disponibles.append((inicio,fin))
        
        return disponibles, no_disponibles

    def save(self, commit=True):
        booking = super().save(commit=False)

        start_datetime = booking.start_datetime
        end_datetime = booking.end_datetime

        pistas_disponibles = self.comprobar_pista_disponible(
            start_datetime,
            end_datetime
        )

        if not pistas_disponibles.exists():
            raise ValidationError("No hay pistas disponibles de este tipo en ese horario.")

        pista_libre = random.choice(list(pistas_disponibles))
        booking.court = pista_libre
        booking.type = "ACTIVE"

        if commit:
            booking.save()

        return booking
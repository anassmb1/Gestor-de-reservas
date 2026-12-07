from django.shortcuts import render, HttpResponseRedirect, redirect
from django.urls import reverse_lazy, reverse
from django.views.generic.edit import CreateView, UpdateView, DeleteView 
from django.views.generic import ListView, TemplateView
from django.contrib import messages
from datetime import datetime, date, timedelta

from .models import Booking
from .forms import BookingForm

def obtener_dias_semana(desplazamiento):
    hoy = date.today()
    semana_deseada = desplazamiento
    lunes = hoy - timedelta(days=hoy.weekday()) + timedelta(weeks=semana_deseada)
    dias_de_la_semana = []

    for i in range(7):
        dias_de_la_semana.append(lunes + timedelta(days=i))

    return dias_de_la_semana

class CalendarioView(TemplateView):
    template_name = "calendario.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        semana = int(self.request.GET.get("semana", 0))
        dias_semana = obtener_dias_semana(semana)
        context["dias_semana"] = dias_semana
        context["semana"] = semana
        context["mes_actual"] = dias_semana[3]
        hoy = date.today()
        context["hoy"] = hoy
        reservas = Booking.objects.filter(
            start_datetime__date__range=(dias_semana[0],dias_semana[-1])
        )
        context["reservas"] = reservas

        return context

class CreateBookingView(CreateView):
    template_name = "booking/booking_create.html"
    model = Booking
    form_class = BookingForm
    success_url = reverse_lazy('home')

    def form_valid(self, form):
        form.instance.user = self.request.user

        if form.cleaned_data["recurrente"] == True:
            disponibles, no_disponibles = form.comprobar_reservas_recurrentes()
            disponibles_session = []
            no_disponibles_session = []

            for inicio, fin in disponibles:
                disponibles_session.append([inicio.isoformat(),fin.isoformat()])

            for inicio, fin in no_disponibles:
                no_disponibles_session.append([inicio.isoformat(),fin.isoformat()])

            self.request.session["disponibles"]=disponibles_session
            self.request.session["no_disponibles"]=no_disponibles_session
            self.request.session["court_type"] = form.cleaned_data["court_type"]

            return HttpResponseRedirect(reverse('booking_confirm'))


        return super().form_valid(form)
    
class ConfirmMultipleBookingView(TemplateView):
    template_name = "booking/booking_confirm.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tipo_pista"] = self.request.session["court_type"]
        disponibles = self.request.session["disponibles"]
        no_disponibles = self.request.session["no_disponibles"]

        context["disponibles"] = [
            (datetime.fromisoformat(inicio),datetime.fromisoformat(fin))
            for inicio, fin in disponibles
        ]

        context["no_disponibles"] = [
            (datetime.fromisoformat(inicio),datetime.fromisoformat(fin))
            for inicio, fin in no_disponibles
        ]

        return context
    
    def post(self, request, *args, **kwargs):
        tipo_pista = request.session["court_type"]
        disponibles_isoformat = request.session["disponibles"]
        disponibles = []

        for inicio, fin in disponibles_isoformat:
                disponibles.append([datetime.fromisoformat(inicio),datetime.fromisoformat(fin)])

        for inicio, fin in disponibles:
            form = BookingForm(data={
                "start_datetime": inicio,
                "end_datetime": fin,
                "court_type": tipo_pista
            })

            if form.is_valid():
                form.instance.user = self.request.user
                form.save()

        return redirect("home")

class ListBookingView(ListView):
    template_name = "booking/booking_list.html"
    model = Booking
    context_object_name = "bookings"

    def get_queryset(self):
        return Booking.objects.filter(user=self.request.user)

    
class UpdateBookingView(UpdateView):
    model = Booking
    template_name = "booking/booking_update.html"
    form_class = BookingForm
    success_url = reverse_lazy('booking_list')

    def dispatch(self, request, *args, **kwargs):
        booking = self.get_object()
        if booking.user != self.request.user:
            return HttpResponseRedirect(reverse('home'))
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.add_message(self.request, messages.SUCCESS, "Reserva actualizada")
        return super(UpdateBookingView, self).form_valid(form)
    
class DeleteBookingView(DeleteView):
    template_name = "booking/booking_delete.html"
    model = Booking
    context_object_name = "reserva"
    success_url = reverse_lazy('booking_list')

    def form_valid(self, form):
        messages.add_message(self.request, messages.SUCCESS, "Reserva eliminada")
        return super(DeleteBookingView, self).form_valid(form)
    
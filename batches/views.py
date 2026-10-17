from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView

from .forms import VaccineBatchForm, VialReturnForm
from .models import VaccineBatch


class VetRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Only logged-in veterinarians get in."""

    def test_func(self):
        return self.request.user.is_vet


class BatchListView(VetRequiredMixin, ListView):
    template_name = "batches/batch_list.html"
    context_object_name = "batches"

    def get_queryset(self):
        # Every query is filtered on the logged-in vet.
        return VaccineBatch.objects.filter(veterinarian=self.request.user)


class BatchCreateView(VetRequiredMixin, CreateView):
    form_class = VaccineBatchForm
    template_name = "batches/batch_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["vet"] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.veterinarian = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("batches:detail", args=[self.object.pk])


class BatchDetailView(VetRequiredMixin, DetailView):
    template_name = "batches/batch_detail.html"
    context_object_name = "batch"

    def get_queryset(self):
        return VaccineBatch.objects.filter(veterinarian=self.request.user)


class ReturnCreateView(VetRequiredMixin, CreateView):
    form_class = VialReturnForm
    template_name = "batches/return_form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.batch = get_object_or_404(
                VaccineBatch, pk=kwargs["pk"], veterinarian=request.user
            )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["batch"] = self.batch
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["batch"] = self.batch
        return ctx

    def form_valid(self, form):
        form.instance.batch = self.batch
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("batches:detail", args=[self.batch.pk])
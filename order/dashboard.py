from django import forms
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q, F, Sum, Count, Avg, Min, Max, DecimalField
from django.shortcuts import render
from .models import Order


class DashboardFilter(forms.Form):
    q = forms.CharField(required=False, label="Поиск")
    status = forms.ChoiceField(
        required=False,
        label="Статус",
        choices=[("", "Все статусы")] + Order.STATUS_CHOICES,
    )
    min_sum = forms.DecimalField(
        required=False, min_value=0, label="Сумма от"
    )
    max_sum = forms.DecimalField(
        required=False, min_value=0, label="Сумма до"
    )


@staff_member_required
def dashboard(request):
    form = DashboardFilter(request.GET)
    money = DecimalField(max_digits=20, decimal_places=2)

    orders = Order.objects.select_related("user").annotate(
        units=Sum("items__quantity", default=0),
        total=Sum(
            F("items__price") * F("items__quantity"),
            output_field=money,
            default=0,
        ),
    )

    if form.is_valid():
        data = form.cleaned_data

        if data["q"]:
            orders = orders.filter(
                Q(user_name__icontains=data["q"])
                | Q(user__email__icontains=data["q"])
            )

        if data["status"]:
            orders = orders.filter(status=data["status"])

        if data["min_sum"] is not None:
            orders = orders.filter(total__gte=data["min_sum"])

        if data["max_sum"] is not None:
            orders = orders.filter(total__lte=data["max_sum"])

    stats = orders.aggregate(
        count=Count("pk"),
        grand_total=Sum("total", default=0),
        average=Avg("total", default=0),
        minimum=Min("total", default=0),
        maximum=Max("total", default=0),
    )

    rating = (
        Order.objects.filter(
            status="completed",
            user__isnull=False,
        )
        .exclude(user__email="")
        .values("user__email")
        .annotate(
            order_count=Count("pk", distinct=True),
            units=Sum("items__quantity", default=0),
            total=Sum(
                F("items__price") * F("items__quantity"),
                output_field=money,
                default=0,
            ),
        )
        .order_by("-total", "user__email")[:5]
    )

    return render(request, "order/dashboard.html", {
        "form": form,
        "orders": orders.order_by("-id"),
        "stats": stats,
        "rating": rating,
    })


from django.db.models import QuerySet
from .models import Category


def get_root_categories(user, flow_type: str | None = None) -> QuerySet[Category]:
    qs = Category.objects.filter(user=user, parent__isnull=True).prefetch_related("subcategories")
    if flow_type:
        qs = qs.filter(flow_type=flow_type)
    return qs.order_by("flow_type", "name")


def get_selectable_categories(user, flow_type: str | None = None) -> QuerySet[Category]:
    qs = Category.objects.filter(user=user, is_active=True).select_related("parent")
    if flow_type:
        qs = qs.filter(flow_type=flow_type)
    return qs.order_by("flow_type", "parent__name", "name")

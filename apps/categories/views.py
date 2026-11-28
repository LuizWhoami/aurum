from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .forms import CategoryForm
from .models import Category
from .selectors import get_root_categories
from .services import delete_or_archive_category, seed_default_categories


@require_GET
def category_list_view(request):
    seed_default_categories(request.user)
    income_categories = get_root_categories(request.user, flow_type=Category.FlowType.INCOME)
    expense_categories = get_root_categories(request.user, flow_type=Category.FlowType.EXPENSE)
    return render(
        request,
        "categories/category_list.html",
        {
            "income_categories": income_categories,
            "expense_categories": expense_categories,
        },
    )


@require_http_methods(["GET", "POST"])
def category_create_view(request):
    form = CategoryForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        category = form.save(commit=False)
        category.user = request.user
        category.save()
        messages.success(request, "Categoria criada com sucesso.")
        return redirect("categories:list")

    return render(request, "categories/category_form.html", {"form": form, "is_edit": False})


@require_http_methods(["GET", "POST"])
def category_update_view(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    form = CategoryForm(request.POST or None, instance=category, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Categoria atualizada com sucesso.")
        return redirect("categories:list")

    return render(
        request,
        "categories/category_form.html",
        {"form": form, "category": category, "is_edit": True},
    )


@require_POST
def category_delete_view(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    outcome = delete_or_archive_category(category)
    if outcome == "deleted":
        messages.success(request, "Categoria excluída.")
    else:
        messages.warning(request, "Categoria possui lançamentos vinculados e foi apenas inativada para preservar o histórico.")
    return redirect("categories:list")

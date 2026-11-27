from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.cache import add_never_cache_headers


class UserOwnedQuerySetMixin(LoginRequiredMixin):
    """Garante isolamento estrito de dados: cada usuário enxerga apenas seus registros."""

    def get_queryset(self):
        queryset = super().get_queryset()
        return queryset.filter(user=self.request.user)


class UserFormKwargsMixin:
    """Injeta `user=request.user` nos formulários para filtrar chaves estrangeiras."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class NoCacheSensitiveMixin:
    """Impede armazenamento em cache de navegador/proxy em páginas financeiras sensíveis."""

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        add_never_cache_headers(response)
        return response

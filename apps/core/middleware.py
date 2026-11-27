from django.conf import settings
from django.shortcuts import redirect
from django.urls import Resolver404, resolve, reverse


class SecurityHeadersMiddleware:
    """Adiciona cabeçalhos defensivos mesmo quando executado sem Nginx (ex.: desenvolvimento)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        return response


class LoginRequiredMiddleware:
    """
    Exige autenticação em todas as rotas por padrão, liberando apenas as URLs
    explicitamente listadas em `settings.PUBLIC_URL_NAMES` e o admin do Django.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.public_url_names = getattr(settings, "PUBLIC_URL_NAMES", frozenset())

    def __call__(self, request):
        if request.user.is_authenticated:
            return self.get_response(request)

        try:
            match = resolve(request.path_info)
        except Resolver404:
            return self.get_response(request)

        if match.app_name == "admin" or match.view_name in self.public_url_names:
            return self.get_response(request)

        login_url = settings.LOGIN_URL
        login_path = login_url if login_url.startswith("/") else reverse(login_url)
        return redirect(f"{login_path}?next={request.get_full_path()}")

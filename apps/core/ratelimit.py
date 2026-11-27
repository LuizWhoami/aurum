from functools import wraps
import hashlib
from django.core.cache import cache
from django.http import HttpResponse


def get_client_ip(request) -> str:
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def is_rate_limited(scope: str, identifier: str, limit: int, period_seconds: int) -> bool:
    digest = hashlib.sha256(f"{scope}:{identifier}".encode("utf-8")).hexdigest()
    cache_key = f"aurum:rl:{digest}"
    current = cache.get(cache_key)

    if current is None:
        cache.set(cache_key, 1, timeout=period_seconds)
        return False

    if current >= limit:
        return True

    try:
        cache.incr(cache_key)
    except ValueError:
        cache.set(cache_key, 1, timeout=period_seconds)
    return False


def rate_limit(scope: str, limit: int = 10, period_seconds: int = 60, methods: tuple[str, ...] = ("POST",)):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.method in methods:
                ip = get_client_ip(request)
                if is_rate_limited(scope=scope, identifier=ip, limit=limit, period_seconds=period_seconds):
                    return HttpResponse(
                        "Muitas tentativas consecutivas. Aguarde alguns instantes antes de tentar novamente.",
                        status=429,
                        content_type="text/plain; charset=utf-8",
                    )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

#!/usr/bin/env python
"""Ponto de entrada administrativo da plataforma AURUM."""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    load_dotenv(base_dir / ".env")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Não foi possível importar o Django. Verifique se o ambiente virtual "
            "está ativo e as dependências de requirements.txt foram instaladas."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()

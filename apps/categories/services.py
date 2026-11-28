from django.db import transaction
from django.db.models import ProtectedError
from .models import Category

DEFAULT_CATEGORIES = [
    # Receitas
    ("Salário e Pró-Labore", Category.FlowType.INCOME, "#10B981", ["Salário Mensal", "Bônus e Comissões"]),
    ("Serviços e Freelance", Category.FlowType.INCOME, "#34D399", ["Consultoria", "Projetos"]),
    ("Rendimentos e Dividendos", Category.FlowType.INCOME, "#D4AF37", ["Dividendos", "Juros e Rendimentos"]),
    ("Outras Receitas", Category.FlowType.INCOME, "#38BDF8", []),
    # Despesas
    ("Moradia", Category.FlowType.EXPENSE, "#EF4444", ["Aluguel / Condomínio", "Energia, Água e Gás", "Internet e Telefonia"]),
    ("Alimentação", Category.FlowType.EXPENSE, "#F59E0B", ["Supermercado", "Restaurantes e Delivery"]),
    ("Transporte", Category.FlowType.EXPENSE, "#38BDF8", ["Combustível", "Transporte por App", "Manutenção e Seguro"]),
    ("Saúde e Bem-Estar", Category.FlowType.EXPENSE, "#EC4899", ["Farmácia", "Consultas e Exames", "Academia"]),
    ("Educação", Category.FlowType.EXPENSE, "#8B5CF6", ["Cursos e Certificações", "Livros"]),
    ("Lazer e Assinaturas", Category.FlowType.EXPENSE, "#14B8A6", ["Streaming e Software", "Viagens e Cultura"]),
    ("Impostos e Tarifas", Category.FlowType.EXPENSE, "#64748B", ["Tributos", "Tarifas Bancárias"]),
]


@transaction.atomic
def seed_default_categories(user) -> None:
    """Popula plano de contas inicial para um novo usuário caso ainda não possua categorias."""
    if Category.objects.filter(user=user).exists():
        return

    for parent_name, flow_type, color, children in DEFAULT_CATEGORIES:
        parent = Category.objects.create(
            user=user,
            name=parent_name,
            flow_type=flow_type,
            color=color,
            is_system=True,
        )
        for child_name in children:
            Category.objects.create(
                user=user,
                parent=parent,
                name=child_name,
                flow_type=flow_type,
                color=color,
                is_system=True,
            )


def delete_or_archive_category(category: Category) -> str:
    """
    Exclui a categoria se não houver lançamentos/subcategorias vinculados;
    caso contrário, inativa para preservar integridade histórica.
    """
    try:
        category.delete()
        return "deleted"
    except ProtectedError:
        category.is_active = False
        category.save(update_fields=["is_active", "updated_at"])
        return "archived"

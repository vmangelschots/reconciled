"""Every category is a pot - see openspec/changes/envelope-budgeting, design
decision 3 and Migration Plan 5.

Forwards: a category without a pot ("none") becomes a pot without a rule
("manual"), and a top-level category with subcategories and a rule covers
them. Nothing becomes Income by itself; the switch-over suggests it.

Backwards: pots without a rule and Income categories have no pot again.
"""

from django.db import migrations, models


def forwards(apps, schema_editor):
    Category = apps.get_model("budgets", "Category")
    Category.objects.filter(budget_kind="none").update(budget_kind="manual")
    parents = Category.objects.filter(parent__isnull=True, subcategories__isnull=False).exclude(budget_kind="manual")
    Category.objects.filter(id__in=parents.values("id")).update(covers_subcategories=True)


def backwards(apps, schema_editor):
    Category = apps.get_model("budgets", "Category")
    Category.objects.filter(budget_kind__in=["manual", "income"]).update(budget_kind="none")


class Migration(migrations.Migration):
    dependencies = [("budgets", "0015_switch_to_envelopes")]

    operations = [
        migrations.AddField(
            model_name="category",
            name="covers_subcategories",
            field=models.BooleanField(default=False, db_default=False),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.AlterField(
            model_name="category",
            name="budget_kind",
            field=models.CharField(
                choices=[
                    ("top_up", "Top Up"), ("add_monthly", "Add Monthly"), ("save_up", "Save Up"),
                    ("yearly", "Yearly"), ("target", "Target"), ("bills", "Bills"),
                    ("manual", "Manual"), ("income", "Income"),
                ],
                default="manual",
                max_length=16,
            ),
        ),
        migrations.AlterField(
            model_name="planbudget",
            name="kind",
            field=models.CharField(
                choices=[
                    ("none", "No rule"), ("top_up", "Top Up"), ("add_monthly", "Add Monthly"), ("save_up", "Save Up"),
                    ("yearly", "Yearly"), ("target", "Target"), ("bills", "Bills"),
                    ("manual", "Manual"), ("income", "Income"),
                ],
                max_length=16,
            ),
        ),
    ]

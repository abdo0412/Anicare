import datetime
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("registry", "0004_vetappointment"),
    ]

    operations = [
        migrations.AddField(
            model_name="farmer",
            name="accounts_user_id",
            field=models.PositiveBigIntegerField(
                blank=True,
                null=True,
                unique=True,
                verbose_name="ID utilisateur Accounts",
            ),
        ),
        migrations.CreateModel(
            name="Census",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("census_date", models.DateField(default=datetime.date.today, verbose_name="Date du recensement")),
                ("notes", models.CharField(blank=True, max_length=250, verbose_name="Notes")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "campaign",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="censuses",
                        to="registry.campaign",
                    ),
                ),
                (
                    "farmer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="censuses",
                        to="registry.farmer",
                    ),
                ),
            ],
            options={
                "ordering": ["-census_date", "-id"],
            },
        ),
        migrations.CreateModel(
            name="CensusLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("species", models.CharField(max_length=40, verbose_name="Espèce")),
                ("target_count", models.PositiveIntegerField(default=0, verbose_name="Effectif total (cible)")),
                ("presented_count", models.PositiveIntegerField(default=0, verbose_name="Animaux présentés")),
                (
                    "census",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="lines",
                        to="registry.census",
                    ),
                ),
            ],
            options={
                "ordering": ["id"],
            },
        ),
    ]

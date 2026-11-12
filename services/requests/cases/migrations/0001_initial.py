from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Case",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("farmer_id", models.PositiveBigIntegerField()),
                ("farmer_user_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("farmer_name", models.CharField(blank=True, max_length=120)),
                ("clinic_id", models.PositiveBigIntegerField(default=1)),
                ("animal_tag", models.CharField(blank=True, max_length=50)),
                ("species", models.CharField(blank=True, max_length=40)),
                (
                    "request_type",
                    models.CharField(
                        choices=[
                            ("visit", "Farm Visit"),
                            ("vaccination", "Vaccination Request"),
                            ("emergency", "Emergency / Illness"),
                            ("certificate", "Health Certificate"),
                        ],
                        default="visit",
                        max_length=20,
                    ),
                ),
                ("subject", models.CharField(max_length=150)),
                ("description", models.TextField()),
                ("preferred_date", models.DateField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("open", "Open"),
                            ("in_review", "In Review"),
                            ("scheduled", "Scheduled"),
                            ("resolved", "Resolved"),
                            ("closed", "Closed"),
                        ],
                        default="open",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["-created_at", "-id"],
            },
        ),
        migrations.CreateModel(
            name="CaseUpdate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("author_user_id", models.PositiveBigIntegerField()),
                ("author_role", models.CharField(max_length=20)),
                ("author_name", models.CharField(blank=True, max_length=120)),
                ("message", models.TextField()),
                ("new_status", models.CharField(blank=True, max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "case",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="updates",
                        to="cases.case",
                    ),
                ),
            ],
            options={
                "ordering": ["created_at", "id"],
            },
        ),
    ]

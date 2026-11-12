from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="StoredReport",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("campaign_id", models.PositiveBigIntegerField()),
                ("campaign_name", models.CharField(blank=True, max_length=150)),
                ("wilaya", models.CharField(blank=True, max_length=80)),
                ("coverage_basis", models.CharField(default="presented", max_length=20)),
                ("holders_count", models.PositiveIntegerField(default=0)),
                ("report_payload", models.JSONField(default=dict)),
                ("pdf_bytes", models.BinaryField()),
                ("generated_by", models.CharField(blank=True, max_length=120)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "ordering": ["-created_at", "-id"],
            },
        ),
    ]

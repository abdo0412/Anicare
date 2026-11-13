from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("registry", "0005_census_and_invited_farmer"),
    ]

    operations = [
        migrations.AddField(
            model_name="registrationrequest",
            name="specialty",
            field=models.CharField(blank=True, max_length=120, verbose_name="Spécialité"),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="farm_address",
            field=models.CharField(blank=True, max_length=200, verbose_name="Adresse de l'exploitation"),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="livestock_species",
            field=models.CharField(blank=True, max_length=120, verbose_name="Espèces élevées"),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="herd_size",
            field=models.PositiveIntegerField(blank=True, null=True, verbose_name="Effectif approximatif"),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="certificate_filename",
            field=models.CharField(blank=True, max_length=255, verbose_name="Fichier certificat"),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="certificate_mime",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="registrationrequest",
            name="certificate_data",
            field=models.TextField(blank=True, verbose_name="Scan du certificat"),
        ),
    ]

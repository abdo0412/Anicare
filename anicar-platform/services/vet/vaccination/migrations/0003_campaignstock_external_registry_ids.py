from django.db import migrations, models


def copy_existing_campaign_ids(apps, schema_editor):
    campaign_stock = apps.get_model("vaccination", "CampaignStock")
    for item in campaign_stock.objects.all().iterator():
        item.campaign_id = item.pk
        item.save(update_fields=["campaign_id"])


class Migration(migrations.Migration):

    dependencies = [
        ("vaccination", "0002_vaccinationcorrection_vaccination_correction_is_one_dose_and_more"),
    ]

    operations = [
        migrations.RenameModel(old_name="Campaign", new_name="CampaignStock"),
        migrations.AddField(
            model_name="campaignstock",
            name="campaign_id",
            field=models.PositiveBigIntegerField(null=True),
        ),
        migrations.RunPython(copy_existing_campaign_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="campaignstock",
            name="campaign_id",
            field=models.PositiveBigIntegerField(unique=True),
        ),
        migrations.RemoveField(
            model_name="campaignstock",
            name="name",
        ),
        migrations.AddField(
            model_name="vaccination",
            name="farmer_id",
            field=models.PositiveBigIntegerField(blank=True, null=True),
        ),
    ]

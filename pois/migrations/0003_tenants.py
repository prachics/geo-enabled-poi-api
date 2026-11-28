"""Add tenants. Existing rows go to a `default` tenant so the upgrade loses nothing."""
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

import pois.models


def assign_existing_rows(apps, schema_editor):
    Tenant = apps.get_model("pois", "Tenant")
    POI = apps.get_model("pois", "PointOfInterest")
    if POI.objects.exists():
        default, _ = Tenant.objects.get_or_create(slug="default", defaults={"name": "Default"})
        POI.objects.filter(tenant__isnull=True).update(tenant=default)


class Migration(migrations.Migration):
    dependencies = [("pois", "0002_location_geography")]

    operations = [
        migrations.CreateModel(
            name="Tenant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("slug", models.SlugField(unique=True)),
                ("api_key", models.CharField(default=pois.models.new_api_key, editable=False, max_length=64, unique=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={"db_table": "tenants"},
        ),
        migrations.AddField(
            model_name="pointofinterest",
            name="tenant",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="pois", to="pois.tenant"),
        ),
        migrations.RunPython(assign_existing_rows, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="pointofinterest",
            name="tenant",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="pois", to="pois.tenant"),
        ),
    ]

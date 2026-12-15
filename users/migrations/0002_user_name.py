from django.db import migrations, models


def transfer_user_permissions(apps, schema_editor):
    content_types = apps.get_model("contenttypes", "ContentType").objects.using(
        schema_editor.connection.alias
    )
    if not content_types.filter(app_label="users", model="user").exists():
        content_types.filter(app_label="auth", model="user").update(app_label="users")


class Migration(migrations.Migration):
    dependencies = [("users", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="user", name="name",
            field=models.CharField(blank=True, max_length=150, verbose_name="Имя для отображения"),
        ),
        migrations.RunPython(transfer_user_permissions, migrations.RunPython.noop),
    ]

from django.db import migrations


def create_managers(apps, schema_editor):
    db = schema_editor.connection.alias
    content_type, _ = apps.get_model("contenttypes", "ContentType").objects.using(
        db
    ).get_or_create(app_label="expenses", model="expense")
    group, _ = apps.get_model("auth", "Group").objects.using(db).get_or_create(
        name="Менеджеры расходов",
    )
    permissions = apps.get_model("auth", "Permission").objects.using(db)
    for code, name in (
        ("view_expense", "Can view расход"),
        ("change_expense", "Can change расход"),
        ("cancel_expense", "Может отменять любые расходы"),
    ):
        permission, _ = permissions.get_or_create(
            content_type=content_type, codename=code, defaults={"name": name},
        )
        group.permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [("expenses", "0004_alter_expense_options"), ("users", "0002_user_name")]
    operations = [migrations.RunPython(create_managers, migrations.RunPython.noop)]


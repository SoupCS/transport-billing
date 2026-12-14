from django.db import migrations


MODEL_NAMES = (("vehicle", "transport"), ("rental", "rentsession"))
ACTIONS = ("add", "change", "delete", "view")


def rename_permissions(apps, schema_editor, names):
    permission = apps.get_model("auth", "Permission")
    permissions = permission.objects.using(schema_editor.connection.alias)
    for old, new in names:
        for action in ACTIONS:
            permissions.filter(
                content_type__app_label="rentals",
                content_type__model__in=(old, new),
                codename=f"{action}_{old}",
            ).update(codename=f"{action}_{new}")


def forward(apps, schema_editor):
    rename_permissions(apps, schema_editor, MODEL_NAMES)


def backward(apps, schema_editor):
    rename_permissions(apps, schema_editor, ((new, old) for old, new in MODEL_NAMES))


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("rentals", "0002_rental_customer_id_and_more"),
    ]

    operations = [
        migrations.RenameModel(old_name="Vehicle", new_name="Transport"),
        migrations.RenameModel(old_name="Rental", new_name="RentSession"),
        migrations.RunPython(forward, backward),
    ]

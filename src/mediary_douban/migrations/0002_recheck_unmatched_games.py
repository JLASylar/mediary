from django.db import migrations


def recheck(apps, schema_editor):
    """Games were never matched (their hits were misread): ask about them again."""
    rating = apps.get_model("mediary_douban", "DoubanRating")
    rating.objects.filter(douban_id="", item__media_type="game").update(checked_at=None)


class Migration(migrations.Migration):
    dependencies = [("mediary_douban", "0001_initial")]
    operations = [migrations.RunPython(recheck, migrations.RunPython.noop)]

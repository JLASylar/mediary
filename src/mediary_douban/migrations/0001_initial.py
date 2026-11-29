import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("app", "0233_video_game_tag_runtime"),
    ]

    operations = [
        migrations.CreateModel(
            name="DoubanRating",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("douban_id", models.CharField(blank=True, default="", max_length=32)),
                ("kind", models.CharField(blank=True, default="", max_length=10)),
                ("rating", models.FloatField(blank=True, help_text="Douban score out of 10", null=True)),
                ("rating_count", models.PositiveIntegerField(blank=True, null=True)),
                ("zh_title", models.CharField(blank=True, default="", max_length=500)),
                ("matched_by", models.CharField(blank=True, default="", max_length=20)),
                ("checked_at", models.DateTimeField(blank=True, null=True)),
                ("failed_count", models.PositiveSmallIntegerField(default=0)),
                (
                    "item",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="mediary_douban",
                        to="app.item",
                    ),
                ),
            ],
            options={
                "indexes": [models.Index(fields=["checked_at"], name="mediary_douban_checked_idx")],
            },
        ),
    ]

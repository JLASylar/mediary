from django.db import models


class DoubanRating(models.Model):
    """Cached Douban match for one catalogue item.

    ``douban_id`` is empty when the last lookup found no confident match; the row
    still records ``checked_at`` so the refresher waits before asking again.
    """

    MATCHED_BY_IMDB = "imdb"
    MATCHED_BY_TITLE_YEAR = "title_year"
    MATCHED_BY_TITLE = "title"
    MATCHED_BY_MANUAL = "manual"

    item = models.OneToOneField(
        "app.Item",
        on_delete=models.CASCADE,
        related_name="mediary_douban",
    )
    douban_id = models.CharField(max_length=32, blank=True, default="")
    # Douban's subject kind: movie, tv, book or game (decides the public URL).
    kind = models.CharField(max_length=10, blank=True, default="")
    rating = models.FloatField(null=True, blank=True, help_text="Douban score out of 10")
    rating_count = models.PositiveIntegerField(null=True, blank=True)
    zh_title = models.CharField(max_length=500, blank=True, default="")
    matched_by = models.CharField(max_length=20, blank=True, default="")
    checked_at = models.DateTimeField(null=True, blank=True)
    failed_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        """Index the refresh order."""

        indexes = [models.Index(fields=["checked_at"], name="mediary_douban_checked_idx")]

    def __str__(self):
        """Readable admin label."""
        return f"Douban {self.douban_id or '-'} for item {self.item_id}"

    @property
    def url(self):
        """Public Douban page of the matched subject, or an empty string."""
        if not self.douban_id:
            return ""
        if self.kind == "book":
            return f"https://book.douban.com/subject/{self.douban_id}/"
        if self.kind == "game":
            return f"https://www.douban.com/game/{self.douban_id}/"
        return f"https://movie.douban.com/subject/{self.douban_id}/"

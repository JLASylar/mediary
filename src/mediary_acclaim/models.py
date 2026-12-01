from django.db import models


class Acclaim(models.Model):
    """What Wikidata and Steam say about one catalogue item, cached.

    ``wikidata_id`` is empty when the item could not be matched; ``checked_at``
    is still set so the next lookup waits before asking again.
    """

    item = models.OneToOneField(
        "app.Item",
        on_delete=models.CASCADE,
        related_name="mediary_acclaim",
    )
    wikidata_id = models.CharField(max_length=20, blank=True, default="")
    # [{kind, year, award, body, people:[..]}] with labels as {en, zh-hant, zh-hans}.
    awards = models.JSONField(default=list, blank=True)
    # [{by, labels, value, norm, platforms}] critic scores recorded on Wikidata.
    scores = models.JSONField(default=list, blank=True)
    # {positive, total, percent, app_id} from the Steam store, games only.
    steam = models.JSONField(default=dict, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)
    failed_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        """Index the refresh order."""

        indexes = [models.Index(fields=["checked_at"], name="mediary_acclaim_checked_idx")]

    def __str__(self):
        """Readable admin label."""
        return f"Acclaim {self.wikidata_id or '-'} for item {self.item_id}"


class AwardEdition(models.Model):
    """One year of an awards body (a ceremony) as Wikidata records it, cached."""

    body_id = models.CharField(max_length=20)
    year = models.PositiveSmallIntegerField()
    # {"body": {id, en, zh-hant, zh-hans}, "year", "categories": [{id, name, entries: [...]}]}
    data = models.JSONField(default=dict, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        """One row per body and year."""

        constraints = [models.UniqueConstraint(fields=["body_id", "year"], name="mediary_acclaim_edition_once")]

    def __str__(self):
        """Readable admin label."""
        return f"Award edition {self.body_id} {self.year}"

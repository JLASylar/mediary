"""Mediary: Douban ratings and Chinese titles as a slow, cached, optional provider.

Self-contained on purpose (own model, migration, task and template tag) so the
fork's upstream merges never have to touch it. Turn it off with
``MEDIARY_DOUBAN=false``. When Douban fails or blocks us, pages simply show no
Douban score: nothing here may raise into a page render.
"""

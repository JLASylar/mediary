"""Mediary's own standalone pages."""

from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render
from django.views.decorators.http import require_GET


@login_not_required
@require_GET
def thanks(request):
    """Credits, licence and source: one page instead of a line under every page.

    Open to signed-out visitors too, so anyone using the site can reach the
    source code (AGPL-3.0, section 13).
    """
    return render(request, "mediary/thanks.html", {"public_view": not request.user.is_authenticated})

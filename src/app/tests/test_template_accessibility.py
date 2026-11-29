"""Template-level accessibility contracts for the app shell.

Static checks only: they pin the specific defects fixed in the shell (the
navigation's name/state wiring and visible focus on every shell control) so they cannot silently regress. They are not
screen-reader or keyboard-traversal evidence — that needs a browser pass.
"""

from pathlib import Path

from django.test import SimpleTestCase

APP_ROOT = Path(__file__).resolve().parents[2]
BASE_TEMPLATE = APP_ROOT / "templates" / "base.html"
COMMITTED_CSS = APP_ROOT / "static" / "css" / "main.css"
TOP_NAV = APP_ROOT.parent / "frontend" / "ui" / "TopNav.jsx"
SEARCH_OVERLAY = APP_ROOT.parent / "frontend" / "ui" / "SearchOverlay.jsx"


class ShellAccessibilityTests(SimpleTestCase):
    def test_shell_navigation_is_named_and_reports_its_state(self):
        """The Mediary shell names its navigation and reports open menus."""
        source = BASE_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn('<header class="topnav-shell">', source)
        self.assertIn("aria-label=\"{% translate 'Navigation' %}\"", source)
        top_nav = TOP_NAV.read_text(encoding="utf-8")
        self.assertIn("aria-expanded={onPress ? Boolean(expanded) : undefined}", top_nav)
        self.assertIn("aria-current={!onPress && item.active ? 'page' : undefined}", top_nav)
        self.assertIn('accessibilityRole="navigation"', top_nav)

    def test_shell_controls_keep_a_visible_focus_ring(self):
        """Every pressable in the shell and search overlay draws the theme focus style."""
        for path in (TOP_NAV, SEARCH_OVERLAY):
            source = path.read_text(encoding="utf-8")
            with_focus_state = source.count("focused }) => [")
            self.assertGreater(with_focus_state, 0, path.name)
            self.assertEqual(
                source.count("focused && palette.focusStyle"),
                with_focus_state,
                f"{path.name}: a pressable reads focus state without drawing the ring",
            )

        # The remaining Tailwind focus rings in the shell keep the v4 shorthand.
        self.assertNotIn("focus:ring-[var(--color-accent)]", BASE_TEMPLATE.read_text(encoding="utf-8"))

    def test_the_ring_rule_is_present_in_the_committed_css(self):
        """The class must exist in the compiled output, not just the markup."""
        css = COMMITTED_CSS.read_text()
        self.assertIn("ring-\\(--color-accent\\)", css)

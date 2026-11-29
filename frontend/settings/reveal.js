// Scroll reveal for server-rendered pages under the Mediary theme. Blocks that
// are already on screen at load are left alone (no flash); blocks further down
// rise in once, staggered with their siblings. Skipped under reduced motion.
const SELECTOR = [
  'main section', 'main .ui-section', 'main .ui-catalog-card', 'main [data-reveal]',
  'main .container > .grid > *', 'main .container > [class*="space-y-"] > *',
].join(',');

function start() {
  const root = document.documentElement;
  if (!root.classList.contains('mediary') || !('IntersectionObserver' in window)) return;
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  if (document.querySelector('.mh-root')) return; // Home animates itself.
  const seen = new WeakSet();
  const io = new IntersectionObserver((entries) => {
    const rising = entries.filter(entry => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top || a.boundingClientRect.left - b.boundingClientRect.left);
    rising.forEach((entry, i) => {
      entry.target.style.setProperty('--md-reveal-delay', `${Math.min(i, 6) * 60}ms`);
      entry.target.classList.add('is-in');
      io.unobserve(entry.target);
      entry.target.addEventListener('transitionend', () => { entry.target.classList.remove('md-reveal', 'is-in'); entry.target.style.removeProperty('--md-reveal-delay'); }, { once: true });
    });
  }, { rootMargin: '0px 0px -8% 0px' });
  const scan = (scope) => {
    const fold = window.innerHeight * 0.92;
    scope.querySelectorAll(SELECTOR).forEach((node) => {
      if (seen.has(node) || node.closest('.md-reveal') || node.closest('dialog, [role="dialog"], .mh-root')) return;
      seen.add(node);
      const rect = node.getBoundingClientRect();
      if (rect.top < fold || rect.height === 0) return;
      node.classList.add('md-reveal');
      io.observe(node);
    });
  };
  scan(document);
  document.addEventListener('htmx:afterSwap', event => scan(event.target instanceof Element ? event.target : document));
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();

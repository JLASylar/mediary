// Poster → detail page transition (web only).
//
// Cross-document View Transitions: both pages opt in with
// `@view-transition { navigation: auto; }` (view-transitions.css) and the
// clicked poster and the detail page's poster share the name
// `mediary-poster`, so the browser morphs one into the other. Browsers without
// cross-document view transitions get a plain fade on the detail poster
// (html.mediary-no-vt, see view-transitions.css). Reduced motion turns both off.
//
// Native apps have their own navigation transitions; nothing to share here.

const NAME = 'mediary-poster';
const GHOST = 'mediary-vt-ghost';

const supported = () => typeof window !== 'undefined' && 'onpagereveal' in window;
const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function clearNames() {
  document.querySelectorAll(`[data-vt-poster]`).forEach(node => {
    node.style.viewTransitionName = '';
    delete node.dataset.vtPoster;
  });
}

function name(node) {
  clearNames();
  // Only one element may carry the name: the page's own detail poster steps back.
  document.documentElement.classList.add('vt-picked');
  node.style.viewTransitionName = NAME;
  node.dataset.vtPoster = '1';
}

// Canvas posters have no element of their own: a fixed copy of the poster is
// laid over it for the length of the navigation and carries the name.
let leaving = 0;

export function navigateWithPoster(href, rect, src) {
  // One navigation per tap: a second call (a synthesized click after a touch) would abort the first.
  if (!href || Date.now() - leaving < 1500) return;
  leaving = Date.now();
  if (supported() && !reduced() && rect && src) {
    document.querySelectorAll(`.${GHOST}`).forEach(node => node.remove());
    const ghost = new Image();
    ghost.className = GHOST;
    ghost.alt = '';
    ghost.referrerPolicy = 'no-referrer';
    ghost.src = src;
    Object.assign(ghost.style, {
      position: 'fixed', left: `${rect.left ?? rect.x}px`, top: `${rect.top ?? rect.y}px`,
      width: `${rect.w ?? rect.width}px`, height: `${rect.h ?? rect.height}px`,
      objectFit: 'cover', borderRadius: '4px', zIndex: '5', pointerEvents: 'none',
    });
    document.body.appendChild(ghost);
    name(ghost);
  }
  window.location.assign(href);
}

export function installPosterTransitions() {
  if (typeof document === 'undefined' || document.documentElement.dataset.vtInstalled) return;
  document.documentElement.dataset.vtInstalled = '1';
  if (!supported()) document.documentElement.classList.add('mediary-no-vt');
  // Grid and list posters: name the clicked poster just before the browser leaves the page.
  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest?.('a[href*="/details/"]');
    if (!link || link.target === '_blank') return;
    const img = link.querySelector('img');
    if (img && supported() && !reduced()) name(img);
  }, true);
  // Back from a detail page (bfcache): the named poster morphs back, then the stand-in leaves.
  window.addEventListener('pagereveal', event => {
    const done = () => {
      document.querySelectorAll(`.${GHOST}`).forEach(node => node.remove());
      clearNames();
      document.documentElement.classList.remove('vt-picked');
    };
    if (event.viewTransition) event.viewTransition.finished.finally(done);
    else done();
  });
  window.addEventListener('pageshow', event => {
    leaving = 0;
    if (!event.persisted) return;
    setTimeout(() => {
      document.querySelectorAll(`.${GHOST}`).forEach(node => node.remove());
      clearNames();
      document.documentElement.classList.remove('vt-picked');
    }, 800);
  });
}

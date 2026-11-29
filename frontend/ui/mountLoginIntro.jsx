import { animate, stagger } from 'motion';

// Browser adapter for the Mediary entrance intro on the sign-in pages
// (allauth/layouts/entrance.html). The markup is server-rendered in its end
// state; this adapter only plays the sequence from the design prototype
// (design/logo/final/intro): the frame fades in, the door panel swings open on
// amber light where the cat stands, MEDIARY rises letter by letter, then the
// tagline and the sign-in card appear. It plays once per browser session;
// reduced motion and later visits keep the end state. Web-only: native apps
// have their own launch screen.

const KEY = 'mediary.intro.played';
const OUT = [0.16, 1, 0.3, 1];

export function mountLoginIntro(host) {
  const root = document.documentElement;
  // The markup is the island's own output, so lift the island-reveal gate at once.
  host.dataset.reactMounted = 'true';
  if (!root.classList.contains('mi-play')) return () => {};
  window.__miStarted = true;
  try { sessionStorage.setItem(KEY, '1'); } catch (error) { /* private mode: it may play again */ }
  const page = host.closest('.mediary-entrance') || document;
  const door = host.querySelector('[data-mi-door]');
  const panel = host.querySelector('[data-mi-panel]');
  const glow = host.querySelector('[data-mi-glow]');
  const letters = [...host.querySelectorAll('[data-mi-word] > span')];
  const tag = host.querySelector('[data-mi-tag]');
  const rest = [...page.querySelectorAll('.mi-sub, .mi-card')];
  let stopped = false;
  const controls = [];
  const run = (...args) => { const control = animate(...args); controls.push(control); return control; };

  (async () => {
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
    // Let the first frame paint the closed door before anything moves.
    if (window.__miIntroDelay) await wait(window.__miIntroDelay);
    // Wait (briefly) for the mark and the display font, so nothing animates while still blank.
    const mark = door?.querySelector('img');
    await Promise.race([
      Promise.all([mark?.decode?.().catch(() => {}), document.fonts?.load?.('500 44px Oswald', 'MEDIARY').catch(() => {})]),
      wait(1500),
    ]);
    await wait(120);
    if (stopped) return;
    run(door, { opacity: [0, 1], scale: [0.94, 1] }, { duration: 0.7, ease: OUT });
    await wait(550);
    if (stopped) return;
    run(glow, { opacity: [0, 1] }, { duration: 1.2, ease: 'easeOut' });
    await run(panel, { rotateY: [0, -104] }, { duration: 1.25, ease: [0.65, 0, 0.35, 1] });
    if (stopped) return;
    run(panel, { opacity: [1, 0] }, { duration: 0.25 });
    run(rest, { opacity: [0, 1], y: [16, 0] }, { duration: 0.7, ease: OUT, delay: stagger(0.1, { startDelay: 0.25 }) });
    await run(letters, { y: ['110%', '0%'] }, { duration: 0.7, delay: stagger(0.05), ease: OUT });
    if (stopped) return;
    await run(tag, { opacity: [0, 1], y: [8, 0] }, { duration: 0.6 });
    root.classList.remove('mi-play');
    window.__miFinished = performance.now();
  })();

  return () => {
    stopped = true;
    controls.forEach(control => control.stop?.());
    root.classList.remove('mi-play');
  };
}

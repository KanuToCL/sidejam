'use strict';
const paths = {
  metronome:'M3 21 9 3h6l6 18H3z M6 16h12 M11 16l8-13m-5.8 5.2 4.2 2.5',
  fx:'M4 3v9m0 4v5m8-18v4m0 4v10m8-18v11m0 4v3M1 12h6v4H1z M9 7h6v4H9z M17 14h6v4h-6z',
  phones:'M3 16v-4a9 9 0 0 1 18 0v4M3 13h4v8H4q-1 0-1-2z M21 13h-4v8h3q1 0 1-2z',
  back:'M4 12h16M10 6l-6 6 6 6',
  power:'M12 2v10 M6.5 5a9 9 0 1 0 11 0',
  live:'M2 10v4m4-8v12m4-15v18m4-14v10m4-12v14m4-9v4',
  tracks:'M3 5h18v5H3z M3 14h18v5H3z M7 7.5h2 M14 16.5h3',
  layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
  down:'m6 9 6 6 6-6',right:'M4 12h16m-6-6 6 6-6 6',x:'M5 5l14 14m-14 0L19 5',
  gear:'M10 2h4l.7 2.5 2 .9 2.4-1.1 2.1 3.5-1.7 1.9.2 2.2 2.3 1.4-1.3 3.8-2.6-.1-1.7 1.6.1 2.5-4.5 1-4.5-1 .1-2.5L5.9 17l-2.6.1L2 13.3l2.3-1.4.2-2.2-1.7-1.9 2.1-3.5 2.4 1.1 2-.9z M15.6 12a3.6 3.6 0 1 1-7.2 0 3.6 3.6 0 1 1 7.2 0',
  mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z M5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8',
  repeat:'M3 12V9a3 3 0 0 1 3-3h14m-3-3 3 3-3 3m4 3v3a3 3 0 0 1-3 3H4m3-3-3 3 3 3',
  folder:'M2 8V5a1 1 0 0 1 1-1h6l2 3h10v3M2 8v11h18l2-9H5L2 19',
  spark:'m10 4 2.4 6.4L19 13l-6.6 2.4L10 22l-2.4-6.6L1 13l6.6-2.6z M19 2v6m-3-3h6',
  dice:'M6 3h12q3 0 3 3v12q0 3-3 3H6q-3 0-3-3V6q0-3 3-3z M7.5 7.5h.3m8.4 0h.3M12 12h.3m-4.8 4.5h.3m8.4 0h.3',
  reset:'M4 4v6h6 M4.5 10a8 8 0 1 1 .8 7',
  bass:'M3 11v2 M7.5 7v10 M12 3v18 M16.5 6v12 M21 10v4',
  drums:'M3 10.5q0-2 9-2t9 2v7q0 2.5-9 2.5t-9-2.5z M3 10.5q0 2 9 2t9-2 M6 18l3-5.5 3 7 3-7 3 5.5 M6 2l6 7m7-6-6 5',
  keys:'M3 5h18v14H3z M9 5v14m6-14v14 M8 5v7h2V5m4 0v7h2V5',
  play:'M6 4.6Q6 3 7.6 4l12.1 7q1.6 1 0 2L7.6 20Q6 21 6 19.4Z',
  stop:'M5 5h14v14H5Z',
  chip:'M5 5h14v14H5z M9 9h6v6H9z M8 2v3m4-3v3m4-3v3m-8 14v3m4-3v3m4-3v3M2 8h3m-3 4h3m-3 4h3m14-8h3m-3 4h3m-3 4h3',
  speaker:'M3 9h4l6-5v16l-6-5H3z M16 8q4 4 0 8m3-11q6 7 0 14',
  input:'m13 3 8 8-7 7-8-8z M7.5 11.5 2 17l5 5 5.5-5.5 M14 7l3 3',
  text:'M4 7V4h16v3 M12 4v16m-4 0h8',
  upload:'M4 15v5h16v-5M12 16V3m-5 5 5-5 5 5'
};
function icon(name) {
  const fill = ['play','stop'].includes(name) ? 'currentColor':'none';
  return `<svg viewBox="0 0 24 24" fill="${fill}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(n=>n.insertAdjacentHTML('afterbegin',icon(n.dataset.icon)));

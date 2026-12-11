const paths = {
  box: '<path d="M12 3 3.7 7.6v8.8L12 21l8.3-4.6V7.6L12 3Z"/><path d="m3.7 7.6 8.3 4.6 8.3-4.6M12 12.2V21m-4.1-6.4 4.1 2.3 4.1-2.3"/>',
  cube: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>',
  upload: '<path d="M12 16V4m-4 4 4-4 4 4M4 15v5h16v-5"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.7 9a2.4 2.4 0 0 1 4.8 0c0 1.8-2.5 2-2.5 3.6m0 3.2h.01"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5"/>',
  fit: '<path d="M8 4H4v4m12-4h4v4M4 16v4h4m8 0h4v-4"/><circle cx="12" cy="12" r="2"/>',
  edges: '<path d="M4 19V7l7-3 9 4v9l-8 3-8-1Z"/><path d="m4 7 8 4 8-3m-8 3v9"/>',
  expand: '<path d="M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5"/>',
  previous: '<path d="M6 6v12m12-11-7 5 7 5V7Z"/>',
  next: '<path d="M18 6v12M6 7l7 5-7 5V7Z"/>',
  out: '<path d="M9 9 4 4m0 5V4h5m6 11 5 5m-5 0h5v-5"/>',
  in: '<path d="m4 4 5 5m0-5v5H4m16 11-5-5m0 5v-5h5"/>',
  focus: '<circle cx="12" cy="12" r="6"/><path d="M12 3v3m0 12v3M3 12h3m12 0h3"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
};
for (const element of document.querySelectorAll('[data-icon]')) {
  element.innerHTML = `<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths[element.dataset.icon]}</svg>`;
}

(() => {
  const key = 'sorriso-external-media-v1';
  const providers = {maps: 'www.google.com', instagram: 'www.instagram.com', tiktok: 'www.tiktok.com'};
  const names = Object.keys(providers);
  const frames = [...document.querySelectorAll('iframe[data-embed-src][data-embed-provider]')];
  const banner = document.querySelector('#media-banner');
  const dialog = document.querySelector('#media-settings');
  if (!banner || !dialog || typeof dialog.showModal !== 'function') return;
  const inputs = [...dialog.querySelectorAll('input[type="checkbox"]')];
  const footerTrigger = document.querySelector('footer [data-media-preferences]');
  let opener = null;
  let choice = readChoice();
  let pageChoiceOnly = false;

  function readChoice() {
    try {
      const value = JSON.parse(localStorage.getItem(key));
      return value && Array.isArray(value.enabled)
        && value.enabled.every(name => names.includes(name)) ? value : null;
    } catch { return null; }
  }

  function update() {
    banner.hidden = Boolean(choice) || !frames.length;
    frames.forEach(frame => {
      const name = frame.dataset.embedProvider;
      let url;
      try { url = new URL(frame.dataset.embedSrc); } catch { return; }
      const trusted = url.protocol === 'https:' && url.hostname === providers[name] && !url.port;
      const panel = frame.closest('.social-panel');
      const enabled = trusted && choice?.enabled.includes(name) && !panel?.hidden;
      if (enabled && !frame.hasAttribute('src')) frame.setAttribute('src', url.href);
      if (!enabled && frame.hasAttribute('src')) frame.removeAttribute('src');
      frame.hidden = !enabled;
      const fallback = frame.parentElement.querySelector('.social-player-fallback');
      if (fallback) fallback.hidden = Boolean(enabled);
    });
  }

  function choose(action, button) {
    const enabled = action === 'accept' ? names : action === 'save'
      ? inputs.filter(input => input.checked).map(input => input.value) : [];
    choice = {enabled};
    try { localStorage.setItem(key, JSON.stringify(choice)); pageChoiceOnly = false; }
    catch { pageChoiceOnly = true; }
    update();
    if (dialog.open) dialog.close();
    else if (banner.contains(button)) footerTrigger?.focus({preventScroll: true});
  }

  for (const button of document.querySelectorAll('button[data-media-preferences]')) {
    if (!banner.contains(button) && !dialog.contains(button)) button.hidden = false;
    button.addEventListener('click', () => {
      opener = button;
      for (const input of inputs) input.checked = choice?.enabled.includes(input.value) ?? false;
      if (!dialog.open) dialog.showModal();
    });
  }
  for (const button of document.querySelectorAll('button[data-media-choice]')) {
    button.addEventListener('click', () => choose(button.dataset.mediaChoice, button));
  }
  function dismiss() {
    if (!choice) choose('reject', dialog);
    else dialog.close();
  }
  dialog.querySelector('[data-media-cancel]').addEventListener('click', dismiss);
  dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss(); });
  dialog.addEventListener('close', () => {
    const focusTarget = opener?.getClientRects().length ? opener : footerTrigger;
    focusTarget?.focus({preventScroll: true});
    opener = null;
  });
  addEventListener('sorriso:media-panel', update);
  addEventListener('pageshow', () => { if (!pageChoiceOnly) choice = readChoice(); update(); });
  addEventListener('storage', event => {
    if (event.key !== key && event.key !== null) return;
    choice = readChoice();
    pageChoiceOnly = false;
    update();
    if (dialog.open) for (const input of inputs) input.checked = choice?.enabled.includes(input.value) ?? false;
  });
  update();
})();

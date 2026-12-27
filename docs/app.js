(() => {
  'use strict';
  const state = {deals: [], sources: [], status: {}, config: {}, filter: 'all', search: ''};
  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const validHttps = (value) => { try { return new URL(value).protocol === 'https:'; } catch { return false; } };
  const todayDhaka = () => { const parts = new Intl.DateTimeFormat('en', {timeZone:'Asia/Dhaka', year:'numeric', month:'2-digit', day:'2-digit'}).formatToParts(new Date()); const v = Object.fromEntries(parts.map(x => [x.type, x.value])); return `${v.year}-${v.month}-${v.day}`; };
  const dateLabel = (date) => date ? new Intl.DateTimeFormat('en-GB', {day:'numeric', month:'short', year:'numeric', timeZone:'UTC'}).format(new Date(`${date}T12:00:00Z`)) : 'End date not stated';
  const timeLabel = (value) => value ? new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Dhaka', day:'numeric', month:'short', hour:'numeric', minute:'2-digit'}).format(new Date(value)) + ' BST' : 'Not run yet';
  const fresh = d => {
    if (d.expires_at) return d.expires_at >= todayDhaka();
    const checked = new Date(d.verified_at).getTime();
    return Number.isFinite(checked) && (Date.now() - checked) < 48 * 3600 * 1000;
  };
  const active = d => validHttps(d.url) && d.verified_at && fresh(d);

  function renderDeals() {
    const visible = state.deals.filter(active).filter(d => {
      if (state.filter === 'Codes' && !d.code) return false;
      if (state.filter !== 'all' && state.filter !== 'Codes' && d.region !== state.filter) return false;
      return `${d.brand} ${d.title} ${d.code || ''} ${d.category || ''}`.toLowerCase().includes(state.search);
    });
    $('deal-count').textContent = `${visible.length} VERIFIED ${visible.length === 1 ? 'DEAL' : 'DEALS'} ON THIS VIEW`;
    if (!visible.length) {
      const filtered = state.deals.filter(active).length > 0;
      $('deals-list').innerHTML = `<div class="empty-card"><div class="empty-content"><span class="empty-tag">${filtered ? 'NOTHING MATCHED' : 'THE RADAR IS WARMING UP'}</span><h3>${filtered ? 'No deals in this view.' : 'No verified deals just yet.'}</h3><p>${filtered ? 'Try another search or filter to see what else is on the board.' : 'Our source list is ready. Potential offers are reviewed before they go live, so this space stays honest while the first finds are checked.'}</p><a href="${filtered ? '#deals' : '#watchlist'}">${filtered ? 'Explore another filter' : 'Meet the brands we track'} ↗</a></div><div class="empty-graphic" aria-hidden="true"><span>✳</span></div></div>`;
      return;
    }
    $('deals-list').innerHTML = visible.map(d => `<article class="deal-card"><div class="deal-card-top"><span>${esc(d.brand)}</span><span class="deal-tag">${esc(d.category || 'Deal')}</span></div><h3>${esc(d.title)}</h3><p>${esc(d.details || 'Check the original offer for full conditions.')}</p><div class="deal-footer"><div><span>${d.code ? `Code: ${esc(d.code)} · ` : ''}${esc(dateLabel(d.expires_at))}</span><small>Checked ${esc(timeLabel(d.verified_at))} · ${esc(d.region)}</small></div><a class="visit" href="${esc(d.url)}" target="_blank" rel="noopener noreferrer" aria-label="View ${esc(d.title)} on ${esc(d.brand)} website">↗</a></div></article>`).join('');
  }

  function renderSources() {
    $('source-count').textContent = state.sources.length;
    if (!state.sources.length) { $('source-list').innerHTML = '<p>No sources configured yet.</p>'; return; }
    $('source-list').innerHTML = state.sources.map((s, i) => {
      const health = state.status.sources?.[s.id];
      const attention = s.mode === 'auto' && health?.state === 'needs_attention';
      const tag = attention ? 'Needs attention' : s.mode === 'auto' ? 'Automatic checks' : 'Manual review';
      const cls = attention ? 'attention' : s.mode === 'auto' ? 'automatic' : 'manual';
      const href = validHttps(s.homepage) ? `href="${esc(s.homepage)}" target="_blank" rel="noopener noreferrer"` : '';
      return `<div class="source-row"><span class="source-index">${String(i + 1).padStart(2, '0')}</span><a ${href} class="source-name">${esc(s.name)}</a><span class="source-category">${esc(s.category)}</span><span class="source-region">${esc(s.region)}</span><span class="source-mode" title="${esc(health?.message || s.notes || '')}"><i class="status-marker ${cls}"></i>${tag}</span><a ${href} class="arrow" aria-label="Visit ${esc(s.name)} official site">↗</a></div>`;
    }).join('');
    $('last-scan').textContent = timeLabel(state.status.last_scan_at);
    $('scan-summary').textContent = state.status.last_scan_summary || 'Getting the radar ready';
  }

  function configureForms() {
    const c = state.config;
    if (validHttps(c.githubRepoUrl)) { $('repo-link').href = c.githubRepoUrl; $('repo-link').hidden = false; }
    if (c.contactEmail && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(c.contactEmail)) { $('contact-link').href = `mailto:${encodeURIComponent(c.contactEmail)}`; $('contact-link').hidden = false; }
    const form = $('suggest-form');
    if (validHttps(c.suggestionFormUrl)) {
      form.hidden = true;
      const link = $('external-suggestion'); link.href = c.suggestionFormUrl; link.hidden = false;
      link.textContent = 'Open the public suggestion form ↗';
    } else if (validHttps(c.githubRepoUrl) || c.contactEmail) {
      $('suggest-note').textContent = validHttps(c.githubRepoUrl) ? 'Opens a pre-filled GitHub issue. A free GitHub account is required.' : 'Opens your email app with the suggestion filled in.';
      form.addEventListener('submit', e => {
        e.preventDefault();
        const brand = $('brand-input').value.trim(); const url = $('url-input').value.trim();
        if (!brand || !validHttps(url)) { $('suggest-note').textContent = 'Please provide a brand and a valid HTTPS URL.'; return; }
        const body = `Suggested brand: ${brand}\nOfficial site or social page: ${url}\n\nWhy should we track it?\n`;
        if (validHttps(c.githubRepoUrl)) {
          window.open(`${c.githubRepoUrl.replace(/\/$/, '')}/issues/new?title=${encodeURIComponent('Brand suggestion: ' + brand)}&body=${encodeURIComponent(body)}`, '_blank', 'noopener,noreferrer');
        } else {
          window.location.href = `mailto:${encodeURIComponent(c.contactEmail)}?subject=${encodeURIComponent('Brand suggestion: ' + brand)}&body=${encodeURIComponent(body)}`;
        }
      });
    } else {
      form.addEventListener('submit', e => { e.preventDefault(); $('suggest-note').textContent = 'Suggestions are not connected yet. The operator needs to add a public form or repository URL.'; });
    }
    if (validHttps(c.brevoFormEmbedUrl)) {
      const iframe = document.createElement('iframe');
      iframe.src = c.brevoFormEmbedUrl; iframe.title = 'Subscribe to DealBari daily email updates'; iframe.loading = 'lazy';
      $('signup-embed').appendChild(iframe); $('signup-embed').hidden = false; $('signup-unconfigured').hidden = true;
    } else if (validHttps(c.brevoHostedFormUrl)) {
      $('signup-hosted').href = c.brevoHostedFormUrl; $('signup-hosted').hidden = false; $('signup-unconfigured').hidden = true;
    }
  }

  async function json(path, fallback) {
    try { const r = await fetch(path, {cache:'no-store'}); if (!r.ok) throw Error(r.status); return await r.json(); }
    catch (err) { console.warn('Could not load', path, err); return fallback; }
  }
  async function init() {
    $('year').textContent = new Date().getFullYear();
    [state.deals, state.sources, state.status, state.config] = await Promise.all([
      json('data/deals.json', []), json('data/sources.json', []), json('data/status.json', {sources:{}}), json('config.json', {})
    ]);
    renderDeals(); renderSources(); configureForms();
    $('search').addEventListener('input', e => { state.search = e.target.value.trim().toLowerCase(); renderDeals(); });
    document.querySelectorAll('.filter').forEach(button => button.addEventListener('click', () => {
      document.querySelectorAll('.filter').forEach(b => b.classList.toggle('active', b === button));
      state.filter = button.dataset.filter; renderDeals();
    }));
  }
  init();
})();

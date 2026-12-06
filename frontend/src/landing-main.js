// Landing page (index.html): pick a school. The search box searches campuses (university, campus name,
// location) through GET /api/campuses?q=; the cards below are the featured campuses / search results
// and lead to the campus overview (campus.html?campus=<slug>).
import '@fortawesome/fontawesome-free/css/all.min.css';
import './style.css';

import * as api from './api.js';
import { applyI18n, pickText, t } from './i18n.js';
import { getState, subscribe } from './store.js';
import { campusName, logoNode } from './ui/branding.js';
import { $, clear, el, icon } from './ui/dom.js';
import { languageSelect } from './ui/header.js';

const SEARCH_DELAY_MS = 250;

let campuses = []; // what the grid currently shows
let query = '';
let searchTimer = null;
let searchSeq = 0; // ignore answers to older searches

const overviewUrl = (slug) => `campus.html?campus=${encodeURIComponent(slug)}`;

function card(c) {
  const name = campusName(c);
  // Cover image if the pack has one, otherwise a gradient in the campus's own colour.
  const cover = c.cover_url
    ? el('img', { src: c.cover_url, alt: '', class: 'w-full h-full object-cover', loading: 'lazy' })
    : el('div', { class: 'w-full h-full ground-grid', style: `background-color: ${/^#[0-9a-f]{6}$/i.test(c.primary_color || '') ? c.primary_color : '#22d3ee'}33` });
  return el('a', {
    href: overviewUrl(c.slug),
    class: 'group glass-dark rounded-2xl overflow-hidden border border-white/10 hover:border-brand/50 transition-all no-underline flex flex-col',
  }, [
    el('div', { class: 'h-32 relative' }, [
      el('div', { class: 'w-full h-full overflow-hidden' }, [cover]),
      el('div', { class: 'absolute left-4 -bottom-5 z-20' }, [logoNode(c.logo_url, name, 'w-12 h-12 shadow-xl ring-2 ring-slate-900/90')]),
    ]),
    el('div', { class: 'p-4 pt-7 flex-1 flex flex-col gap-1' }, [
      el('h3', { class: 'text-white font-semibold leading-snug', text: name }),
      el('p', { class: 'text-xs text-slate-400', text: [c.university, c.location].filter(Boolean).join(' · ') }),
      el('p', { class: 'text-sm text-slate-300 mt-2 line-clamp-2', text: pickText(c.description) }),
      el('div', { class: 'mt-auto pt-3 flex items-center justify-between text-xs' }, [
        el('span', { class: 'text-slate-400', text: t('landing.card_stats', { buildings: c.building_count, facilities: c.facility_count }) }),
        el('span', { class: 'text-brand font-semibold flex items-center gap-1.5 group-hover:gap-2.5 transition-all' }, [
          el('span', { text: t('landing.view') }), icon('arrow-right', 'text-[10px]'),
        ]),
      ]),
    ]),
  ]);
}

function render() {
  document.title = 'UniVector';
  clear($('#brand')).append(
    el('img', { src: '/logo.png', alt: 'UniVector', class: 'h-10 w-auto object-contain' }),
  );
  $('#title').textContent = t('landing.title');
  $('#lang-code').textContent = getState().lang;
  clear($('#lang-slot')).append(languageSelect());
  $('#grid-title').textContent = query ? t('landing.results') : t('landing.featured');
  // featured = default campus first, then the rest
  const list = query ? campuses : [...campuses].sort((a, b) => Number(b.default) - Number(a.default));
  clear($('#campus-grid')).append(...list.map(card));
  $('#no-results').textContent = t('landing.no_results', { q: query });
  $('#no-results').classList.toggle('hidden', !(query && !campuses.length));
  applyI18n();
}

async function search(q) {
  const seq = ++searchSeq;
  try {
    const list = await api.listCampuses({ q });
    if (seq !== searchSeq) return;
    campuses = list;
    query = q;
    $('#error').textContent = '';
  } catch (err) {
    $('#error').textContent = t('common.error', { message: err.message });
  }
  render();
}

function init() {
  applyI18n();
  $('#search').addEventListener('input', (e) => {
    clearTimeout(searchTimer);
    const q = e.target.value.trim();
    searchTimer = setTimeout(() => search(q), SEARCH_DELAY_MS);
  });
  // Enter: search now; with exactly one match, open it directly.
  $('#search-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    clearTimeout(searchTimer);
    await search($('#search').value.trim());
    if (query && campuses.length === 1) location.href = overviewUrl(campuses[0].slug);
  });
  subscribe((_s, changed) => { if (changed.includes('lang')) render(); });
  render();
  search('');
}

init();

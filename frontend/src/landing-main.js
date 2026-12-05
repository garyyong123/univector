// Landing page (index.html): school name + logo from branding, search box and quick links to map.html.
import '@fortawesome/fontawesome-free/css/all.min.css';
import './style.css';

import * as api from './api.js';
import { applyI18n, t } from './i18n.js';
import { getState, setState, subscribe } from './store.js';
import { applyTheme, campusName, logoNode } from './ui/branding.js';
import { $, clear, el } from './ui/dom.js';
import { ensureCampusLanguage, languageSelect } from './ui/header.js';

let summary = null; // this campus's entry from GET /api/campuses

function mapUrl(extra = {}) {
  const params = new URLSearchParams();
  if (getState().campus) params.set('campus', getState().campus);
  for (const [k, v] of Object.entries(extra)) if (v) params.set(k, v);
  const q = params.toString();
  return q ? `map.html?${q}` : 'map.html';
}

function render() {
  const name = campusName(summary);
  document.title = `${summary?.short_name || name} · UniVector`;
  clear($('#brand')).append(
    logoNode(summary?.logo_url, name, 'w-10 h-10'),
    el('span', { class: 'text-white text-xl font-bold', text: summary?.short_name || name }),
  );
  $('#title').textContent = t('landing.title', { name });
  $('#lang-code').textContent = getState().lang;
  clear($('#lang-slot')).append(languageSelect(summary?.languages));
  const data = getState().campusData;
  $('#stats').textContent = data
    ? t('landing.stats', { buildings: data.buildings.length, landmarks: data.landmarks.length })
    : '';
  $('#map-link').href = mapUrl();
  document.querySelectorAll('.quick-link').forEach((a) => { a.href = mapUrl({ flow: a.dataset.flow }); });
  applyI18n();
}

async function init() {
  applyI18n();
  $('#search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = $('#search').value.trim();
    location.href = mapUrl({ q });
  });
  subscribe((_s, changed) => { if (changed.includes('lang')) render(); });

  try {
    const campuses = await api.listCampuses();
    const wanted = getState().campus;
    summary = campuses.find((c) => c.slug === wanted) || campuses.find((c) => c.default) || campuses[0] || null;
    if (summary) {
      setState({ campus: summary.slug });
      applyTheme(summary);
      ensureCampusLanguage({ languages: summary.languages });
      setState({ campusData: await api.getCampus() });
      applyTheme(getState().campusData.branding); // full branding incl. accent colour
      ensureCampusLanguage(getState().campusData.branding);
    } else {
      $('#error').textContent = t('map.no_campus');
    }
  } catch (err) {
    $('#error').textContent = t('common.error', { message: err.message });
  }
  render();
}

init();

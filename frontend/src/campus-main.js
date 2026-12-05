// Campus overview (campus.html?campus=<slug>): university, campus, description, cover, statistics,
// popular destinations and common starting points from GET /api/campus/overview.
// "Explore 3D Campus" opens map.html?campus=<slug>; a place opens the map with that place selected.
import '@fortawesome/fontawesome-free/css/all.min.css';
import './style.css';

import * as api from './api.js';
import { groupIcon } from './categories.js';
import { applyI18n, pickText, t } from './i18n.js';
import { getState, setState, subscribe } from './store.js';
import { applyTheme, campusName, logoNode } from './ui/branding.js';
import { $, clear, el, icon } from './ui/dom.js';
import { ensureCampusLanguage, languageSelect, renderUserArea } from './ui/header.js';

let summary = null; // this campus's entry of GET /api/campuses
let overview = null; // GET /api/campus/overview

function mapUrl(extra = {}) {
  const params = new URLSearchParams({ campus: getState().campus, ...extra });
  return `map.html?${params}`;
}

function statTile(label, value, iconName) {
  return el('div', { class: 'glass-panel-light rounded-xl px-4 py-3' }, [
    el('div', { class: 'flex items-center gap-2 text-slate-400 text-[11px]' }, [icon(iconName, 'text-brand'), el('span', { text: label })]),
    el('div', { class: 'text-2xl font-bold text-white mt-1', text: String(value) }),
  ]);
}

// One place row; `params` decide how the map opens (destination for highlights, start for starting points).
function placeItem(place, params, iconName) {
  const where = [pickText(place.building_name), place.floor_label ? `${t('map.floors')} ${place.floor_label}` : '']
    .filter(Boolean).join(' · ');
  return el('li', {}, [el('a', {
    href: mapUrl(params),
    class: 'glass-panel-light rounded-xl px-4 py-3 flex items-center gap-3 no-underline hover:border-brand/40 transition-colors',
  }, [
    el('span', { class: 'w-8 h-8 rounded-lg bg-brand/15 text-brand flex items-center justify-center flex-shrink-0' }, [icon(iconName, 'text-sm')]),
    el('span', { class: 'min-w-0' }, [
      el('span', { class: 'block text-sm text-white truncate', text: pickText(place.name) }),
      where ? el('span', { class: 'block text-[11px] text-slate-400 truncate', text: where }) : null,
    ]),
  ])]);
}

function emptyItem() {
  return el('li', { class: 'text-xs text-slate-500', text: t('campus.none') });
}

function render() {
  applyI18n();
  clear($('#lang-slot')).append(languageSelect(summary?.languages));
  renderUserArea($('#user-slot'));
  if (!overview) return;

  const name = campusName(summary);
  document.title = `${summary?.short_name || name} · UniVector`;
  clear($('#brand')).append(
    logoNode(summary?.logo_url, name),
    el('span', { class: 'text-sm font-bold text-white truncate', text: summary?.short_name || name }),
  );
  clear($('#logo')).append(logoNode(summary?.logo_url, name, 'w-16 h-16 shadow-xl'));
  clear($('#cover')).append(overview.cover_url
    ? el('img', { src: overview.cover_url, alt: '', class: 'w-full h-full object-cover' })
    : '');
  $('#university').textContent = overview.university || '';
  $('#campus-name').textContent = pickText(summary?.name) || overview.campus_name;
  const place = [overview.location, overview.country].filter(Boolean).join(', ');
  clear($('#location')).append(...(place ? [icon('location-dot', 'text-brand'), el('span', { text: place })] : []));
  $('#description').textContent = pickText(overview.description);
  $('#explore-btn').href = mapUrl();

  clear($('#stats')).append(
    statTile(t('campus.stat_buildings'), overview.stats.buildings, 'building'),
    statTile(t('campus.stat_facilities'), overview.stats.facilities, 'store'),
    statTile(t('campus.stat_indoor'), overview.stats.indoor_buildings, 'layer-group'),
  );
  const highlights = overview.highlights.map((p) => placeItem(p, { to: p.node_id }, groupIcon(p.group)));
  clear($('#highlights')).append(...(highlights.length ? highlights : [emptyItem()]));
  const starts = overview.start_points.map((p) => placeItem(p, { from: p.node_id, mode: 'navigate' }, 'flag'));
  clear($('#start-points')).append(...(starts.length ? starts : [emptyItem()]));
}

async function init() {
  applyI18n();
  subscribe((_s, changed) => { if (changed.includes('lang') || changed.includes('user')) render(); });
  if (!getState().campus) {
    location.replace('index.html'); // the overview always belongs to one campus
    return;
  }
  try {
    const [list, user] = await Promise.all([api.listCampuses(), api.me()]);
    setState({ user });
    summary = list.find((c) => c.slug === getState().campus) || null;
    overview = await api.campusOverview(); // 404 unknown_campus for an unknown / unpublished slug
    applyTheme(summary);
    ensureCampusLanguage({ languages: summary?.languages, default_language: null });
  } catch (err) {
    $('#error').textContent = err.code === 'unknown_campus' ? t('campus.not_found') : t('common.error', { message: err.message });
  }
  render();
}

init();

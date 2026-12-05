// 3D map page (map.html?campus=<slug>[&mode=navigate][&from=<node>][&to=<node>]): top bar + three-column shell.
// Working now: campus switcher, language switcher, login/logout, explore / navigate mode switch,
// category buttons (category groups), common starting points, data summary in the centre.
// The starting point is always picked by the user (search, a building, a common starting point, or a
// sentence through /api/understand role=start) -- there is no GPS and the UI never pretends there is.
// Later modules: 3D scene (src/scene/, buildings only), flow UI (src/ui/), voice (src/voice/).
import '@fortawesome/fontawesome-free/css/all.min.css';
import './style.css';

import * as api from './api.js';
import { GROUPS, groupIcon, groupLabel, placesByGroup } from './categories.js';
import { applyI18n, pickText, t } from './i18n.js';
import { getState, setState, subscribe } from './store.js';
import { applyTheme, campusName, logoNode } from './ui/branding.js';
import { $, clear, el, icon } from './ui/dom.js';
import { ensureCampusLanguage, languageSelect, loadUserPreferences, renderUserArea } from './ui/header.js';

let campuses = []; // GET /api/campuses
let loadError = null;
let selectedGroup = null; // explore mode: the category group whose places are listed
const params = new URLSearchParams(location.search);
const initialStart = params.get('from');
const initialDestination = params.get('to');
const initialQuery = params.get('q') || '';

function currentSummary() {
  return campuses.find((c) => c.slug === getState().campus) || null;
}

// ------------------------------------------------------------------ rendering

function renderBrand() {
  const data = getState().campusData;
  const summary = currentSummary();
  const name = campusName(data?.branding || summary);
  const short = data?.branding?.short_name || summary?.short_name || 'UniVector';
  document.title = `${short} · ${t('nav.navigation')}`;
  clear($('#brand-logo')).append(logoNode(data?.logo_url ?? summary?.logo_url, name));
  $('#brand-name').textContent = name;
  $('#brand-sub').textContent = t('nav.subtitle', { short });
  const overview = getState().campus ? `campus.html?campus=${encodeURIComponent(getState().campus)}` : 'index.html';
  $('#brand').href = overview;
  $('#crumb-home').href = 'index.html';
  $('#crumb-overview').href = overview;
}

function nodeName(id) {
  const node = getState().campusData?.nodes.find((n) => n.id === id);
  return node ? pickText(node.name) || id : '';
}

function renderMode() {
  const mode = getState().mode;
  document.querySelectorAll('.mode-btn').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
  $('#explore-panel').classList.toggle('hidden', mode !== 'explore');
  $('#navigate-panel').classList.toggle('hidden', mode !== 'navigate');
  $('#steps-panel').classList.toggle('hidden', mode !== 'navigate');
}

// Explore mode: one button per category group (from the backend's category_groups mapping).
function renderCategories() {
  const data = getState().campusData;
  const byGroup = placesByGroup(data);
  clear($('#category-chips')).append(...GROUPS.map(({ key }) => {
    const count = byGroup[key]?.length || 0;
    return el('button', {
      type: 'button', class: 'chip', disabled: !count, 'aria-pressed': String(selectedGroup === key),
      onclick: () => { selectedGroup = selectedGroup === key ? null : key; renderCategories(); },
    }, [icon(groupIcon(key), 'text-[11px] w-3.5'), el('span', { class: 'flex-1 truncate', text: groupLabel(key) }),
      el('span', { class: 'text-slate-500', text: String(count) })]);
  }));
  const list = clear($('#category-places'));
  if (!selectedGroup) return;
  const places = byGroup[selectedGroup] || [];
  if (!places.length) list.append(el('li', { class: 'text-xs text-slate-500', text: t('map.no_places') }));
  for (const node of places) {
    const b = node.building ? data.buildings.find((x) => x.id === node.building) : null;
    const where = b ? `${pickText(b.name)} · ${t('map.floors')} ${b.floor_labels[String(node.floor)] ?? node.floor}` : '';
    list.append(el('li', { class: 'glass-panel-light rounded-lg px-3 py-2' }, [
      el('div', { class: 'text-xs text-white', text: pickText(node.name) }),
      where ? el('div', { class: 'text-[10px] text-slate-400', text: where }) : null,
    ]));
  }
}

// Navigation mode: the starting point is picked by hand; common starting points are one click.
function renderStart() {
  const data = getState().campusData;
  $('#where-input').value = nodeName(getState().start);
  const starts = (data?.nodes || []).filter((n) => n.is_start_point);
  clear($('#start-chips')).append(...starts.map((n) => el('button', {
    type: 'button', class: 'chip', 'aria-pressed': String(getState().start === n.id),
    onclick: () => setState({ start: n.id }),
  }, [icon('flag', 'text-[10px]'), el('span', { text: pickText(n.name) })])));
}

function renderCampusSelects() {
  for (const select of [$('#campus-select'), $('#campus-select-sm')]) {
    clear(select);
    for (const c of campuses) {
      select.append(el('option', { value: c.slug, text: pickText(c.name) || c.short_name, selected: c.slug === getState().campus }));
    }
    select.disabled = campuses.length < 2;
  }
}

function renderLanguage() {
  const langs = getState().campusData?.branding?.languages || currentSummary()?.languages;
  clear($('#lang-slot')).append(languageSelect(langs));
}

function statTile(label, value, iconName) {
  return el('div', { class: 'glass-panel-light rounded-xl px-4 py-3 text-left' }, [
    el('div', { class: 'flex items-center gap-2 text-slate-400 text-[11px]' }, [icon(iconName, 'text-brand'), el('span', { text: label })]),
    el('div', { class: 'text-2xl font-bold text-white mt-1', text: String(value) }),
  ]);
}

function renderPlaceholder() {
  const box = clear($('#placeholder'));
  const data = getState().campusData;
  if (loadError) {
    box.append(el('div', { class: 'glass-panel rounded-2xl p-6 max-w-md text-center' }, [
      el('p', { class: 'text-sm text-red-300 mb-4', text: loadError }),
      el('button', { class: 'btn-hover px-4 py-2 rounded-lg bg-brand/20 text-brand text-sm', text: t('common.retry'), onclick: () => loadCampus() }),
    ]));
    return;
  }
  if (!data) return;
  const indoor = data.buildings.filter((b) => b.has_indoor).length;
  box.append(el('div', { class: 'glass-panel rounded-2xl p-6 w-full max-w-xl shadow-2xl fade-up' }, [
    el('div', { class: 'flex items-center gap-2 text-brand text-xs font-semibold uppercase tracking-wider mb-2' }, [
      icon('circle-check'), el('span', { text: t('map.scene_title') }),
    ]),
    el('h2', { class: 'text-xl font-bold text-white', text: campusName(data.branding) }),
    el('p', { class: 'text-xs text-slate-400 mt-1 mb-5', text: t('map.scene_note') }),
    el('div', { class: 'grid grid-cols-2 sm:grid-cols-4 gap-3' }, [
      statTile(t('map.buildings'), data.buildings.length, 'building'),
      statTile(t('map.nodes'), data.nodes.length, 'circle-nodes'),
      statTile(t('map.edges'), data.edges.length, 'route'),
      statTile(t('map.facilities'), data.nodes.filter((n) => ['room', 'facility'].includes(n.type) && n.category).length, 'store'),
    ]),
    el('ul', { class: 'mt-5 space-y-1.5 text-xs text-slate-300' }, data.buildings.map((b) =>
      el('li', { class: 'flex items-center justify-between gap-3' }, [
        el('span', { class: 'flex items-center gap-2 truncate' }, [icon(b.has_indoor ? 'building' : 'cube', 'text-slate-500 w-4'), el('span', { class: 'truncate', text: pickText(b.name) })]),
        el('span', { class: 'text-slate-500 flex-shrink-0', text: `${t('map.floors')}: ${b.floors.map((f) => b.floor_labels[String(f)] ?? f).join(' · ')}` }),
      ]))),
    el('p', { class: 'mt-4 text-[10px] text-slate-500 font-mono', text: `campus=${data.slug} · has_indoor ${indoor}/${data.buildings.length}` }),
  ]));
}

function renderAccessible() {
  $('#accessible-toggle').setAttribute('aria-checked', String(getState().accessible));
}

function renderAll() {
  applyI18n();
  renderBrand();
  renderCampusSelects();
  renderLanguage();
  renderUserArea($('#user-slot'));
  renderPlaceholder();
  renderAccessible();
  renderMode();
  renderCategories();
  renderStart();
}

// ------------------------------------------------------------------ data

async function loadCampus() {
  loadError = null;
  $('#loading').classList.remove('hidden');
  try {
    const data = await api.getCampus();
    setState({ campusData: data });
    applyTheme(data.branding);
    ensureCampusLanguage(data.branding);
  } catch (err) {
    setState({ campusData: null });
    loadError = t('common.error', { message: err.message });
  } finally {
    $('#loading').classList.add('hidden');
    renderAll();
  }
}

async function switchCampus(slug) {
  if (!slug || slug === getState().campus) return;
  selectedGroup = null;
  setState({ campus: slug, campusData: null, start: null });
  const url = new URL(location.href);
  url.searchParams.set('campus', slug);
  history.replaceState(null, '', url);
  await loadCampus();
}

async function init() {
  applyI18n();
  $('#dest-input').value = initialQuery;
  document.querySelectorAll('.mode-btn').forEach((b) => b.addEventListener('click', () => setState({ mode: b.dataset.mode })));
  $('#campus-select').addEventListener('change', (e) => switchCampus(e.target.value));
  $('#campus-select-sm').addEventListener('change', (e) => switchCampus(e.target.value));
  $('#accessible-toggle').addEventListener('click', () => {
    const accessible = !getState().accessible;
    setState({ accessible });
    if (getState().user) api.saveSettings({ accessible_default: accessible }).catch(() => {});
  });

  subscribe((_s, changed) => {
    if (changed.includes('lang')) renderAll();
    if (changed.includes('user')) renderUserArea($('#user-slot'));
    if (changed.includes('accessible')) renderAccessible();
    if (changed.includes('mode')) renderMode();
    if (changed.includes('start')) renderStart();
  });

  try {
    const [list, user] = await Promise.all([api.listCampuses(), api.me()]);
    campuses = list;
    setState({ user });
    if (!campuses.length) {
      loadError = t('map.no_campus');
      $('#loading').classList.add('hidden');
      renderAll();
      return;
    }
    const wanted = getState().campus;
    const chosen = campuses.find((c) => c.slug === wanted) || campuses.find((c) => c.default) || campuses[0];
    setState({ campus: chosen.slug });
    await loadCampus();
    // Links from the campus overview: ?from=<common starting point> / ?to=<popular destination>
    const nodes = getState().campusData?.nodes || [];
    if (initialStart && nodes.some((n) => n.id === initialStart)) setState({ start: initialStart, mode: 'navigate' });
    if (initialDestination && nodes.some((n) => n.id === initialDestination)) {
      $('#dest-input').value = nodeName(initialDestination);
      setState({ mode: 'navigate' });
    }
    if (user) await loadUserPreferences();
  } catch (err) {
    loadError = t('common.error', { message: err.message });
    $('#loading').classList.add('hidden');
    renderAll();
  }
}

init();

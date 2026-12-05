// Admin console (admin.html). For now: login form, "no permission" for non-admins,
// and the list of all campuses (drafts included) for admins. Prompt 9 builds the full console in src/admin/.
// The backend enforces every permission; this page only decides what to show.
import '@fortawesome/fontawesome-free/css/all.min.css';
import './style.css';

import * as api from './api.js';
import { applyI18n, pickText, t } from './i18n.js';
import { getState, setState, subscribe } from './store.js';
import { $, clear, el, icon } from './ui/dom.js';
import { languageSelect, openAuthModal, renderUserArea } from './ui/header.js';

const STATUS_STYLE = {
  published: 'bg-emerald-500/15 text-emerald-300',
  draft: 'bg-amber-500/15 text-amber-300',
  archived: 'bg-slate-500/20 text-slate-300',
};

function card(children) {
  return el('div', { class: 'glass-panel rounded-2xl p-6 shadow-2xl fade-up' }, children);
}

function renderLoggedOut(box) {
  box.append(card([
    el('h1', { class: 'text-lg font-bold text-white mb-2', text: t('admin.login_title') }),
    el('button', {
      class: 'btn-hover mt-2 px-4 py-2.5 rounded-lg bg-gradient-to-r from-brand to-accent text-white text-sm font-semibold flex items-center gap-2',
      onclick: () => openAuthModal({ title: t('admin.login_title') }),
    }, [icon('right-to-bracket'), el('span', { text: t('common.login') })]),
  ]));
}

function renderForbidden(box) {
  box.append(card([
    el('div', { class: 'flex items-center gap-3 text-amber-300' }, [icon('lock', 'text-xl'), el('p', { class: 'text-sm', text: t('admin.no_permission') })]),
  ]));
}

async function renderCampuses(box) {
  const panel = card([el('p', { class: 'text-sm text-slate-400', text: t('common.loading') })]);
  box.append(panel);
  try {
    const rows = await api.adminCampuses();
    const head = el('tr', { class: 'text-left text-[11px] uppercase tracking-wider text-slate-500' },
      ['admin.slug', 'admin.name', 'admin.status', 'admin.default', 'admin.counts'].map((k) => el('th', { class: 'py-2 pr-4 font-semibold', text: t(k) })));
    const body = rows.map((r) => el('tr', { class: 'border-t border-slate-700/40 text-sm' }, [
      el('td', { class: 'py-2.5 pr-4 font-mono text-xs text-slate-300', text: r.slug }),
      el('td', { class: 'py-2.5 pr-4 text-white', text: pickText(r.name) || r.campus_name }),
      el('td', { class: 'py-2.5 pr-4' }, [el('span', { class: `px-2 py-0.5 rounded text-[11px] ${STATUS_STYLE[r.status] || ''}`, text: t(`status.${r.status}`) })]),
      el('td', { class: 'py-2.5 pr-4 text-brand' }, r.default ? [icon('star')] : []),
      el('td', { class: 'py-2.5 pr-4 text-slate-400 text-xs', text: `${r.counts.buildings} / ${r.counts.nodes} / ${r.counts.facilities}` }),
    ]));
    panel.replaceChildren(
      el('h1', { class: 'text-lg font-bold text-white mb-4', text: t('admin.campuses') }),
      el('div', { class: 'overflow-x-auto' }, [el('table', { class: 'w-full' }, [el('thead', {}, [head]), el('tbody', {}, body)])]),
      el('p', { class: 'mt-4 text-xs text-slate-500', text: t('admin.more') }),
    );
  } catch (err) {
    panel.replaceChildren(el('p', { class: 'text-sm text-red-300', text: t('common.error', { message: err.message }) }));
  }
}

function render() {
  applyI18n();
  clear($('#lang-slot')).append(languageSelect());
  renderUserArea($('#user-slot'));
  const box = clear($('#content'));
  const user = getState().user;
  if (!user) renderLoggedOut(box);
  else if (user.role !== 'admin') renderForbidden(box);
  else renderCampuses(box);
}

async function init() {
  subscribe((_s, changed) => { if (changed.includes('user') || changed.includes('lang')) render(); });
  try {
    setState({ user: await api.me() });
  } catch {
    setState({ user: null });
  }
  render();
}

init();

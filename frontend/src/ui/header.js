// Shared header widgets: language switcher, login/register modal, user chip.
import * as api from '../api.js';
import { applyI18n, LANGUAGES, t } from '../i18n.js';
import { getState, setState } from '../store.js';
import { campusName } from './branding.js';
import { clear, el, icon } from './dom.js';

// <select> with the languages this campus offers (branding.languages).
export function languageSelect(languages, className = '') {
  const allowed = (languages && languages.length ? languages : LANGUAGES).filter((l) => LANGUAGES.includes(l));
  const select = el('select', {
    class: `bg-slate-800/60 border border-slate-700/50 rounded-lg px-2 py-1.5 text-xs text-slate-200 cursor-pointer hover:border-brand/40 focus:outline-none focus:border-brand ${className}`,
    'aria-label': t('lang.label'),
    onchange: (e) => changeLanguage(e.target.value),
  });
  for (const lang of allowed) {
    select.append(el('option', { value: lang, text: t(`lang.${lang}`), selected: lang === getState().lang }));
  }
  return select;
}

export function changeLanguage(lang) {
  setState({ lang });
  applyI18n();
  if (getState().user) api.saveSettings({ language: lang }).catch(() => {}); // best effort
}

// If the current language is not offered by this campus, switch to the campus default.
export function ensureCampusLanguage(branding) {
  const langs = branding?.languages || LANGUAGES;
  if (!langs.includes(getState().lang)) setState({ lang: branding?.default_language || langs[0] });
}

// After login: use the user's saved language / accessible preference.
export async function loadUserPreferences() {
  try {
    const s = await api.getSettings();
    const patch = { accessible: !!s.accessible_default };
    const langs = getState().campusData?.branding?.languages || LANGUAGES;
    if (s.language && langs.includes(s.language)) patch.lang = s.language;
    setState(patch);
    applyI18n();
  } catch {
    /* settings are optional */
  }
}

// ------------------------------------------------------------------ auth modal

function field(labelKey, attrs) {
  const input = el('input', {
    class: 'nav-input w-full bg-slate-800/70 border border-slate-700/60 rounded-lg px-3 py-2.5 text-sm text-white placeholder-slate-500',
    ...attrs,
  });
  return { wrap: el('label', { class: 'block' }, [el('span', { class: 'block text-xs text-slate-400 mb-1', text: t(labelKey) }), input]), input };
}

// Opens a modal; resolves with the user after a successful login / register, or null if closed.
export function openAuthModal({ mode = 'login', title } = {}) {
  return new Promise((resolve) => {
    let current = mode;
    const backdrop = el('div', { class: 'fixed inset-0 z-[100] bg-black/60 backdrop-blur-sm flex items-center justify-center p-4' });
    const card = el('div', { class: 'glass-panel rounded-2xl w-full max-w-sm p-6 shadow-2xl', role: 'dialog', 'aria-modal': 'true' });
    backdrop.append(card);

    function close(result) {
      backdrop.remove();
      document.removeEventListener('keydown', onKey);
      resolve(result);
    }
    function onKey(e) {
      if (e.key === 'Escape') close(null);
    }
    backdrop.addEventListener('click', (e) => e.target === backdrop && close(null));
    document.addEventListener('keydown', onKey);

    function render() {
      clear(card);
      const branding = getState().campusData?.branding;
      const heading = current === 'login' ? title || t('auth.login_title', { name: campusName(branding) }) : t('auth.register_title');
      const user = field('common.username', { name: 'username', autocomplete: 'username', required: true, minlength: 3, maxlength: 32 });
      const email = current === 'register' ? field('common.email', { name: 'email', type: 'email', autocomplete: 'email', required: true }) : null;
      const pass = field('common.password', {
        name: 'password', type: 'password', required: true,
        autocomplete: current === 'login' ? 'current-password' : 'new-password',
        placeholder: current === 'register' ? t('auth.password_hint') : '',
      });
      const errorBox = el('p', { class: 'text-xs text-red-400 min-h-[1rem]', role: 'alert' });
      const submit = el('button', {
        type: 'submit',
        class: 'btn-hover w-full py-2.5 rounded-lg bg-gradient-to-r from-brand to-accent text-white text-sm font-semibold shadow-lg shadow-brand/25',
        text: current === 'login' ? t('common.login') : t('common.register'),
      });
      const form = el('form', { class: 'space-y-3' }, [user.wrap, email?.wrap, pass.wrap, errorBox, submit]);
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        submit.disabled = true;
        errorBox.textContent = '';
        try {
          const result = current === 'login'
            ? await api.login(user.input.value.trim(), pass.input.value)
            : await api.register(user.input.value.trim(), email.input.value.trim(), pass.input.value);
          setState({ user: result });
          close(result);
        } catch (err) {
          errorBox.textContent = err.message;
          submit.disabled = false;
        }
      });
      const toggle = el('button', {
        type: 'button', class: 'text-xs text-brand hover:underline',
        text: current === 'login' ? t('auth.to_register') : t('auth.to_login'),
        onclick: () => { current = current === 'login' ? 'register' : 'login'; render(); },
      });
      card.append(
        el('div', { class: 'flex items-center justify-between mb-4' }, [
          el('h2', { class: 'text-base font-bold text-white', text: heading }),
          el('button', { type: 'button', class: 'text-slate-400 hover:text-white', 'aria-label': t('common.cancel'), onclick: () => close(null) }, [icon('xmark')]),
        ]),
        form,
        el('div', { class: 'mt-4 flex flex-col gap-2 items-start' }, [toggle, el('p', { class: 'text-[11px] text-slate-500', text: t('auth.guest_note') })]),
      );
      user.input.focus();
    }
    render();
    document.body.append(backdrop);
  });
}

// ------------------------------------------------------------------ user chip

// Renders "Log in" for guests, or the username + log-out button, into `container`.
export function renderUserArea(container) {
  clear(container);
  const user = getState().user;
  if (!user) {
    container.append(el('button', {
      class: 'btn-hover flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-800/60 border border-slate-700/50 text-slate-300 hover:text-brand hover:border-brand/40 text-xs',
      onclick: async () => {
        const u = await openAuthModal();
        if (u) await loadUserPreferences();
      },
    }, [icon('right-to-bracket', 'text-[11px]'), el('span', { text: t('common.login') })]));
    return;
  }
  container.append(
    el('div', { class: 'flex items-center gap-2' }, [
      el('div', { class: 'w-8 h-8 rounded-full bg-gradient-to-br from-brand to-accent flex items-center justify-center text-xs font-bold text-white ring-2 ring-brand/30', text: user.username.slice(0, 1).toUpperCase() }),
      el('div', { class: 'leading-tight hidden lg:block' }, [
        el('div', { class: 'text-xs font-semibold text-white', text: user.username }),
        el('div', { class: 'text-[10px] text-slate-400', text: user.role }),
      ]),
    ]),
    el('button', {
      class: 'btn-hover w-8 h-8 rounded-lg bg-slate-800/60 border border-slate-700/50 flex items-center justify-center text-slate-400 hover:text-red-400',
      title: t('common.logout'), 'aria-label': t('common.logout'),
      onclick: async () => {
        await api.logout().catch(() => {});
        setState({ user: null });
      },
    }, [icon('right-from-bracket', 'text-xs')]),
  );
}

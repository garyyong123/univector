// Tiny global store: one state object, shallow-merge updates, change listeners.
const LANG_KEY = 'univector.lang';
const SUPPORTED = ['zh', 'en', 'ms'];

function initialLang() {
  const saved = localStorage.getItem(LANG_KEY);
  if (SUPPORTED.includes(saved)) return saved;
  const nav = (navigator.language || 'en').toLowerCase();
  if (nav.startsWith('zh')) return 'zh';
  if (nav.startsWith('ms') || nav.startsWith('id')) return 'ms';
  return 'en';
}

function initialCampus() {
  const slug = new URLSearchParams(location.search).get('campus');
  return slug && /^[a-z0-9][a-z0-9_-]{0,63}$/.test(slug) ? slug : null;
}

function initialMode() {
  return new URLSearchParams(location.search).get('mode') === 'navigate' ? 'navigate' : 'explore';
}

const state = {
  campus: initialCampus(), // slug; null = let the backend pick its default campus
  campusData: null, // GET /api/campus response
  lang: initialLang(), // zh | en | ms
  user: null, // {user_id, username, role} or null for guests
  mode: initialMode(), // map.html: 'explore' (look around) | 'navigate' (start -> destination -> route)
  start: null, // node id of the starting point -- always picked by the user (search / building / common start), never GPS
  flow: 'idle', // navigation flow state machine (later modules)
  accessible: false, // accessible mode: lifts and ramps only
  destinationNodeId: null, // active destination node id
  activeRoute: null, // active route object
  activeStepIndex: 0, // highlighted step index
  focusedBuildingId: null, // selected building id
  indoorBuildingId: null, // building currently in indoor multi-floor mode
  indoorFloor: null, // null = all floors, or integer floor
};

const listeners = new Set();

export function getState() {
  return state;
}

export function setState(patch) {
  const changed = Object.keys(patch).filter((k) => state[k] !== patch[k]);
  if (!changed.length) return;
  Object.assign(state, patch);
  if (changed.includes('lang')) localStorage.setItem(LANG_KEY, state.lang);
  listeners.forEach((fn) => fn(state, changed));
}

// fn(state, changedKeys) is called after every change; returns an unsubscribe function.
export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

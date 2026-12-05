// Every backend call goes through this file.
// - adds ?campus=<slug> automatically (from the store) for campus endpoints
// - sends cookies (credentials: 'include') so the Flask session works
// - aborts after 15 seconds
// - normalises every failure to an ApiError {code, message, status}
import { getState } from './store.js';

const TIMEOUT_MS = 15000;

export class ApiError extends Error {
  constructor(code, message, status = 0) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

function buildUrl(path, { query = {}, campus = true } = {}) {
  const url = new URL(`/api${path}`, location.origin);
  const slug = getState().campus;
  if (campus && slug) url.searchParams.set('campus', slug);
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null) url.searchParams.set(k, v);
  }
  return url.pathname + url.search;
}

async function request(path, { method = 'GET', json, form, query, campus = true } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  const init = { method, credentials: 'include', signal: controller.signal, headers: {} };
  if (json !== undefined) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(json);
  } else if (form !== undefined) {
    init.body = form; // FormData: the browser sets the multipart boundary
  }

  let response;
  try {
    response = await fetch(buildUrl(path, { query, campus }), init);
  } catch (err) {
    if (err.name === 'AbortError') throw new ApiError('timeout', 'The server took too long to answer.');
    throw new ApiError('network_error', 'Cannot reach the server.');
  } finally {
    clearTimeout(timer);
  }

  let body = null;
  const type = response.headers.get('Content-Type') || '';
  if (type.includes('application/json')) {
    body = await response.json().catch(() => null);
  }
  if (!response.ok) {
    const err = body?.error;
    throw new ApiError(err?.code || `http_${response.status}`, err?.message || response.statusText, response.status);
  }
  return body;
}

// ---- campus
export const health = () => request('/health', { campus: false });
// listCampuses({q}) searches by university, campus name and location; {all: true} = admins see drafts too.
export const listCampuses = ({ q, all = false } = {}) =>
  request('/campuses', { campus: false, query: { q: q || undefined, all: all ? 1 : undefined } });
export const getCampus = () => request('/campus');
export const campusOverview = () => request('/campus/overview');

// ---- navigation (AI endpoints; mocks for now)
// role 'destination': where to go (node / category / clarify); role 'start': where the user is (node / clarify).
// The starting point is always picked by the user -- there is no GPS.
export const understand = (text, lang, role = 'destination', currentNode = null) =>
  request('/understand', { method: 'POST', json: { text, lang, role, current_node: currentNode ?? undefined } });
export const destination = (text, lang, currentNode) => understand(text, lang, 'destination', currentNode);
export const route = (payload) => request('/route', { method: 'POST', json: payload });
export function speech(blob, filename = 'speech.webm') {
  const form = new FormData();
  form.append('audio', blob, filename);
  return request('/speech', { method: 'POST', form });
}

// ---- auth
export const register = (username, email, password) =>
  request('/auth/register', { method: 'POST', json: { username, email, password }, campus: false });
export const login = (username, password) =>
  request('/auth/login', { method: 'POST', json: { username, password }, campus: false });
export const logout = () => request('/auth/logout', { method: 'POST', campus: false });
export async function me() {
  try {
    return await request('/auth/me', { campus: false });
  } catch (err) {
    if (err.status === 401) return null; // guest
    throw err;
  }
}

// ---- personal data (logged in)
export const getSettings = () => request('/me/settings', { campus: false });
export const saveSettings = (patch) => request('/me/settings', { method: 'PUT', json: patch, campus: false });
export const getFavourites = () => request('/me/favourites');
export const addFavourite = (target) => request('/me/favourites', { method: 'POST', json: target });
export const removeFavourite = (id) => request(`/me/favourites/${encodeURIComponent(id)}`, { method: 'DELETE', campus: false });
export const getRecent = () => request('/me/recent');

// ---- admin
export const adminCampuses = () => request('/admin/campuses', { campus: false });

// ---- dev tools (DEV_MODE or admin)
export const devStatus = () => request('/dev/status', { campus: false });
export const saveCampusData = (payload) => request('/dev/campus_data', { method: 'PUT', json: payload });
export function uploadCover(file) {
  const form = new FormData();
  form.append('image', file);
  return request('/dev/cover_upload', { method: 'POST', form });
}

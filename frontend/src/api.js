// Every backend call lives here. All paths are relative (/api/...) and proxied by Vite in dev.
import { useStore } from './store.js'

// Append ?campus=<campusId> (from the store) to an /api path.
export function withCampus(path) {
  const campusId = useStore.getState().campusId
  if (!campusId) return path
  const url = new URL(path, window.location.origin)
  url.searchParams.set('campus', campusId)
  return url.pathname + url.search
}

async function request(path, options = {}) {
  const res = await fetch(withCampus(path), options)
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const err = new Error(body?.error || `HTTP ${res.status}`)
    err.code = body?.code
    err.status = res.status
    throw err
  }
  return body
}

const postJson = (path, data) =>
  request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })

const postForm = (path, fields) => {
  const form = new FormData()
  for (const [k, v] of Object.entries(fields)) form.append(k, v)
  return request(path, { method: 'POST', body: form })
}

export const getCampuses = () => request('/api/campuses')

// campus.json of the current campus plus a "branding" field.
export const getCampus = () => request('/api/campus')

export const logoUrl = () => withCampus('/api/campus/logo')

// Photo localisation: file is a File/Blob.
export const locateByImage = (file) => postForm('/api/locate', { image: file })

// Text localisation.
export const locateByText = (text, lang) => postJson('/api/locate', { text, lang })

export const parseDestination = (text, lang, currentNode) =>
  postJson('/api/destination', { text, lang, ...(currentNode ? { current_node: currentNode } : {}) })

// Pass either { to } or { toCategory }.
export const getRoute = ({ from, to, toCategory, accessible = false, lang = 'en' }) =>
  postJson('/api/route', {
    from,
    ...(to ? { to } : { to_category: toCategory }),
    accessible,
    lang,
  })

// audio: Blob from MediaRecorder (webm/ogg/mp4/wav).
export const transcribe = (audio, filename = 'speech.webm') => {
  const form = new FormData()
  form.append('audio', audio, filename)
  return request('/api/speech', { method: 'POST', body: form })
}

export const refImageUrl = (landmarkId, filename) => withCampus(`/api/refs/${landmarkId}/${filename}`)

// DEV_MODE only
export const devUploadRef = (landmarkId, split, image) =>
  postForm('/api/dev/ref_upload', { landmark_id: landmarkId, split, image })
export const devListTestImages = () => request('/api/dev/test_images')

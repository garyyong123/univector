import { useEffect } from 'react'
import { getCampus, getCampuses } from './api.js'
import { useStore } from './store.js'
import { pick } from './i18n.js'
import CampusHeader from './components/ui/CampusHeader.jsx'
import ConnectionStatus from './components/ui/ConnectionStatus.jsx'
import CampusList from './components/ui/CampusList.jsx'

export default function App() {
  const { campusId, campus, lang, setLang, setCampuses, setCampusId, setCampus, setCampusError } = useStore()

  // 1. List the available campus packs; with no ?campus= in the URL use the backend's default (CAMPUS_ID).
  useEffect(() => {
    getCampuses()
      .then((list) => {
        setCampuses(list)
        const fallback = list.find((c) => c.default) || list[0]
        if (!useStore.getState().campusId && fallback) setCampusId(fallback.id)
      })
      .catch((e) => setCampusError(e.message))
  }, [setCampuses, setCampusId, setCampusError])

  // 2. Load the selected campus (api.js adds ?campus= automatically).
  useEffect(() => {
    if (!campusId) return
    getCampus().then(setCampus).catch((e) => setCampusError(e.message))
  }, [campusId, setCampus, setCampusError])

  // 3. Apply branding: languages, page title, brand colour.
  const branding = campus?.branding
  useEffect(() => {
    if (!branding) return
    if (!branding.languages.includes(lang)) setLang(branding.default_language)
    document.title = pick(branding.name, lang)
  }, [branding, lang, setLang])

  return (
    <main
      className="min-h-screen bg-slate-50 p-8 text-slate-800"
      style={{ '--brand': branding?.primary_color || '#475569' }}
    >
      <div className="mx-auto max-w-xl space-y-4">
        <CampusHeader />
        <ConnectionStatus />
        <CampusList />
      </div>
    </main>
  )
}

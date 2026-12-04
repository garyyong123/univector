import { Check } from 'lucide-react'
import { useStore } from '../../store.js'
import { pick, t } from '../../i18n.js'

// Lists every campus pack the backend loaded; clicking one switches ?campus=.
export default function CampusList() {
  const { campuses, campusId, setCampusId, lang } = useStore()
  if (!campuses.length) return null
  return (
    <section className="rounded border bg-white p-4">
      <h2 className="mb-2 text-sm font-medium text-slate-500">{t('availableCampuses', lang)}</h2>
      <ul className="space-y-1">
        {campuses.map((c) => (
          <li key={c.id}>
            <button
              className="flex w-full items-center gap-2 rounded px-2 py-1 text-left hover:bg-slate-100"
              onClick={() => setCampusId(c.id)}
            >
              <span className="h-3 w-3 rounded-full" style={{ background: c.primary_color }} />
              <span>{pick(c.name, lang)}</span>
              <code className="text-xs text-slate-400">?campus={c.id}</code>
              {c.id === campusId && <Check size={16} className="ml-auto text-emerald-600" />}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

import { Loader2, Server, TriangleAlert } from 'lucide-react'
import { useStore } from '../../store.js'
import { t } from '../../i18n.js'

// Proves frontend <-> backend wiring for the selected campus pack.
export default function ConnectionStatus() {
  const { campus, campusError, lang } = useStore()

  if (campusError)
    return (
      <p className="flex items-center gap-2 rounded bg-red-50 p-4 text-red-700">
        <TriangleAlert size={18} /> {t('backendError', lang)}: {campusError}
      </p>
    )
  if (!campus)
    return (
      <p className="flex items-center gap-2 p-4">
        <Loader2 size={18} className="animate-spin" /> {t('loading', lang)}
      </p>
    )
  return (
    <p className="flex items-center gap-2 rounded bg-emerald-50 p-4 text-emerald-800">
      <Server size={18} />
      <span data-testid="campus-stats">
        Buildings: {campus.buildings.length}, Nodes: {campus.nodes.length}
      </span>
    </p>
  )
}

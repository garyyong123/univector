import { logoUrl } from '../../api.js'
import { useStore } from '../../store.js'
import { pick, t } from '../../i18n.js'

const LANG_NAMES = { zh: '中文', en: 'English', ms: 'Bahasa Melayu' }

// Title, logo and language choices all come from the campus pack's branding.json.
export default function CampusHeader() {
  const { campus, lang, setLang } = useStore()
  const branding = campus?.branding
  return (
    <header className="flex items-center justify-between gap-4 border-b-4 pb-3" style={{ borderColor: 'var(--brand)' }}>
      <div className="flex items-center gap-3">
        {branding?.logo && <img src={logoUrl()} alt="" className="h-10 w-10" />}
        <div>
          <h1 className="text-2xl font-semibold" style={{ color: 'var(--brand)' }}>
            {branding ? pick(branding.name, lang) : t('appTitle', lang)}
          </h1>
          <p className="text-sm text-slate-500">{t('appTitle', lang)}</p>
        </div>
      </div>
      <select
        aria-label={t('language', lang)}
        className="rounded border px-2 py-1"
        value={lang}
        onChange={(e) => setLang(e.target.value)}
      >
        {(branding?.languages || ['en']).map((l) => (
          <option key={l} value={l}>
            {LANG_NAMES[l] || l}
          </option>
        ))}
      </select>
    </header>
  )
}

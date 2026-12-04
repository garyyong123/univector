// Generic UI strings (no school names: those come from the campus pack's branding.json).
// UI strings in three languages. Use t(key, lang); falls back to en, then to the key.
const STRINGS = {
  appTitle: { zh: '校园导航', en: 'Campus Navigator', ms: 'Navigasi Kampus' },
  availableCampuses: { zh: '可用校园', en: 'Available campuses', ms: 'Kampus tersedia' },
  language: { zh: '语言', en: 'Language', ms: 'Bahasa' },
  loading: { zh: '加载中…', en: 'Loading…', ms: 'Memuatkan…' },
  backendError: { zh: '无法连接后端', en: 'Cannot reach backend', ms: 'Tidak dapat menghubungi pelayan' },
  whereAreYou: { zh: '你现在在哪里？', en: 'Where are you now?', ms: 'Di manakah anda sekarang?' },
  takePhoto: { zh: '拍照定位', en: 'Take a photo', ms: 'Ambil gambar' },
  describe: { zh: '文字描述', en: 'Describe it', ms: 'Huraikan' },
  speak: { zh: '语音输入', en: 'Speak', ms: 'Bercakap' },
  confirmLocation: { zh: '是这里吗？', en: 'Is this where you are?', ms: 'Adakah anda di sini?' },
  whereToGo: { zh: '你想去哪里？', en: 'Where do you want to go?', ms: 'Ke mana anda mahu pergi?' },
  accessibleMode: { zh: '无障碍路线', en: 'Step-free route', ms: 'Laluan tanpa tangga' },
  next: { zh: '下一步', en: 'Next', ms: 'Seterusnya' },
  prev: { zh: '上一步', en: 'Back', ms: 'Kembali' },
  readAloud: { zh: '朗读', en: 'Read aloud', ms: 'Baca kuat' },
  arrived: { zh: '已到达', en: 'You have arrived', ms: 'Anda telah tiba' },
}

export function t(key, lang = 'en') {
  const entry = STRINGS[key]
  return entry ? entry[lang] || entry.en : key
}

// Pick a language from a {"zh","en","ms"} data field (contract rule: fall back to en).
export function pick(ml, lang = 'en') {
  if (!ml) return ''
  return ml[lang] || ml.en || ''
}

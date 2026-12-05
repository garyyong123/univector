// UI strings in zh / en / ms. Campus content (names, descriptions) comes from the campus pack
// as multilingual objects and is shown with pickText().
import { getState } from './store.js';

const STRINGS = {
  zh: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': '语言',
    'common.login': '登录', 'common.logout': '退出登录', 'common.register': '注册', 'common.cancel': '取消',
    'common.username': '用户名', 'common.email': '邮箱', 'common.password': '密码', 'common.loading': '加载中…',
    'common.retry': '重试', 'common.later': '后续模块', 'common.error': '出错了：{message}',
    'auth.login_title': '登录 {name}', 'auth.register_title': '创建账号',
    'auth.to_register': '没有账号？注册', 'auth.to_login': '已有账号？登录',
    'auth.guest_note': '不登录也可以使用全部导航功能；登录后可保存收藏和最近记录。',
    'auth.password_hint': '至少 8 个字符',
    'landing.badge': 'AI 校园导航', 'landing.title': '在{name}轻松找到路',
    'landing.subtitle': '拍张照、打几个字或者说一句话告诉我们你在哪，室内室外一路带你到目的地。',
    'landing.search': '搜索地点…', 'landing.map': '交互地图', 'landing.voice': '语音输入（即将推出）',
    'landing.locate': '我在哪', 'landing.navigate': '开始导航', 'landing.recent': '最近记录',
    'landing.stats': '{buildings} 栋建筑 · {landmarks} 个地标',
    'nav.home': '首页', 'nav.campus_map': '校园地图', 'nav.navigation': '导航', 'nav.subtitle': '{short} · 3D 导航',
    'map.campus': '校园', 'map.where': '你在哪里？', 'map.where_ph': '描述你看到的东西…',
    'map.where_hint': '拍照、文字或语音定位将在后续模块加入。',
    'map.destination': '目的地', 'map.dest_ph': '你想去哪里？', 'map.directions': '获取路线',
    'map.steps': '分步导航', 'map.steps_empty': '路线规划后会在这里显示每一步。',
    'map.controls': '地图控制', 'map.mode': '出行方式', 'map.accessible': '无障碍路线（只走电梯和坡道）',
    'map.layers': '地图图层', 'map.labels': '建筑标签', 'map.paths': '道路与步道', 'map.floors': '楼层',
    'map.buildings': '建筑', 'map.nodes': '路网节点', 'map.landmarks': '地标', 'map.edges': '路段',
    'map.scene_title': '校园数据已加载', 'map.scene_note': '3D 校园视图将在后续模块中出现在这里。',
    'map.loading': '正在加载校园…', 'map.no_campus': '还没有已发布的校园。请先导入一个校园包。',
    'admin.title': '管理后台', 'admin.login_title': '管理员登录', 'admin.no_permission': '你没有权限访问管理后台。',
    'admin.campuses': '全部校园（含草稿）', 'admin.slug': '标识', 'admin.name': '名称', 'admin.status': '状态',
    'admin.default': '默认', 'admin.counts': '建筑 / 节点 / 地标', 'admin.more': '完整管理功能将在 Prompt 9 中加入。',
    'status.draft': '草稿', 'status.published': '已发布', 'status.archived': '已归档',
  },
  en: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': 'Language',
    'common.login': 'Log in', 'common.logout': 'Log out', 'common.register': 'Register', 'common.cancel': 'Cancel',
    'common.username': 'Username', 'common.email': 'Email', 'common.password': 'Password', 'common.loading': 'Loading…',
    'common.retry': 'Retry', 'common.later': 'Later module', 'common.error': 'Something went wrong: {message}',
    'auth.login_title': 'Log in to {name}', 'auth.register_title': 'Create an account',
    'auth.to_register': 'No account? Register', 'auth.to_login': 'Have an account? Log in',
    'auth.guest_note': 'Navigation works without an account; log in to keep favourites and recent places.',
    'auth.password_hint': 'At least 8 characters',
    'landing.badge': 'AI campus navigation', 'landing.title': 'Find your way around {name}',
    'landing.subtitle': 'Tell us where you are with a photo, a few words or your voice, and we will guide you indoors and out.',
    'landing.search': 'Search for a place…', 'landing.map': 'Interactive Map', 'landing.voice': 'Voice input (coming soon)',
    'landing.locate': 'Where am I?', 'landing.navigate': 'Navigate', 'landing.recent': 'Recent',
    'landing.stats': '{buildings} buildings · {landmarks} landmarks',
    'nav.home': 'Home', 'nav.campus_map': 'Campus Map', 'nav.navigation': 'Navigation', 'nav.subtitle': '{short} · 3D Navigation',
    'map.campus': 'Campus', 'map.where': 'Where are you?', 'map.where_ph': 'Describe what you can see…',
    'map.where_hint': 'Photo, text and voice location arrive in a later module.',
    'map.destination': 'Destination', 'map.dest_ph': 'Where do you want to go?', 'map.directions': 'Get Directions',
    'map.steps': 'Step-by-Step', 'map.steps_empty': 'Each step appears here once a route is planned.',
    'map.controls': 'Map Controls', 'map.mode': 'Travel mode', 'map.accessible': 'Accessible route (lifts and ramps only)',
    'map.layers': 'Map Layers', 'map.labels': 'Building labels', 'map.paths': 'Roads & pathways', 'map.floors': 'Floors',
    'map.buildings': 'Buildings', 'map.nodes': 'Route nodes', 'map.landmarks': 'Landmarks', 'map.edges': 'Path segments',
    'map.scene_title': 'Campus data loaded', 'map.scene_note': 'The 3D campus view will appear here in a later module.',
    'map.loading': 'Loading campus…', 'map.no_campus': 'No published campus yet. Import a campus pack first.',
    'admin.title': 'Admin Console', 'admin.login_title': 'Administrator log in', 'admin.no_permission': 'You do not have permission to use the admin console.',
    'admin.campuses': 'All campuses (drafts included)', 'admin.slug': 'Slug', 'admin.name': 'Name', 'admin.status': 'Status',
    'admin.default': 'Default', 'admin.counts': 'Buildings / nodes / landmarks', 'admin.more': 'The full console arrives in Prompt 9.',
    'status.draft': 'Draft', 'status.published': 'Published', 'status.archived': 'Archived',
  },
  ms: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': 'Bahasa',
    'common.login': 'Log masuk', 'common.logout': 'Log keluar', 'common.register': 'Daftar', 'common.cancel': 'Batal',
    'common.username': 'Nama pengguna', 'common.email': 'E-mel', 'common.password': 'Kata laluan', 'common.loading': 'Memuatkan…',
    'common.retry': 'Cuba lagi', 'common.later': 'Modul akan datang', 'common.error': 'Ralat: {message}',
    'auth.login_title': 'Log masuk ke {name}', 'auth.register_title': 'Cipta akaun',
    'auth.to_register': 'Tiada akaun? Daftar', 'auth.to_login': 'Sudah ada akaun? Log masuk',
    'auth.guest_note': 'Navigasi boleh digunakan tanpa akaun; log masuk untuk simpan kegemaran dan tempat terkini.',
    'auth.password_hint': 'Sekurang-kurangnya 8 aksara',
    'landing.badge': 'Navigasi kampus AI', 'landing.title': 'Cari jalan anda di {name}',
    'landing.subtitle': 'Beritahu kami lokasi anda dengan foto, beberapa perkataan atau suara, dan kami akan membimbing anda di dalam dan luar bangunan.',
    'landing.search': 'Cari tempat…', 'landing.map': 'Peta Interaktif', 'landing.voice': 'Input suara (akan datang)',
    'landing.locate': 'Di mana saya?', 'landing.navigate': 'Navigasi', 'landing.recent': 'Terkini',
    'landing.stats': '{buildings} bangunan · {landmarks} mercu tanda',
    'nav.home': 'Utama', 'nav.campus_map': 'Peta Kampus', 'nav.navigation': 'Navigasi', 'nav.subtitle': '{short} · Navigasi 3D',
    'map.campus': 'Kampus', 'map.where': 'Di mana anda?', 'map.where_ph': 'Terangkan apa yang anda nampak…',
    'map.where_hint': 'Lokasi melalui foto, teks dan suara akan ditambah dalam modul akan datang.',
    'map.destination': 'Destinasi', 'map.dest_ph': 'Ke mana anda mahu pergi?', 'map.directions': 'Dapatkan Arah',
    'map.steps': 'Langkah demi Langkah', 'map.steps_empty': 'Setiap langkah dipaparkan di sini selepas laluan dirancang.',
    'map.controls': 'Kawalan Peta', 'map.mode': 'Mod perjalanan', 'map.accessible': 'Laluan mesra OKU (lif dan tanjakan sahaja)',
    'map.layers': 'Lapisan Peta', 'map.labels': 'Label bangunan', 'map.paths': 'Jalan & laluan', 'map.floors': 'Aras',
    'map.buildings': 'Bangunan', 'map.nodes': 'Nod laluan', 'map.landmarks': 'Mercu tanda', 'map.edges': 'Segmen laluan',
    'map.scene_title': 'Data kampus dimuatkan', 'map.scene_note': 'Paparan kampus 3D akan muncul di sini dalam modul akan datang.',
    'map.loading': 'Memuatkan kampus…', 'map.no_campus': 'Belum ada kampus diterbitkan. Import pek kampus dahulu.',
    'admin.title': 'Konsol Pentadbir', 'admin.login_title': 'Log masuk pentadbir', 'admin.no_permission': 'Anda tiada kebenaran untuk konsol pentadbir.',
    'admin.campuses': 'Semua kampus (termasuk draf)', 'admin.slug': 'Slug', 'admin.name': 'Nama', 'admin.status': 'Status',
    'admin.default': 'Lalai', 'admin.counts': 'Bangunan / nod / mercu tanda', 'admin.more': 'Konsol penuh akan datang dalam Prompt 9.',
    'status.draft': 'Draf', 'status.published': 'Diterbitkan', 'status.archived': 'Diarkibkan',
  },
};

export const LANGUAGES = ['zh', 'en', 'ms'];

// t('landing.title', {name: 'Demo Mini'}) -> string in the current language (falls back to English, then the key).
export function t(key, vars = {}) {
  const lang = getState().lang;
  const template = STRINGS[lang]?.[key] ?? STRINGS.en[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name) => (name in vars ? String(vars[name]) : `{${name}}`));
}

// Text of a multilingual {zh, en, ms} object: current language -> campus default -> en -> any.
export function pickText(obj, lang = getState().lang) {
  if (!obj || typeof obj !== 'object') return typeof obj === 'string' ? obj : '';
  const fallback = getState().campusData?.branding?.default_language;
  for (const key of [lang, fallback, 'en', ...LANGUAGES]) {
    if (key && typeof obj[key] === 'string' && obj[key].trim()) return obj[key];
  }
  return '';
}

// Fill every [data-i18n] element's text (and [data-i18n-placeholder] / [data-i18n-title]).
export function applyI18n(root = document) {
  document.documentElement.lang = { zh: 'zh-CN', en: 'en', ms: 'ms' }[getState().lang];
  root.querySelectorAll('[data-i18n]').forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  root.querySelectorAll('[data-i18n-placeholder]').forEach((node) => {
    node.placeholder = t(node.dataset.i18nPlaceholder);
  });
  root.querySelectorAll('[data-i18n-title]').forEach((node) => {
    node.title = t(node.dataset.i18nTitle);
  });
}

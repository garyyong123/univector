// UI strings in zh / en / ms. Campus content (names, descriptions) comes from the campus pack
// as multilingual objects and is shown with pickText().
import { getState } from './store.js';

const STRINGS = {
  zh: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': '语言',
    'common.login': '登录', 'common.logout': '退出登录', 'common.register': '注册', 'common.cancel': '取消',
    'common.username': '用户名', 'common.email': '邮箱', 'common.password': '密码', 'common.loading': '加载中…',
    'common.retry': '重试', 'common.later': '后续模块', 'common.error': '出错了：{message}', 'common.clear': '清除',
    'auth.login_title': '登录 {name}', 'auth.register_title': '创建账号',
    'auth.to_register': '没有账号？注册', 'auth.to_login': '已有账号？登录',
    'auth.guest_note': '不登录也可以使用全部导航功能；登录后可保存收藏和最近记录。',
    'auth.password_hint': '至少 8 个字符',
    'landing.badge': 'AI 校园导航', 'landing.title': '在任何校园都能轻松找到路',
    'landing.subtitle': '选择学校，在 3D 中探索校园，室内室外一步步带你到目的地。',
    'landing.search': '搜索大学、校区或地点…', 'landing.voice': '语音输入（即将推出）',
    'landing.featured': '精选校园', 'landing.results': '搜索结果', 'landing.no_results': '没有找到与“{q}”匹配的校园。',
    'landing.view': '查看校园', 'landing.card_stats': '{buildings} 栋建筑 · {facilities} 处设施',
    'campus.explore': '探索 3D 校园', 'campus.back': '全部校园', 'campus.stat_buildings': '建筑',
    'campus.stat_facilities': '设施', 'campus.stat_indoor': '有室内地图的建筑', 'campus.highlights': '热门目的地',
    'campus.start_points': '常用起点', 'campus.start_note': '起点由你自己选择——UniVector 不使用 GPS 定位。',
    'campus.not_found': '找不到这个校园。', 'campus.none': '暂无',
    'nav.home': '首页', 'nav.overview': '校园概览', 'nav.campus_map': '校园地图', 'nav.navigation': '导航', 'nav.subtitle': '{short} · 3D 导航',
    'map.campus': '校园', 'map.where': '起点', 'map.where_ph': '搜索，或选择一个常用起点…',
    'map.where_hint': '起点由你手动选择，不使用 GPS。', 'map.start_points': '常用起点',
    'map.explore': '探索', 'map.navigate': '导航', 'map.categories': '分类', 'map.no_places': '这个分类下暂无地点。',
    'map.facilities': '设施',
    'map.destination': '目的地', 'map.dest_ph': '你想去哪里？', 'map.directions': '获取路线',
    'map.steps': '分步导航', 'map.steps_empty': '路线规划后会在这里显示每一步。',
    'map.controls': '地图控制', 'map.mode': '出行方式', 'map.accessible': '无障碍路线（只走电梯和坡道）',
    'map.layers': '地图图层', 'map.labels': '建筑标签', 'map.paths': '道路与步道', 'map.floors': '楼层',
    'map.buildings': '建筑', 'map.nodes': '路网节点', 'map.edges': '路段',
    'map.scene_title': '校园数据已加载', 'map.scene_note': '3D 校园视图将在后续模块中出现在这里。',
    'map.loading': '正在加载校园…', 'map.no_campus': '还没有已发布的校园。请先导入一个校园包。',
    'map.view_mode': '视图', 'map.recenter': '回到中心', 'map.zoom_in': '放大', 'map.zoom_out': '缩小',
    'map.rotate_left': '向左旋转', 'map.rotate_right': '向右旋转', 'map.minimap': '小地图',
    'map.facilities_layer': '重要设施', 'map.route_layer': '导航路线',
    'map.camera': '相机视角', 'map.cam_iso': '等轴视角', 'map.cam_top': '俯视', 'map.cam_street': '街景视角',
    'map.display': '显示模式', 'map.day_mode': '日间模式',
    'map.quality': '地图质量', 'map.q_low': '低', 'map.q_medium': '中', 'map.q_high': '高',
    'nav.quick_search': '快捷搜索', 'map.search_ph': '搜索建筑、教室、餐厅…',
    'map.swap': '交换起点与终点', 'map.calculating': '正在规划…', 'map.available_routes': '可选路线',
    'map.routes_count': '{count} 条路线', 'map.route_standard': '标准路线', 'map.route_accessible': '无障碍路线',
    'map.recommended': '推荐', 'map.via_any': '可走楼梯和台阶', 'map.via_ramp': '仅坡道与电梯',
    'map.step_start': '从起点出发', 'map.step_arrive': '到达目的地', 'map.night_mode': '夜间模式', 'map.q_best': '最佳',
    'map.all_floors': '全部', 'map.exit_indoor': '退出室内', 'map.indoor_btn': '查看室内楼层',
    'map.nav_here': '去这里', 'map.set_start': '设为起点', 'map.need_start': '请先选择起点（搜索、点击建筑或选一个常用起点）。',
    'map.need_dest': '请先选择目的地。', 'map.same_place': '起点和目的地是同一个地方。', 'map.clarify': '你指的是哪一个？',
    'map.start_manual': '起点：{name}（手动选择）', 'map.no_accessible': '没有只经坡道和电梯的路线。',
    'map.reset_view': '重置地图视角',
    'admin.title': '管理后台', 'admin.login_title': '管理员登录', 'admin.no_permission': '你没有权限访问管理后台。',
    'admin.campuses': '全部校园（含草稿）', 'admin.slug': '标识', 'admin.name': '名称', 'admin.status': '状态',
    'admin.default': '默认', 'admin.counts': '建筑 / 节点 / 设施', 'admin.more': '完整管理功能将在 Prompt 9 中加入。',
    'status.draft': '草稿', 'status.published': '已发布', 'status.archived': '已归档',
    'group.academic': '教学', 'group.administration': '行政', 'group.library': '图书馆', 'group.accommodation': '住宿',
    'group.food_beverage': '餐饮', 'group.facilities': '设施', 'group.transport': '交通', 'group.other': '其他',
  },
  en: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': 'Language',
    'common.login': 'Log in', 'common.logout': 'Log out', 'common.register': 'Register', 'common.cancel': 'Cancel',
    'common.username': 'Username', 'common.email': 'Email', 'common.password': 'Password', 'common.loading': 'Loading…',
    'common.retry': 'Retry', 'common.later': 'Later module', 'common.error': 'Something went wrong: {message}', 'common.clear': 'Clear',
    'auth.login_title': 'Log in to {name}', 'auth.register_title': 'Create an account',
    'auth.to_register': 'No account? Register', 'auth.to_login': 'Have an account? Log in',
    'auth.guest_note': 'Navigation works without an account; log in to keep favourites and recent places.',
    'auth.password_hint': 'At least 8 characters',
    'landing.badge': 'AI campus navigation', 'landing.title': 'Find your way around any campus',
    'landing.subtitle': 'Pick a school, explore it in 3D and get step-by-step directions, indoors and out.',
    'landing.search': 'Search for a university, campus or location…', 'landing.voice': 'Voice input (coming soon)',
    'landing.featured': 'Featured campuses', 'landing.results': 'Search results', 'landing.no_results': 'No campus matches “{q}”.',
    'landing.view': 'View campus', 'landing.card_stats': '{buildings} buildings · {facilities} facilities',
    'campus.explore': 'Explore 3D Campus', 'campus.back': 'All campuses', 'campus.stat_buildings': 'Buildings',
    'campus.stat_facilities': 'Facilities', 'campus.stat_indoor': 'Buildings with indoor maps', 'campus.highlights': 'Popular destinations',
    'campus.start_points': 'Common starting points', 'campus.start_note': 'You choose where you start — UniVector does not use GPS.',
    'campus.not_found': 'This campus could not be found.', 'campus.none': 'None yet',
    'nav.home': 'Home', 'nav.overview': 'Campus Overview', 'nav.campus_map': 'Campus Map', 'nav.navigation': 'Navigation', 'nav.subtitle': '{short} · 3D Navigation',
    'map.campus': 'Campus', 'map.where': 'Starting point', 'map.where_ph': 'Search, or pick a common starting point…',
    'map.where_hint': 'Chosen by you — no GPS is used.', 'map.start_points': 'Common starting points',
    'map.explore': 'Explore', 'map.navigate': 'Navigate', 'map.categories': 'Categories', 'map.no_places': 'No places in this category yet.',
    'map.facilities': 'Facilities',
    'map.destination': 'Destination', 'map.dest_ph': 'Where do you want to go?', 'map.directions': 'Get Directions',
    'map.steps': 'Step-by-Step', 'map.steps_empty': 'Each step appears here once a route is planned.',
    'map.controls': 'Map Controls', 'map.mode': 'Travel mode', 'map.accessible': 'Accessible route (lifts and ramps only)',
    'map.layers': 'Map Layers', 'map.labels': 'Building labels', 'map.paths': 'Roads & pathways', 'map.floors': 'Floors',
    'map.buildings': 'Buildings', 'map.nodes': 'Route nodes', 'map.edges': 'Path segments',
    'map.scene_title': 'Campus data loaded', 'map.scene_note': 'The 3D campus view will appear here in a later module.',
    'map.loading': 'Loading campus…', 'map.no_campus': 'No published campus yet. Import a campus pack first.',
    'map.view_mode': 'View', 'map.recenter': 'Recenter', 'map.zoom_in': 'Zoom in', 'map.zoom_out': 'Zoom out',
    'map.rotate_left': 'Rotate left', 'map.rotate_right': 'Rotate right', 'map.minimap': 'Minimap',
    'map.facilities_layer': 'Important facilities', 'map.route_layer': 'Navigation route',
    'map.camera': 'Camera Perspective', 'map.cam_iso': 'Isometric', 'map.cam_top': 'Top down', 'map.cam_street': 'Street view',
    'map.display': 'Display Mode', 'map.day_mode': 'Day mode',
    'map.quality': 'Map Quality', 'map.q_low': 'Low', 'map.q_medium': 'Medium', 'map.q_high': 'High',
    'nav.quick_search': 'Quick Search', 'map.search_ph': 'Search buildings, rooms, food…',
    'map.swap': 'Swap start and destination', 'map.calculating': 'Calculating…', 'map.available_routes': 'Available Routes',
    'map.routes_count': '{count} routes', 'map.route_standard': 'Standard Route', 'map.route_accessible': 'Accessible Route',
    'map.recommended': 'Recommended', 'map.via_any': 'Stairs and steps allowed', 'map.via_ramp': 'Ramps & lifts only',
    'map.step_start': 'Start from origin', 'map.step_arrive': 'Arrive at destination', 'map.night_mode': 'Night mode', 'map.q_best': 'Best',
    'map.all_floors': 'All', 'map.exit_indoor': 'Exit Indoor', 'map.indoor_btn': 'Indoor Floors',
    'map.nav_here': 'Directions Here', 'map.set_start': 'Set as Start', 'map.need_start': 'Pick a starting point first (search, click a building or choose a common starting point).',
    'map.need_dest': 'Pick a destination first.', 'map.same_place': 'Start and destination are the same place.', 'map.clarify': 'Which one do you mean?',
    'map.start_manual': 'Start: {name} (chosen by you)', 'map.no_accessible': 'No route with ramps and lifts only.',
    'map.reset_view': 'Reset Map View',
    'admin.title': 'Admin Console', 'admin.login_title': 'Administrator log in', 'admin.no_permission': 'You do not have permission to use the admin console.',
    'admin.campuses': 'All campuses (drafts included)', 'admin.slug': 'Slug', 'admin.name': 'Name', 'admin.status': 'Status',
    'admin.default': 'Default', 'admin.counts': 'Buildings / nodes / facilities', 'admin.more': 'The full console arrives in Prompt 9.',
    'status.draft': 'Draft', 'status.published': 'Published', 'status.archived': 'Archived',
    'group.academic': 'Academic', 'group.administration': 'Administration', 'group.library': 'Library',
    'group.accommodation': 'Accommodation', 'group.food_beverage': 'Food & Beverage', 'group.facilities': 'Facilities',
    'group.transport': 'Transport', 'group.other': 'Other',
  },
  ms: {
    'lang.zh': '中文', 'lang.en': 'English', 'lang.ms': 'Bahasa Melayu', 'lang.label': 'Bahasa',
    'common.login': 'Log masuk', 'common.logout': 'Log keluar', 'common.register': 'Daftar', 'common.cancel': 'Batal',
    'common.username': 'Nama pengguna', 'common.email': 'E-mel', 'common.password': 'Kata laluan', 'common.loading': 'Memuatkan…',
    'common.retry': 'Cuba lagi', 'common.later': 'Modul akan datang', 'common.error': 'Ralat: {message}', 'common.clear': 'Padam',
    'auth.login_title': 'Log masuk ke {name}', 'auth.register_title': 'Cipta akaun',
    'auth.to_register': 'Tiada akaun? Daftar', 'auth.to_login': 'Sudah ada akaun? Log masuk',
    'auth.guest_note': 'Navigasi boleh digunakan tanpa akaun; log masuk untuk simpan kegemaran dan tempat terkini.',
    'auth.password_hint': 'Sekurang-kurangnya 8 aksara',
    'landing.badge': 'Navigasi kampus AI', 'landing.title': 'Cari jalan anda di mana-mana kampus',
    'landing.subtitle': 'Pilih universiti, terokai kampus dalam 3D dan dapatkan arah langkah demi langkah, di dalam dan luar bangunan.',
    'landing.search': 'Cari universiti, kampus atau lokasi…', 'landing.voice': 'Input suara (akan datang)',
    'landing.featured': 'Kampus pilihan', 'landing.results': 'Hasil carian', 'landing.no_results': 'Tiada kampus sepadan dengan “{q}”.',
    'landing.view': 'Lihat kampus', 'landing.card_stats': '{buildings} bangunan · {facilities} kemudahan',
    'campus.explore': 'Terokai Kampus 3D', 'campus.back': 'Semua kampus', 'campus.stat_buildings': 'Bangunan',
    'campus.stat_facilities': 'Kemudahan', 'campus.stat_indoor': 'Bangunan dengan peta dalaman', 'campus.highlights': 'Destinasi popular',
    'campus.start_points': 'Titik mula biasa', 'campus.start_note': 'Anda sendiri memilih titik mula — UniVector tidak menggunakan GPS.',
    'campus.not_found': 'Kampus ini tidak dijumpai.', 'campus.none': 'Belum ada',
    'nav.home': 'Utama', 'nav.overview': 'Gambaran Kampus', 'nav.campus_map': 'Peta Kampus', 'nav.navigation': 'Navigasi', 'nav.subtitle': '{short} · Navigasi 3D',
    'map.campus': 'Kampus', 'map.where': 'Titik mula', 'map.where_ph': 'Cari, atau pilih titik mula biasa…',
    'map.where_hint': 'Dipilih oleh anda — GPS tidak digunakan.', 'map.start_points': 'Titik mula biasa',
    'map.explore': 'Teroka', 'map.navigate': 'Navigasi', 'map.categories': 'Kategori', 'map.no_places': 'Belum ada tempat dalam kategori ini.',
    'map.facilities': 'Kemudahan',
    'map.destination': 'Destinasi', 'map.dest_ph': 'Ke mana anda mahu pergi?', 'map.directions': 'Dapatkan Arah',
    'map.steps': 'Langkah demi Langkah', 'map.steps_empty': 'Setiap langkah dipaparkan di sini selepas laluan dirancang.',
    'map.controls': 'Kawalan Peta', 'map.mode': 'Mod perjalanan', 'map.accessible': 'Laluan mesra OKU (lif dan tanjakan sahaja)',
    'map.layers': 'Lapisan Peta', 'map.labels': 'Label bangunan', 'map.paths': 'Jalan & laluan', 'map.floors': 'Aras',
    'map.buildings': 'Bangunan', 'map.nodes': 'Nod laluan', 'map.edges': 'Segmen laluan',
    'map.scene_title': 'Data kampus dimuatkan', 'map.scene_note': 'Paparan kampus 3D akan muncul di sini dalam modul akan datang.',
    'map.loading': 'Memuatkan kampus…', 'map.no_campus': 'Belum ada kampus diterbitkan. Import pek kampus dahulu.',
    'map.view_mode': 'Paparan', 'map.recenter': 'Pusatkan semula', 'map.zoom_in': 'Zum masuk', 'map.zoom_out': 'Zum keluar',
    'map.rotate_left': 'Putar ke kiri', 'map.rotate_right': 'Putar ke kanan', 'map.minimap': 'Peta mini',
    'map.facilities_layer': 'Kemudahan penting', 'map.route_layer': 'Laluan navigasi',
    'map.camera': 'Perspektif Kamera', 'map.cam_iso': 'Isometrik', 'map.cam_top': 'Pandangan atas', 'map.cam_street': 'Paras jalan',
    'map.display': 'Mod Paparan', 'map.day_mode': 'Mod siang',
    'map.quality': 'Kualiti Peta', 'map.q_low': 'Rendah', 'map.q_medium': 'Sederhana', 'map.q_high': 'Tinggi',
    'nav.quick_search': 'Carian Pantas', 'map.search_ph': 'Cari bangunan, bilik, makanan…',
    'map.swap': 'Tukar mula dan destinasi', 'map.calculating': 'Mengira…', 'map.available_routes': 'Laluan Tersedia',
    'map.routes_count': '{count} laluan', 'map.route_standard': 'Laluan Biasa', 'map.route_accessible': 'Laluan Mesra OKU',
    'map.recommended': 'Disyorkan', 'map.via_any': 'Tangga dibenarkan', 'map.via_ramp': 'Tanjakan & lif sahaja',
    'map.step_start': 'Mula dari lokasi asal', 'map.step_arrive': 'Tiba di destinasi', 'map.night_mode': 'Mod malam', 'map.q_best': 'Terbaik',
    'map.all_floors': 'Semua', 'map.exit_indoor': 'Keluar Dalaman', 'map.indoor_btn': 'Aras Dalaman',
    'map.nav_here': 'Arah Ke Sini', 'map.set_start': 'Tetapkan Mula', 'map.need_start': 'Pilih titik mula dahulu (cari, klik bangunan atau pilih titik mula biasa).',
    'map.need_dest': 'Pilih destinasi dahulu.', 'map.same_place': 'Titik mula dan destinasi adalah tempat yang sama.', 'map.clarify': 'Yang mana satu?',
    'map.start_manual': 'Mula: {name} (dipilih oleh anda)', 'map.no_accessible': 'Tiada laluan dengan tanjakan dan lif sahaja.',
    'map.reset_view': 'Set Semula Paparan',
    'admin.title': 'Konsol Pentadbir', 'admin.login_title': 'Log masuk pentadbir', 'admin.no_permission': 'Anda tiada kebenaran untuk konsol pentadbir.',
    'admin.campuses': 'Semua kampus (termasuk draf)', 'admin.slug': 'Slug', 'admin.name': 'Nama', 'admin.status': 'Status',
    'admin.default': 'Lalai', 'admin.counts': 'Bangunan / nod / kemudahan', 'admin.more': 'Konsol penuh akan datang dalam Prompt 9.',
    'status.draft': 'Draf', 'status.published': 'Diterbitkan', 'status.archived': 'Diarkibkan',
    'group.academic': 'Akademik', 'group.administration': 'Pentadbiran', 'group.library': 'Perpustakaan',
    'group.accommodation': 'Penginapan', 'group.food_beverage': 'Makanan & Minuman', 'group.facilities': 'Kemudahan',
    'group.transport': 'Pengangkutan', 'group.other': 'Lain-lain',
  },
};

export const LANGUAGES = ['zh', 'en', 'ms'];

export function t(key, vars = {}) {
  const lang = getState().lang;
  const template = STRINGS[lang]?.[key] ?? STRINGS.en[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name) => (name in vars ? String(vars[name]) : `{${name}}`));
}

export function pickText(obj, lang = getState().lang) {
  if (!obj || typeof obj !== 'object') return typeof obj === 'string' ? obj : '';
  const fallback = getState().campusData?.branding?.default_language;
  for (const key of [lang, fallback, 'en', ...LANGUAGES]) {
    if (key && typeof obj[key] === 'string' && obj[key].trim()) return obj[key];
  }
  return '';
}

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

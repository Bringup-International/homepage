const legacyRoutes={"mission": "mission", "work": "work", "team": "team", "join": "join", "members": "members", "relief": "work", "develop": "work", "exchange": "work", "inquiry": "members", "donate": "members", "saved": "members"};
function routeLegacyAnchor(){
  let legacy
  try{legacy=decodeURIComponent(location.hash.slice(1))}catch{return}
  if(!Object.hasOwn(legacyRoutes,legacy))return
  const targetElement=document.getElementById(legacy)
  if(targetElement){
    if(legacy==='donate'&&targetElement.tagName==='DETAILS')targetElement.open=true
    return
  }
  const target=new URL(legacyRoutes[legacy]+'.html',location.href)
  if(target.pathname===location.pathname)return
  target.search=location.search
  target.hash=legacy
  location.replace(target.href)
}
window.addEventListener('hashchange',routeLegacyAnchor)
routeLegacyAnchor()

const translations = {
  visitorName:["Name","이름"],
  replyAddress:["Email for replies","답장받을 이메일"],
  generalInquiry:["General inquiry","일반 문의"],
  givingInquiry:["Giving and receipts","기부 및 영수증"],
  sendingInquiry:["Submitting…","접수 중…"],
  acceptedEarlierInquiry:["Your original message was received. Your latest edits haven’t been sent.","처음 보낸 문의는 접수되었습니다. 전송 중 수정한 내용은 아직 보내지 않았습니다."],
  acceptedInquiry:["Thank you. Your message is queued for our team. We’ll reply by email.","문의가 접수되었습니다. 담당자가 이메일로 답변드립니다."],
  missingInquiryName:["Enter your name. Spaces alone are not enough.","이름을 입력해 주세요. 공백만 입력할 수 없습니다."],
  missingInquiryMessage:["Enter a message. Spaces alone are not enough.","문의 내용을 입력해 주세요. 공백만 입력할 수 없습니다."],
  badInquiry:["Check your name, email address and message (up to 450 characters).","이름, 이메일 주소와 문의 내용(450자 이내)을 확인해 주세요."],
  limitInquiry:["Too many requests. Try again later or call (360) 305-2313.","접수 한도를 초과했습니다. 잠시 후 다시 시도하거나 (360) 305-2313으로 전화해 주세요."],
  timeoutInquiry:["We couldn’t confirm receipt within 30 seconds. Your text is still here. Check your connection and retry once, or email contact@bringupus.org.","30초 안에 접수 여부를 확인하지 못했습니다. 입력 내용은 그대로 있습니다. 연결을 확인하고 한 번만 다시 시도하거나 contact@bringupus.org로 연락해 주세요."],
  failedInquiry:["We couldn’t confirm receipt. Retry or contact contact@bringupus.org.","접수 결과를 확인할 수 없습니다. 다시 시도하거나 contact@bringupus.org로 연락해 주세요."],
  requiredText:["Please enter a message.","문의 내용을 입력해 주세요."],
  nonprofit:["Washington nonprofit","워싱턴주 비영리법인"],
  official:["Official website of BRINGUP INTERNATIONAL","BRINGUP INTERNATIONAL 공식 홈페이지"],
  identity:["BRINGUP INTERNATIONAL (BRINGUP US) is a Washington nonprofit corporation recognized under Section 501(c)(3). We operate bringupus.org as our official website. STATION 6103 connects our local mentoring, arts and service activities.","BRINGUP INTERNATIONAL(브링업 인터내셔널 미주, BRINGUP US)은 미국 워싱턴주 비영리법인이며 IRS 501(c)(3) 면세단체입니다. bringupus.org는 우리 단체가 운영하는 공식 홈페이지입니다. STATION 6103에서 지역 멘토링과 예술 활동, 봉사를 연결합니다."],
  aboutLink:["Organization and contact details","단체 정보와 연락처"],
  termsLink:["Terms","이용조건"],
  privacyLink:["Privacy","개인정보 안내"],
  programLink:["Explore STATION 6103 and our programs","STATION 6103과 세 가지 사업 살펴보기"],
  portalInfo:["Use the secure member portal to manage your profile, report a gift or download an available receipt.","회원 포털에서 내 정보 관리, 후원 내역 신고, 발급된 영수증 다운로드를 할 수 있습니다."],
  giveLink:["Giving instructions and receipts","후원 방법과 영수증 안내"],
  donate:["Donate","기부하기"],
  "menu": [
    "Menu",
    "메뉴"
  ],
  "members": [
    "Member hub",
    "회원 공간"
  ],
  "play": [
    "▶ Play clip",
    "▶ 영상 재생"
  ],
  "stop": [
    "■ Stop",
    "■ 정지"
  ],
  "save": [
    "＋ Save to member hub",
    "＋ 회원 공간에 저장"
  ],
  "saved": [
    "✓ Saved · Remove",
    "✓ 저장됨 · 해제"
  ],
  "remove": [
    "Remove",
    "삭제"
  ],
  "interests": [
    "My programs",
    "내 관심 활동"
  ],
  "empty": [
    "Save a program from Our Work to find it here.",
    "주요 활동에서 관심 있는 사업을 저장하면 여기에 표시됩니다."
  ],
  "storage": [
    "Saved only in this browser. Clear saved programs on shared devices.",
    "이 브라우저에만 저장됩니다. 공용 기기에서는 사용 후 삭제해 주세요."
  ],
  "temporary": [
    "Storage unavailable. Selections last until you leave this page.",
    "저장 공간을 사용할 수 없어 현재 페이지에서만 유지됩니다."
  ],
  "stationQuestion": [
    "What happens at STATION 6103?",
    "STATION 6103은 어떤 곳인가요?"
  ],
  "stationInfo": [
    "At STATION 6103, generations learn from each other through mentoring and shared experiences. STATION 6103 activities include creative arts and exploring Seattle together.",
    "STATION 6103에서는 세대를 넘어 서로의 경험을 나누고 멘토링으로 함께 배웁니다. STATION 6103 활동에는 창작 예술과 시애틀 지역 탐방이 있습니다."
  ],
  "giving": [
    "How can I support a program?",
    "사업을 후원하려면 어떻게 하나요?"
  ],
  "givingInfo": [
    "Ask our team for current giving instructions before sending a gift.",
    "후원금을 보내기 전에 담당자에게 현재 이용 가능한 후원 방법을 확인해 주세요."
  ],
  "ask": [
    "Contact Bringup",
    "브링업에 문의하기"
  ],
  "topic": [
    "Topic",
    "문의 분야"
  ],
  "account": [
    "Membership & account help",
    "회원가입 및 계정 문의"
  ],
  "events": [
    "Events & updates",
    "행사 및 소식 문의"
  ],
  "message": [
    "Message",
    "문의 내용"
  ],
  "notice": ["Your message goes to BRINGUP. Do not include passwords, verification codes or payment information.","브링업 담당자에게 전달됩니다. 비밀번호, 인증번호, 결제 정보는 입력하지 마세요."],
  "compose": ["Send message","문의 보내기"],
  "navHome": ["Home", "홈"],
  "navMission": [
    "Our Mission",
    "우리의 미션"
  ],
  "navWork": [
    "Our Work",
    "주요 활동"
  ],
  "navTeam": [
    "Our People",
    "함께하는 사람들"
  ],
  "navJoin": [
    "Get Involved",
    "함께하기"
  ],
  "heroTitle": [
    "Love connects generations.\nService builds hope.",
    "사랑으로 세대를 잇고, 섬김으로 내일을 엽니다."
  ],
  "heroText": [
    "BRINGUP INTERNATIONAL connects generations through learning, mentorship, giving, and service. We create opportunities for the next generation and local communities to learn from each other and grow together.",
    "브링업 인터내셔널은 배움과 멘토링, 나눔과 봉사로 세대를 연결합니다. 다음 세대와 지역사회가 서로 배우고 함께 성장할 기회를 만듭니다."
  ],
  "heroCta": [
    "Explore our work",
    "주요 활동 보기"
  ],
  "heroSecondary": [
    "Get involved",
    "함께하기"
  ],
  "missionTitle": [
    "Our Mission",
    "우리의 미션"
  ],
  "missionText": [
    "We are a community that connects generations through unconditional love, embraces the world through service, and builds a hopeful tomorrow.",
    "조건 없는 사랑으로 세대를 잇고, 섬김으로 세상을 품으며, 소망으로 내일을 세우는 공동체입니다."
  ],
  "workTitle": [
    "Our Work",
    "주요 활동"
  ],
  "exchangeTitle": [
    "Exchange",
    "교류 · Exchange"
  ],
  "exchangeText": [
    "We learn from one another across regions and cultures and build lasting relationships through hands-on experiences and collaboration.",
    "지역과 문화를 넘어 서로 배우고, 현장 체험과 협력을 통해 관계를 이어갑니다."
  ],
  "valuesLabel": [
    "Our values",
    "핵심 가치"
  ],
  "valuesTitle": [
    "What brings us together.",
    "우리를 하나로 잇는 가치"
  ],
  "v1": [
    "Love & Generosity",
    "사랑과 나눔"
  ],
  "v1d": [
    "Care that makes space for others.",
    "서로를 있는 그대로 존중하고 나눕니다."
  ],
  "v2": [
    "Connection Across Generations",
    "세대간 연결"
  ],
  "v2d": [
    "Experience shared. Potential encouraged.",
    "경험을 나누며 다음 세대의 성장을 돕습니다."
  ],
  "v3": [
    "Service & Solidarity",
    "섬김과 연대"
  ],
  "v3d": [
    "Showing up and working alongside one another.",
    "이웃 곁에서 함께 참여하고 힘을 모읍니다."
  ],
  "v4": [
    "Renewal & Hope",
    "회복과 소망"
  ],
  "v4d": [
    "A chance to move forward, together.",
    "함께 다시 시작할 수 있는 내일을 바라봅니다."
  ],
  "letterLabel": [
    "Our People",
    "함께하는 사람들"
  ],
  "letterTitle": [
    "We invite you to join us on this journey",
    "이 여정에 여러분을 초대합니다"
  ],
  "regards": [
    "Warm regards,",
    "따뜻한 마음을 담아,"
  ],
  "sender": [
    "Hyeyoung Lee",
    "이혜영 · Hyeyoung Lee"
  ],
  "joinTitle": [
    "Your time. Your talents.\nA shared tomorrow.",
    "STATION 6103에서\n함께하는 내일을 만듭니다."
  ],
  "volunteer": [
    "Share your time and skills",
    "시간과 재능 나누기"
  ],
  "partner": [
    "Partner & Support",
    "협력과 후원"
  ],
  "volunteerDetail": [
    "At STATION 6103, we share our time and talents to nurture spiritual well-being, make space for creative expression, and help people explore their community and find support.",
    "STATION 6103은 영성을 돌보고, 예술로 마음을 표현하며, 배움의 현장과 지역사회를 만나는 자리입니다. 시간과 재능을 나누며 서로의 성장을 응원합니다."
  ],
  "partnerDetail": [
    "We welcome individuals, groups and institutions who share our vision. Contact us to discuss a partnership.",
    "다음 세대의 성장과 지역사회의 회복에 뜻을 함께하는 개인과 단체, 기관의 협력을 환영합니다. 협력에 관심이 있으시면 문의해 주세요."
  ],
  "footerText": [
    "Connecting generations. Building hope.",
    "세대를 잇고, 소망을 세웁니다."
  ],
  "skip": [
    "Skip to content",
    "본문 바로가기"
  ],
  "basecoHeroAlt": [
    "Performers on an indoor stage in Baseco",
    "바세코 실내 무대의 공연 장면"
  ],
  "reliefTitle": [
    "Relief",
    "구호 · Relief"
  ],
  "reliefText": [
    "We provide meals and practical support to neighbors in need and help people care for one another in their communities.",
    "도움이 필요한 이웃에게 식사와 생활 지원을 제공하고, 지역사회 안에서 서로 돌볼 수 있도록 돕습니다."
  ],
  "developTitle": [
    "Development",
    "개발 · Development"
  ],
  "developText": [
    "Through education, mentoring, and training, we help the next generation discover and develop their strengths.",
    "교육과 멘토링, 훈련을 통해 다음 세대가 자신의 강점을 발견하고 키울 수 있도록 돕습니다."
  ],
  "greeting": [
    "Welcome to Bringup International STATION 6103. I’m glad you’re here.",
    "브링업 인터내셔널 STATION 6103의 여정에 함께해 주시는 여러분, 반갑습니다."
  ],
  "letterCare": [
    "I believe that when someone takes the time to listen and share what they’ve learned, a young person can begin to see possibilities they hadn’t seen before. That’s the kind of relationship we hope to make room for at STATION 6103, through learning, mentorship, and experiences we share across generations and cultures.",
    "누군가 시간을 내어 내 이야기를 들어주고 자신이 배운 것을 나눠줄 때, 한 사람은 미처 보지 못했던 가능성을 발견하기도 합니다. STATION 6103은 배움과 멘토링, 세대와 문화를 넘어 함께하는 경험을 통해 그런 만남이 이어지는 곳이기를 바랍니다."
  ],
  "letterInvitation": [
    "There are many ways to begin. You might share a meal with a neighbor, teach a skill you’ve practiced for years, or make time to listen to a young person. Whatever you bring, I hope we’ll learn from one another and keep showing up for our neighbors and the next generation. Thank you for considering how you might join us.",
    "이웃과 한 끼를 나누는 일, 익숙한 기술을 누군가에게 가르쳐 주는 일, 청년의 이야기를 귀 기울여 듣는 일에서 시작할 수 있습니다. 각자의 자리에서 내어주신 시간과 마음으로 서로에게 배우고, 우리 이웃과 다음 세대 곁에 꾸준히 함께하고 싶습니다. 어떤 마음으로 함께할 수 있을지 생각해 주셔서 고맙습니다."
  ],
  "portraitCaption": [
    "Hyeyoung Lee · BRINGUP INTERNATIONAL STATION 6103",
    "이혜영 · 브링업 인터내셔널 STATION 6103"
  ],
  "portraitAlt": [
    "Hyeyoung Lee",
    "이혜영"
  ],
  "contactTitle": [
    "Contact",
    "연락처"
  ],
  "joinLabel": [
    "Get involved",
    "함께하기"
  ],
  "joinText": [
    "There are many ways to care for the next generation. Explore how you might take part as our programs develop.",
    "다음 세대를 돌보는 방법은 다양합니다. 여러분의 경험과 재능을 나누는 방법을 찾아보세요."
  ],
  "volunteerActivities": [
    [
      "Spiritual support and reflection",
      "영성 지원과 성찰 활동"
    ],
    [
      "Creative arts and art therapy",
      "미술 활동과 미술치료"
    ],
    [
      "Counseling, coaching, and mentoring",
      "상담·코칭·멘토링"
    ],
    [
      "Field trips and Seattle exploration (School on the Way)",
      "현장 체험과 시애틀 탐방 (School on the Way)"
    ],
    [
      "Community mental health support",
      "지역사회 정신건강 지원"
    ]
  ],
  "developCamp": [
    "English camps in Cambodia and the Philippines",
    "영어 캠프 (캄보디아·필리핀)"
  ],
  "exchangePartnership": [
    "Institutional collaboration",
    "기관 간 협력"
  ],
  "exchangePartners": [
    "School and community exchange proposals",
    "학교와 지역 단체의 교류 제안"
  ],
  "exchangeSchool": [
    "School on the Way",
    "School on the Way"
  ],
  "exchangeLocations": [
    "Herrnhut, Germany · Moravian Falls, North Carolina · Seattle area",
    "독일 헤른후트 · 노스캐롤라이나주 모라비안 폴스 · 시애틀 지역"
  ],
  "reliefFeeding": [
    "3 O’Clock Feeding · Meal sharing in the Philippines",
    "3시 식사 나눔 (필리핀)"
  ],
  "reliefHealthcare": [
    "Healthcare support in the Philippines",
    "보건의료 지원 (필리핀)"
  ],
  "reliefMentalHealth": [
    "Community mental health support",
    "지역사회 정신건강 지원"
  ],
  "developHome": [
    "Bringup Home (group home for young adults)",
    "브링업 홈 (청년 그룹홈)"
  ],
  "developEducation": [
    "Education in practical skills, English, and spiritual growth",
    "교육 (실용 기술·영어·영성)"
  ],
  "developTraining": [
    "Equip 7 training",
    "Equip 7 훈련"
  ],
  "developDSquare": [
    "D SQUARE PLUS",
    "D SQUARE PLUS"
  ],
  "contactAddress": [
    "Business address",
    "사업장 주소"
  ],
  "contactPhone": [
    "Phone",
    "전화번호"
  ],
  "contactEmail": [
    "Email",
    "이메일"
  ],
  "stationName": [
    "BRINGUP INTERNATIONAL STATION 6103",
    "브링업 인터내셔널 STATION 6103"
  ]
};
let language = 'en';
let selectedWay = 'volunteer';
try { if (localStorage.getItem('bringup-language') === 'ko') language = 'ko'; } catch {}
const requestedLanguage = new URLSearchParams(location.search).get('lang');
if (['ko','en'].includes(requestedLanguage)) language = requestedLanguage;
function renderParticipation() {
  // Keep the actual destination current for copied links and new tabs.
  const ask = document.querySelector('#inquire');
  if (ask) {
    const dest = new URL(ask.dataset.route || 'members.html#inquiry', location.href);
    dest.searchParams.set('lang', language);
    dest.searchParams.set('topic', selectedWay);
    ask.href = dest.href;
  }
  const index = language === 'ko' ? 1 : 0;
  const detail = document.getElementById('participation-detail');
  if (!detail) return;
  const intro = document.createElement('p');
  intro.textContent = translations[selectedWay + 'Detail'][index];
  detail.replaceChildren(intro);
  if (selectedWay === 'partner') {
    detail.append(document.querySelector('#partner-copy').content.cloneNode(true));
  }
  if (selectedWay === 'volunteer') {
    const list = document.createElement('ul');
    for (const activity of translations.volunteerActivities) {
      const item = document.createElement('li');
      item.textContent = activity[index];
      list.append(item);
    }
    detail.append(list);
  }
  document.querySelectorAll('[data-way]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.way === selectedWay)));
}
function setLanguage(nextLanguage) {
  language = nextLanguage;
  if (!integrated && location.protocol.startsWith('http') && new URLSearchParams(location.search).has('lang')) {
    const current = new URL(location.href);
    current.searchParams.set('lang', language);
    history.replaceState(null, '', current);
  }
  document.querySelectorAll('[data-page]').forEach(link => {
    link.href = link.dataset.page + (language === 'ko' ? '-ko' : '') + '.html' + (link.dataset.fragment || '');
  });
  document.querySelectorAll('a[data-portal][href]').forEach(link => {
    const url = new URL(link.href);
    url.searchParams.set('lang', language);
    link.href = url.href;
  });
  if (integrated) document.cookie = 'bringup_ui=' + language + '; Path=/; Max-Age=31536000; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
  const index = language === 'ko' ? 1 : 0;
  document.documentElement.lang = language;
  document.querySelectorAll('[data-i18n]').forEach(element => { element.textContent = translations[element.dataset.i18n][index]; });
  document.querySelectorAll('[data-language]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.language === language)));
  document.querySelectorAll('[data-alt]').forEach(element => { element.alt = translations[element.dataset.alt][index]; });
  document.title = language === 'ko' ? 'BRINGUP INTERNATIONAL | 세대를 잇고 소망을 세웁니다' : 'BRINGUP INTERNATIONAL | Connecting Generations';
  document.querySelector('meta[name="description"]').content = translations.heroText[index];
  document.querySelector('nav').setAttribute('aria-label', language === 'ko' ? '주 메뉴' : 'Main navigation');
  document.querySelector('.languages').setAttribute('aria-label', language === 'ko' ? '언어 선택' : 'Language');
  const active=document.querySelector('nav [aria-current=page]');
  if(active && active.dataset.i18n!=='navHome') document.title=active.textContent+' | BRINGUP INTERNATIONAL';
  for(const link of document.querySelectorAll('[data-route]')){
    const dest=new URL(link.dataset.route,location.href);
    dest.searchParams.set('lang',language);
    link.href=dest.href;
  }
  renderParticipation();
  refreshCommunity();
  try { localStorage.setItem('bringup-language', language); } catch {}
}
document.querySelectorAll('[data-language]').forEach(button => button.addEventListener('click', () => setLanguage(button.dataset.language)));
document.querySelectorAll('[data-way]').forEach(button => button.addEventListener('click', () => { selectedWay = button.dataset.way; renderParticipation(); }));

translations.navMemberLogin = ['Sign in', '로그인'];
translations.navDashboard = ['My BRINGUP', '마이페이지'];
translations.navStaff = ['Staff portal', '직원 관리실'];
translations.navProfile = ['Profile', '내 정보'];
translations.navLogout = ['Sign out', '로그아웃'];
translations.navMemberSignup = ['Join', '회원가입'];
const portalSetting = document.querySelector('meta[name="bringup-portal"]').content.trim();
const portal = portalSetting && URL.canParse(portalSetting) ? new URL(portalSetting) : null;
const integrated = portal?.origin === location.origin;
if (document.querySelector("#member-actions") && portal && (portal.protocol === 'https:' || (portal.protocol === 'http:' && ['127.0.0.1','localhost'].includes(portal.hostname)))) {
    const actions = document.querySelector('#member-actions');
    const signedIn = document.querySelector('#session-actions');
    if (integrated) {
      language = document.cookie.match(/(?:^|; *)bringup_ui=(ko|en)(?:;|$)/)?.[1] || language;
      window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
    }
    if (signedIn) actions.replaceChildren(signedIn.content.cloneNode(true));
    const account = document.createElement('div');
    account.className = 'account-nav';
    account.append(...Array.from(actions.children, item => item.cloneNode(true)));
    account.querySelector('[data-portal="/profile"]')?.remove();
    actions.querySelector('form')?.remove();
    document.querySelector('#navigation').append(account);
    document.querySelectorAll('[data-portal]').forEach(link => {
      link.href = new URL(link.dataset.portal, portal.origin).href;
      link.hidden = false;
    });
}


const menu = document.querySelector('#menu');
function toggleMenu(open) {
  menu.setAttribute('aria-expanded', String(open));
  menu.textContent = open ? '×' : '☰';
}
menu.onclick = () => toggleMenu(menu.getAttribute('aria-expanded') !== 'true');
document.addEventListener('click', e => {
  if (!menu.contains(e.target)) toggleMenu(false);
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    toggleMenu(false);
    menu.focus();
  }
});
const photo = document.querySelector('.hero-photo img');
const play = document.querySelector('#play');
const programs = ['relief','develop','exchange'];
const storageKey = 'bringup-interests';
const saved = new Set();
let temporary = false;
try {
  const previous = JSON.parse(localStorage.getItem(storageKey));
  if (Array.isArray(previous)) programs.filter(id => previous.includes(id)).forEach(id => saved.add(id));
} catch { temporary = true; }
const t = key => translations[key][language === 'ko' ? 1 : 0];
function toggleSaved(id) {
  if (saved.has(id)) saved.delete(id);
  else saved.add(id);
  try {
    localStorage.setItem(storageKey, JSON.stringify([...saved]));
    temporary = false;
  } catch { temporary = true; }
  refreshCommunity();
}
function refreshCommunity() {
  menu.setAttribute('aria-label', t('menu'));
  if(play) play.textContent = t(photo.src.endsWith('.gif') ? 'stop' : 'play');
  const list = document.querySelector('#saved');
  list?.replaceChildren();
  if(list) document.querySelector('#storage').textContent = t(temporary ? 'temporary' : 'storage');
  for (const id of programs) {
    const button = document.querySelector('[data-save='+id+']');
    if(button) button.setAttribute('aria-pressed', String(saved.has(id)));
    if(button) button.textContent = t(saved.has(id) ? 'saved' : 'save');
    if (!list || !saved.has(id)) continue;
    const row = document.createElement('li');
    const link = document.createElement('a');
    link.href = 'work.html?lang='+language+'#'+id;
    link.textContent = t(id+'Title');
    const remove = document.createElement('button');
    remove.className = 'plain';
    remove.textContent = t('remove');
    remove.setAttribute('aria-label', link.textContent+' · '+remove.textContent);
    remove.onclick = () => {
      toggleSaved(id);
      (list.querySelector('button') || document.querySelector('#browse')).focus();
    };
    row.append(link, remove);
    list.append(row);
  }
  if(list) document.querySelector('#empty').hidden = saved.size > 0;
}
if(play){
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  const auto=()=>{photo.src=motion.matches?'baseco-singing.jpg':'baseco-singing.gif';refreshCommunity()};
  motion.addEventListener('change',auto);
  auto();
}
if(play) play.onclick = () => {
  photo.src = photo.src.endsWith('.gif') ? 'baseco-singing.jpg' : 'baseco-singing.gif';
  refreshCommunity();
};
document.querySelectorAll('[data-save]').forEach(button => {
  button.onclick = () => toggleSaved(button.dataset.save);
});
const topic = document.querySelector('#topic');
const requestedTopic=new URLSearchParams(location.search).get('topic');
if(topic && [...topic.options].some(o=>o.value===requestedTopic)) topic.value=requestedTopic;
if(topic) document.querySelector('#inquiry').onsubmit=async event=>{
  event.preventDefault()
  const form=event.currentTarget, button=form.querySelector('button'), status=form.querySelector('#sent')
  if(button.disabled)return
  const showStatus=key=>{
    status.dataset.i18n=key
    status.textContent=t(key)
  }
  const value=id=>form.querySelector('#'+id).value.trim()
  const fields=()=>({name:value('visitorName'),email:value('email'),message:value('message'),website:value('website'),topic:topic.value})
  const data={...fields(),lang:language}
  for(const [id,key] of [['visitorName','missingInquiryName'],['message','missingInquiryMessage']]){
    const field=form.querySelector('#'+id)
    if(field.value.trim())continue
    showStatus(key)
    field.setAttribute('aria-invalid','true')
    field.setAttribute('aria-describedby','sent')
    field.focus()
    const clear=()=>{
      field.removeAttribute('aria-invalid')
      field.removeAttribute('aria-describedby')
      if(status.dataset.i18n===key){
        delete status.dataset.i18n
        status.textContent=''
      }
      field.removeEventListener('input',clear)
    }
    field.addEventListener('input',clear)
    return
  }
  button.disabled=true
  showStatus('sendingInquiry')
  const controller=new AbortController()
  const timer=setTimeout(()=>controller.abort(),30000)
  try{
    const response=await fetch('/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:controller.signal})
    const receipt=response.status===202?await response.json():null
    if(receipt?.accepted===true){
      const changed=Object.entries(fields()).some(([key,current])=>current!==data[key])
      showStatus(changed?'acceptedEarlierInquiry':'acceptedInquiry')
      if(!changed)form.reset()
      // Optional analytics must never turn an accepted inquiry into a retry.
      if(receipt.created===true){
        try {
          Promise.resolve(window.bringupMetrics?.send?.('generate_lead')).catch(()=>{})
        } catch {}
      }
    }else showStatus(response.status===429?'limitInquiry':response.status===400?'badInquiry':'failedInquiry')
  }catch{showStatus(controller.signal.aborted?'timeoutInquiry':'failedInquiry')}
  finally{clearTimeout(timer);button.disabled=false}
}
setLanguage(language);
const donationDetails=document.querySelector('details#donate')
if(donationDetails)document.querySelectorAll('a[href="#donate"]').forEach(a=>{
  a.addEventListener('click',()=>{donationDetails.open=true})
})

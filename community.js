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
  play.textContent = t(photo.src.endsWith('.gif') ? 'stop' : 'play');
  const list = document.querySelector('#saved');
  list.replaceChildren();
  document.querySelector('#storage').textContent = t(temporary ? 'temporary' : 'storage');
  for (const id of programs) {
    const button = document.querySelector('[data-save='+id+']');
    button.setAttribute('aria-pressed', String(saved.has(id)));
    button.textContent = t(saved.has(id) ? 'saved' : 'save');
    if (!saved.has(id)) continue;
    const row = document.createElement('li');
    const link = document.createElement('a');
    link.href = '#' + id;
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
  document.querySelector('#empty').hidden = saved.size > 0;
}
play.onclick = () => {
  photo.src = photo.src.endsWith('.gif') ? 'baseco-singing.jpg' : 'baseco-singing.gif';
  refreshCommunity();
};
document.querySelectorAll('[data-save]').forEach(button => {
  button.onclick = () => toggleSaved(button.dataset.save);
});
const topic = document.querySelector('#topic');
document.querySelector('#inquire').onclick = () => {
  topic.value = selectedWay;
  topic.focus({preventScroll:true});
};
document.querySelector('#inquiry').onsubmit = event => {
  event.preventDefault();
  const subject = 'BRINGUP · ' + topic.selectedOptions[0].textContent;
  const body = document.querySelector('#message').value.trim();
  const status = document.querySelector('#sent');
  if (!body) {
    status.textContent = t('requiredText');
    document.querySelector('#message').focus();
    return;
  }
  status.textContent = t('draftReady');
  location.href = 'mailto:contact@bringupus.org?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(body);
};
setLanguage(language);
document.querySelectorAll('a[href="#donate"]').forEach(a => a.onclick = () => document.querySelector('#donate').open = true);
if (integrated) {
  translations.compose = ['Send message','문의 보내기'];
  translations.notice = ['Do not include sensitive information.','민감한 정보는 입력하지 마세요.'];
  document.querySelector('#reply').hidden = false;
  const email = document.querySelector('#email');
  email.required = true;
  setLanguage(language);
  document.querySelector('#inquiry').onsubmit = async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button');
    const status = document.querySelector('#sent');
    button.disabled = true;
    status.textContent = '…';
    try {
      const response = await fetch('/contact', {
        method:'POST',
        headers:{'X-CSRFToken':document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] || ''},
        body:new URLSearchParams({topic:topic.value,email:email.value,message:document.querySelector('#message').value})
      });
      if (!response.ok) throw Error();
      status.textContent = (await response.json()).preview ? 'Local preview · 테스트 저장 완료 (미발송)' : 'Sent · 전송 완료';
      form.reset();
    } catch {
      status.textContent = 'Could not send · 전송 실패. contact@bringupus.org';
    } finally { button.disabled = false; }
  };
}

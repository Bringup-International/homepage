// Optional analytics. Keep third-party scripts out of the portal document.
;(() => {
  const id = document.currentScript?.dataset.measurement
  const portal = location.hostname === 'member.bringupus.org'
  if (!/^G-[A-Z0-9]{10}$/.test(id || '') || location.protocol !== 'https:' ||
      !['bringupus.org','www.bringupus.org','member.bringupus.org'].includes(location.host)) return
  const path = location.pathname
  if (portal ? path !== '/' : !/^\/(?:index|about(?:-ko)?|give(?:-ko)?|join|members|mission|privacy(?:-ko)?|programs(?:-ko)?|team|work)?(?:\.html)?$/.test(path)) return
  const cookie = 'bu_metrics_v1'
  const read = () => {
    try {return document.cookie.split('; ').find(v=>v.startsWith(cookie+'='))?.split('=')[1]} catch {return 'no'}
  }
  let frame, eligible = !portal, blocked = false, viewed = false
  const allowed = () => !blocked && eligible && ['yes','ads'].includes(read())
  const ignore = fn => (...args) => {try {return fn(...args)} catch {return false}}
  const stop = () => {frame?.remove(); frame = null}
  const prepare = () => {
    if (frame && frame.dataset.choice!==read()) stop()
    if (!frame && allowed()) {
      frame = document.createElement('iframe')
      frame.dataset.choice=read()
      frame.hidden = true
      frame.title = 'BRINGUP analytics'
      frame.referrerPolicy = 'no-referrer'
      frame.src = '/measurement.html'
      const target=frame
      target.addEventListener('load',()=>{target.dataset.ready='1'},{once:true})
      document.body.append(frame)
    }
  }
  const send = ignore(name => {
    if (!allowed()) {stop(); return}
    const names = portal ? ['sign_up','volunteer_apply','event_register','donation_start'] : ['page_view','generate_lead','portal_entry']
    if (!names.includes(name)) return
    prepare()
    const target = frame
    const post = () => {
      if (frame===target && target.dataset.choice===read() && allowed()) target.contentWindow.postMessage({id,name,path,ads:read()==='ads'},location.origin)
    }
    if (target.dataset.ready) post()
    else target.addEventListener('load',ignore(()=>{target.dataset.ready='1';post()}),{once:true})
  })
  const page = () => {if (!portal && !viewed && allowed()) {viewed=true; send('page_view')}}
  const ko = () => document.documentElement.lang.startsWith('ko')
  const box = document.createElement('section')
  box.style.cssText = 'position:fixed;bottom:10px;left:10px;z-index:1000;max-width:min(385px,92vw);background:#fff;color:#153448;border-radius:14px;box-shadow:0 2px 14px #1233;font:15px/1.5 system-ui;padding:6px'
  const display = open => {
    box.replaceChildren()
    const button=(en,kr,fn)=>{
      const b=document.createElement('button')
      b.type='button';b.textContent=ko()?kr:en
      b.style.cssText='color:#fff;background:#16485a;border:0;border-radius:8px;padding:9px;margin:3px;cursor:pointer;font:inherit'
      b.onclick=ignore(fn);box.append(b)
    }
    if (!open) return button('Analytics settings','분석 설정',()=>display(true))
    const text=document.createElement('p')
    text.style.cssText='margin:6px;color:inherit;font:inherit'
    text.textContent=ko()?'선택 사항입니다. Google Analytics로 방문과 신청 성과를 측정합니다. 광고 측정을 추가하면 광고 클릭과 성과를 연결합니다. 거절해도 모든 기능을 사용할 수 있습니다.':'Optional Google Analytics measures visits and applications. Ad measurement also connects ad clicks to results. All services work if you decline.'
    box.append(text)
    button('Allow analytics','분석 허용',()=>choose('yes'))
    button('Analytics + ad measurement','분석 및 광고 측정',()=>choose('ads'))
    button('Reject','거절',()=>choose('no'))
  }
  function choose(value) {
    blocked=true;stop()
    try {
      document.cookie=cookie+'='+value+'; Max-Age=15552000; Domain=bringupus.org; Path=/; Secure; SameSite=Lax'
      blocked=value==='no'||read()!==value
    } finally {display(false)}
    page()
  }
  window.bringupMetrics={send,member:ignore(ok=>{
    eligible=portal&&ok===true
    if (!eligible) stop()
  })}
  document.body.append(box)
  display(!read())
  new MutationObserver(()=>display(box.querySelector('p')!==null)).observe(document.documentElement,{attributes:true,attributeFilter:['lang']})
  window.addEventListener('focus',()=>{if(!allowed()||frame?.dataset.choice!==read())stop()})
  if (!portal) document.addEventListener('click',ignore(e=>{
    const a=e.target.closest('a[href]')
    if(a&&new URL(a.href).origin==='https://member.bringupus.org')send('portal_entry')
  }))
  page()
})()

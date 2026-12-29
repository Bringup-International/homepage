'use strict'
;(()=>{
// Newest albums first. All strings are [English, Korean]. Only publish approved files.
const albums=[
 {title:["3 o’clock Feeding","오후 3시 급식 나눔"],photos:[
  ['feeding-meal','Volunteers serve lunch to children gathered around a table.','한 테이블에 모인 아이들에게 봉사자들이 식사를 나눠 줍니다.'],
  ['feeding-welcome','Volunteers welcome children at the entrance.','입구에서 아이들을 맞이하는 봉사자들입니다.'],
  ['feeding-line','Children wait together outside the meal program.','급식소 밖에서 함께 차례를 기다리는 아이들입니다.']]},
 {title:['Cambodia English Camp','캄보디아 영어캠프'],photos:[
  ['camp-gathering','A Cambodia Bringup Intercultural gathering.','캄보디아 브링업 문화교류 모임입니다.'],
  ['camp-meeting','Participants gather for a presentation.','참가자들이 한자리에 모여 발표를 듣고 있습니다.'],
  ['camp-poster','August 2022 volunteer poster · Applications closed','2022년 8월 영어캠프 교사 모집 포스터 · 모집 마감']]},
 {title:['EQUIP7 training','EQUIP7 훈련'],video:'event-equip-seven.mp4',
  description:['Training, field visits and internships · Korean captions','공동 훈련부터 현장 방문과 인턴십까지 · 한국어 자막']},
 {title:['Seattle leadership forum · 2017','2017 미주 본부 설립과 리더십 포럼'],photos:[
  ['seattle-forum','Doing Good Better · Seattle, November 28 – December 5, 2017','미국 사업본부 설립 및 리더십 포럼 · 시애틀, 2017년 11월 28일~12월 5일'],
  ['seattle-certificate','Presentation of the certificate at the Seattle forum.','시애틀 리더십 포럼에서 인증서를 전달하는 모습입니다.']]}
]
const byId=id=>document.getElementById(id)
const viewer=byId('viewer')
const local=pair=>pair[document.documentElement.lang==='ko'?1:0]
const photo=file=>'event-'+file+'.jpg'
let active,index
function show(step){
 const items=active.photos
 index=(index+step+items.length)%items.length
 const [file,...caption]=items[index]
 byId('album-title').textContent=local(active.title)
 byId('album-image').src=photo(file)
 byId('album-image').alt=local(caption)
 byId('album-caption').textContent=(index+1)+' / '+items.length+' · '+local(caption)
}
byId('album-close').onclick=()=>viewer.close()
byId('album-prev').onclick=()=>show(-1)
byId('album-next').onclick=()=>show(1)
viewer.onkeydown=e=>{
 if(['ArrowRight','ArrowLeft'].includes(e.key)){
  e.preventDefault()
  show(e.key==='ArrowRight'?1:-1)
 }
}
const cards=albums.map(album=>{
 const card=document.createElement('article')
 const media=document.createElement(album.video?'video':'button')
 if(album.video){
  media.controls=true
  media.playsInline=true
  media.preload='metadata'
  media.src=album.video+'#t=0.5'
 }else{
  const cover=new Image()
  cover.loading='lazy'
  cover.alt=''
  cover.src=photo(album.photos[0][0])
  media.append(cover)
  media.onclick=()=>{active=album;index=0;show(0);viewer.showModal()}
 }
 const heading=document.createElement('h3'),label=document.createElement('p')
 card.append(media,heading,label)
 byId('albums').append(card)
 return ()=>{
  heading.textContent=local(album.title)
  const n=album.photos?.length
  label.textContent=album.video?local(album.description):local(['View '+n+' photos →','사진 '+n+'장 보기 →'])
  media.setAttribute('aria-label',heading.textContent+' · '+label.textContent)
 }
})
function translate(){
 cards.forEach(update=>update())
 for(const [id,en,ko] of [['close','Close','닫기'],['prev','Previous photo','이전 사진'],['next','Next photo','다음 사진']]){
  byId('album-'+id).setAttribute('aria-label',local([en,ko]))
 }
 if(viewer.open)show(0)
}
translate()
new MutationObserver(translate).observe(document.documentElement,{attributes:true,attributeFilter:['lang']})
})()

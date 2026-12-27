import {readFileSync,statSync} from 'node:fs'
import {join} from 'node:path'

const root=process.argv[2]||'.'
const read=file=>readFileSync(join(root,file),'utf8')
const files=new Set(readFileSync(new URL('./public-www.txt',import.meta.url),'utf8').trim().split(/\r?\n/))
const origin='https://www.bringupus.org'
const pages=new Map()
for(const file of files){
  if(!statSync(join(root,file)).isFile())throw Error('Missing asset '+file)
  if(file.endsWith('.html')){
    const html=read(file)
    const ids=new Set(Array.from(html.matchAll(/\sid=["']([^"']+)["']/gi),m=>m[1]))
    pages.set(file,{html,ids})
  }
}
let count=0
const errors=[]
function check(file,value){
  const url=new URL(value.replaceAll('&amp;','&'),origin+'/'+file)
  if(url.origin!==origin&&url.origin!=='https://bringupus.org')return
  const target=decodeURIComponent(url.pathname.slice(1))||'index.html'
  count++
  if(!files.has(target))errors.push(file+' missing file '+target)
  else if(url.hash&&pages.has(target)&&!pages.get(target).ids.has(decodeURIComponent(url.hash.slice(1))))
    errors.push(file+' missing anchor '+target+url.hash)
}
for(const [file,{html}] of pages){
  for(const m of html.matchAll(/\s(?:href|src|poster|data-route)=["']([^"']+)["']/gi))check(file,m[1])
}
for(const file of files){
  if(/\.(css|html)$/.test(file)){
    for(const m of read(file).matchAll(/url\(\s*["']?([^"')\s]+)["']?\s*\)/gi))check(file,m[1])
  }
}
for(const m of read('sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g))check('sitemap.xml',m[1])
console.log(pages.size+' pages, '+count+' local references, '+errors.length+' errors')
if(errors.length){console.error([...new Set(errors)].join('\n'));process.exitCode=1}

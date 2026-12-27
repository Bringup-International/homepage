import {readFileSync,statSync} from 'node:fs'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const root=process.argv[2]||'.'
const read=file=>readFileSync(join(root,file),'utf8')
const files=new Set(readFileSync(new URL('./public-www.txt',import.meta.url),'utf8').trim().split(/\r?\n/))
const origin='https://www.bringupus.org'
export function inspectLinks(files,load){
  const pages=new Map()
  for(const file of files){
    if(file.endsWith('.html')){
      const html=load(file)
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
    for(const [, ,list] of html.matchAll(/\s(?:image)?srcset\s*=\s*(["'])([\s\S]*?)\1/gi)){
      // URLs can contain commas (including data URLs). Skip descriptors only after whitespace.
      let rest=list.trim()
      while(rest){
        const token=rest.match(/^\S+/)[0]
        const url=token.replace(/,+$/,'')
        if(url)check(file,url)
        rest=rest.slice(token.length)
        if(token===url)rest=rest.replace(/^[^,]*(?:,|$)/,'')
        rest=rest.trimStart()
      }
    }
    for(const [tag] of html.matchAll(/<meta\b[^>]*>/gi)){
      if(!/\s(?:property|name)\s*=\s*["'](?:og:image(?::(?:url|secure_url))?|twitter:image(?::src)?)["']/i.test(tag))continue
      const image=tag.match(/\scontent\s*=\s*(["'])(.*?)\1/i)?.[2].trim()
      if(image)check(file,image)
      else errors.push(file+' missing preview image URL')
    }
    for(const m of html.matchAll(/\s(?:href|src|poster|data-route)=["']([^"']+)["']/gi))check(file,m[1])
  }
  for(const file of files){
    if(/\.(css|html)$/.test(file)){
      for(const m of load(file).matchAll(/url\(\s*["']?([^"')\s]+)["']?\s*\)/gi))check(file,m[1])
    }
  }
  for(const m of load('sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g))check('sitemap.xml',m[1])
  return {pages,count,errors}
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  for(const file of files)if(!statSync(join(root,file)).isFile())throw Error('Missing asset '+file)
  const {pages,count,errors}=inspectLinks(files,read)
  console.log(pages.size+' pages, '+count+' local references, '+errors.length+' errors')
  if(errors.length){console.error([...new Set(errors)].join('\n'));process.exitCode=1}
}

import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const read=name=>readFileSync(new URL(name,import.meta.url),'utf8')
const files=read('public-www.txt').trim().split(/\r?\n/)
const pages=files.filter(f=>f.endsWith('.html'))
const broken=[]
let checked=0
for(const page of pages){
 for(const [,link] of read(page).matchAll(/\s(?:href|src)="([^"]+)"/gi)){
  const url=new URL(link,'https://www.bringupus.org/'+page)
  if(url.origin!=='https://www.bringupus.org')continue
  const target=url.pathname.slice(1)||'index.html'
  checked++
  if(!files.includes(target)||url.hash&&!read(target).includes('id="'+url.hash.slice(1)+'"'))broken.push(page+' -> '+link)
 }
}
console.log({pages:pages.length,checked,broken:broken.length})
assert.deepEqual(broken,[])

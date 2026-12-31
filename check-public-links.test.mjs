import {test} from 'node:test'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {inspectLinks,donationErrors} from './check-public-links.mjs'

test('contact form and bilingual disclosures cover the same inquiry fields',()=>{
  const read=name=>readFileSync(new URL(name,import.meta.url),'utf8')
  const page=read('members.html')
  const form=page.match(/<form\b[^>]*id="inquiry"[^>]*>[\s\S]*?<\/form>/)?.[0] ?? ''
  assert.match(form,/^<form\b[^>]*method="post"/i)
  assert.match(form,/^<form\b[^>]*action="\/contact"/)
  assert.match(page,/data-page="privacy"[^>]*href="privacy\.html"/)
  const fields=[...form.matchAll(/<(?:input|select|textarea)\b([^>]*)>/gi)]
    .filter(([,attrs])=>! /\bhidden\b/i.test(attrs))
    .map(([,attrs])=>attrs.match(/\bid="([^"]+)"/)?.[1])
  assert.deepEqual(fields.sort(),['email','message','topic','visitorName'])
  for(const [file,terms] of [
    ['privacy.html',['name','email','topic','language','message','hashes','separately']],
    ['privacy-ko.html',['이름','이메일','주제','언어','내용','해시값','별도로']]
  ]){
    const paragraph=read(file).split('</p>').find(p=>p.includes('Firebase')) ?? ''
    for(const term of terms) assert.ok(paragraph.includes(term),file+' missing '+term)
  }
})

const inspect=(html,css='',map='')=>{
  const files={'index.html':html,'members.html':'<form id="inquiry"></form>','brand.css':css,'sitemap.xml':map}
  return inspectLinks(new Set(Object.keys(files)),name=>files[name]).errors
}
test('checks responsive and preload candidates without splitting URL commas',()=>{
  assert.deepEqual(inspect(
    '<source srcset="data:image/png;base64,AAAA 1x, /wide.jpg 2x">'+
    "<img srcset='small.jpg, crop,large.jpg 800w'>"+
    '<link imagesrcset="https://example.org/img.png 1x, retina.png 2x">'
  ),['wide.jpg','small.jpg','crop,large.jpg','retina.png'].map(name=>'index.html missing file '+name))
})
test('validates social preview images in either attribute order',()=>{
  assert.deepEqual(inspect(
    '<meta content="https://www.bringupus.org/lost.jpg" property="og:image">'+
    "<meta name='twitter:image' content='/missing.png?v=2'>"+
    '<meta property="og:image:secure_url" content=" ">'+
    '<meta property="og:image:width" content="1200">'+
    '<meta property="og:image" content="https://example.org/external.jpg">'
  ),['index.html missing file lost.jpg','index.html missing file missing.png','index.html missing preview image URL'])
})
test('accepts local routes with language and fragment',()=>{
  assert.deepEqual(inspect('<a href="members.html?lang=ko#inquiry">'),[])
})
test('reports missing local pages, fragments and resources',()=>{
  const errors=inspect('<img src="bad.jpg"><a data-route="members.html#absent">',
    'body{background:url(/missing.png)}','<loc>https://bringupus.org/old.html</loc>')
  assert.deepEqual(errors,['index.html missing file bad.jpg','index.html missing anchor members.html#absent',
    'brand.css missing file missing.png','sitemap.xml missing file old.html'])
})

import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'

test('WEB-P0 CLI exits nonzero on a missing local asset',()=>{
  const cwd=fileURLToPath(new URL('.',import.meta.url))
  const run=args=>spawnSync(process.execPath,[...args,'check-public-links.mjs'],{cwd,encoding:'utf8'})
  const clean=run([])
  assert.equal(clean.status,0,clean.stderr)
  assert.match(clean.stdout,/0 errors/)
  const fixture=`
    import fs from 'node:fs'
    import {syncBuiltinESMExports} from 'node:module'
    const read=fs.readFileSync
    fs.readFileSync=(path,...args)=>path==='index.html'?'<img src="missing-test-image.jpg">':read(path,...args)
    syncBuiltinESMExports()
  `
  const broken=run(['--import','data:text/javascript,'+encodeURIComponent(fixture)])
  assert.equal(broken.status,1)
  assert.match(broken.stderr,/index.html missing file missing-test-image.jpg/)
})

test('FIN-05 donation buttons retain the portal origin, language and donation anchor',()=>{
  const read=file=>readFileSync(new URL(file,import.meta.url),'utf8')
  for(const file of ['give.html','give-ko.html','index.html']){
    const html=read(file)
    assert.deepEqual(donationErrors(file,html),[])
    for(const bad of [html.replaceAll('member.bringupus.org','example.test'),
      html.replaceAll('#donate','#signup'),html.replaceAll('?lang=','?locale=')])
      assert.ok(donationErrors(file,bad).length)
  }
  assert.ok(donationErrors('index.html',read('index.html').replaceAll('data-portal=','data-other=')).length)
  assert.ok(donationErrors('give-ko.html',read('give-ko.html').replaceAll('class="cta"','')).length)
})

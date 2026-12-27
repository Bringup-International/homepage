import {test} from 'node:test'
import assert from 'node:assert/strict'
import {inspectLinks} from './check-public-links.mjs'

const inspect=(html,css='',map='')=>{
  const files={'index.html':html,'members.html':'<form id="inquiry"></form>','brand.css':css,'sitemap.xml':map}
  return inspectLinks(new Set(Object.keys(files)),name=>files[name]).errors
}
test('accepts local routes with language and fragment',()=>{
  assert.deepEqual(inspect('<a href="members.html?lang=ko#inquiry">'),[])
})
test('reports missing local pages, fragments and resources',()=>{
  const errors=inspect('<img src="bad.jpg"><a data-route="members.html#absent">',
    'body{background:url(/missing.png)}','<loc>https://bringupus.org/old.html</loc>')
  assert.deepEqual(errors,['index.html missing file bad.jpg','index.html missing anchor members.html#absent',
    'brand.css missing file missing.png','sitemap.xml missing file old.html'])
})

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

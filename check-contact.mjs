import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import assert from 'node:assert/strict'
const js=readFileSync(new URL('community.js',import.meta.url),'utf8')
const html=readFileSync(new URL('members.html',import.meta.url),'utf8')
assert.ok(html.includes('id="copy-contact"') && html.includes('id="contact-address"'))
assert.ok(!js.includes("fetch('/contact'"))
for(const fail of [false,true]){
 const nodes={'#contact-address':{textContent:'contact@bringupus.org'},'#copy-contact':{},'#sent':{}}
 const copied=[]
 const context={document:{querySelector:id=>nodes[id]},navigator:{clipboard:{writeText:async value=>{
   if(fail)throw Error('denied')
   copied.push(value)
 }}},t:key=>key}
 runInNewContext(js.slice(js.indexOf('const copyContact ='),js.indexOf('const requestedTopic=')),context)
 await nodes['#copy-contact'].onclick()
 assert.deepEqual(copied,fail?[]:['contact@bringupus.org'])
 assert.equal(nodes['#sent'].textContent,fail?'copyManually':'addressCopied')
}
console.log('PASS contact address copy and clipboard denial')

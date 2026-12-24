import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
const source=readFileSync(new URL('community.js',import.meta.url),'utf8')
let expanded='false', focused=false
const events={},link={},outside={}
const menu={contains:t=>t===menu,focus:()=>{focused=true},getAttribute:()=>expanded,
 setAttribute:(name,value)=>{assert.equal(name,'aria-expanded');expanded=value}}
const nav={contains:t=>t===link}
const document={querySelector:id=>({'#menu':menu,'#navigation':nav})[id],
 addEventListener:(type,fn)=>{events[type]=fn}}
runInNewContext(source.slice(source.indexOf('const menu ='),source.indexOf('const photo =')), {document})
menu.onclick()
for(const target of [menu,link])events.focusin?.({target})
assert.equal(expanded,'true')
events.focusin?.({target:outside})
assert.equal(expanded,'false','Leaving navigation should dismiss the menu')
assert.equal(focused,false)
menu.onclick()
events.keydown({key:'Escape'})
assert.equal(expanded,'false')
assert.equal(focused,true)
menu.onclick()
events.click({target:outside})
assert.equal(expanded,'false')
console.log('PASS menu keyboard focus, Escape and outside click')

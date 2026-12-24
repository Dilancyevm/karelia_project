// Проверка JS-логики в Node.js с минимальными заглушками DOM/canvas.
// Не заменяет полноценную проверку графического браузера.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../results/map.html'),'utf8');
const data=html.match(/<script id="data" type="application\/json">(.*?)<\/script>/s)[1];
const script=html.match(/<script>(.*?)<\/script>/s)[1];
const empty=()=>{};
const ctx=new Proxy({}, {get:(t,k)=>t[k]||empty,set:(t,k,v)=>(t[k]=v,true)});
const nodes={};
const doc={getElementById(id){return nodes[id]??=( {value:'',textContent:id==='data'?data:'',replaceChildren(){this.value=''},add(){},append(){},addEventListener(e,fn){this[e]=fn},getBoundingClientRect(){return {width:900,height:700}},getContext(){return ctx}} )},createTextNode(x){return x},createElement(){return {textContent:'',style:{},append(){}}}};
const context={document:doc,window:{addEventListener(){}},devicePixelRatio:1,Path2D:class{moveTo(){}lineTo(){}closePath(){}},Option:class{},console};
vm.createContext(context);vm.runInContext(script,context);
assert.equal(nodes.count.textContent,'Записей на карте: 8578');
nodes.domain.value='Услуги'; nodes.domain.change();
assert.equal(nodes.count.textContent,'Записей на карте: 2133');
nodes.district.value='Петрозаводский';nodes.district.input();
assert.equal(nodes.count.textContent,'Записей на карте: 702');
nodes.plus.onclick();nodes.reset.onclick();
assert.equal(nodes.count.textContent,'Записей на карте: 8578');
console.log('PASS: JS execution (mock DOM/canvas), filters 8578 → 2133 → 702, zoom/reset.');

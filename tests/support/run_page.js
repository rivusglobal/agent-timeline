// Runs a built page's script against a stub DOM and prints the headline saving it computes.
const fs=require('fs');const html=fs.readFileSync(process.argv[2],'utf8');
const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);const js=scripts.sort((a,b)=>b.length-a.length)[0];
const els={};
const mkEl=id=>{const store={id,style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},children:[],textContent:'',innerHTML:'',hidden:false};
 const p=new Proxy(store,{get(t,k){if(k in t)return t[k];if(k==='getBoundingClientRect')return()=>({width:800,height:300,left:0,top:0});if(k==='querySelector')return()=>mkEl('q');if(k==='querySelectorAll')return()=>[mkEl('q'),mkEl('q')];if(k==='childElementCount')return 0;return(...a)=>p},set(t,k,v){t[k]=v;return true}});return p};
const doc=new Proxy({},{get(t,k){if(k==='getElementById')return id=>els[id]||(els[id]=mkEl(id));if(k==='createElement'||k==='createElementNS')return()=>mkEl('n');if(k==='documentElement')return mkEl('html');if(k==='body')return mkEl('body');return(...a)=>mkEl('x')},set(){return true}});
global.document=doc;global.window={addEventListener(){},matchMedia:()=>({matches:false,addEventListener(){}}),innerWidth:1000,getComputedStyle:()=>({getPropertyValue:()=>'#000'})};global.getComputedStyle=window.getComputedStyle;global.localStorage={getItem(){return null},setItem(){}};global.ResizeObserver=class{observe(){}};global.requestAnimationFrame=f=>0;global.navigator={};global.Node=class{};
try{new Function(js)()}catch(e){console.log('ERR '+e.message)}
console.log(JSON.stringify({big:els.savebig&&els.savebig.textContent,sub:els.savesub&&els.savesub.textContent.slice(0,40)}));

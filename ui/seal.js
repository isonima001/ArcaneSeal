(function () {
"use strict";
const $ = id => document.getElementById(id);
const make = (tag, css, text) => {
  const e=document.createElement(tag);
  if (css) e.className=css;
  if (text!==undefined) e.textContent=text;
  return e;
};
function icon(name) {
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  const use=document.createElementNS(svg.namespaceURI,"use");
  use.setAttributeNS("http://www.w3.org/1999/xlink","xlink:href","#"+name);
  svg.appendChild(use); return svg;
}
const slots=["头部","头发","躯干","双手","前臂","项链","戒指","双脚","小腿","盾牌","尾部","长发","头环","耳部"];
function parts(mask) {
  const names=[];
  for (let i=0;i<32;i++) if (mask & (1<<i)) names.push(slots[i] || "槽位 "+(i+30));
  return names.join(" · ");
}
function group(m) {
  if (m&4) return "躯干";
  if (m&(3|2048|4096)) return "头部";
  if (m&24) return "手部";
  if (m&384) return "足部";
  if (m&512) return "盾牌";
  if (m&(32|64|8192)) return "首饰";
  return "其他";
}
const glyph=m=>({"头部":"helm","手部":"hand","足部":"boot","躯干":"plate","盾牌":"shield"}[group(m)] || "jewel");
let state=null, mode=0, step=0, category="全部", picks=[], locked=false;
const headings=["选择原装备","选择外观","选择灵魂石","已有封印"];
const stages=["提供属性的原装备","封存的外观","消耗的灵魂石"];
const gems=["普通","大型","特大"];
function say(s,warn) {
  $("message").textContent=s; $("message").title=s;
  $("message").className=warn?"warn":"";
}
function send(op) {
  if (!state || (locked && op!==0)) return;
  const data={op:op,rev:state.revision};
  if (op===1) { data.a=picks[0].id;data.b=picks[1].id;data.g=picks[2].id; }
  if (op===2) data.slot=picks[3].slot;
  if (op!==4) locked=true;
  try { window.aslAction(JSON.stringify(data)); }
  catch (_) { locked=false; say("未连接游戏，请检查界面插件。",true); }
}
function go(n) {
  step=n; category="全部"; $("query").value=""; $("list").scrollTop=0;
  render();
}
function switchMode(m) {
  if (locked) return;
  mode=m; picks=[]; say(""); go(m?3:0);
}
function explain(item) {
  if (step===3) return item.stored?"":"封存的装备缺失，检查原插件";
  if (step===2) return item.fuel?"":"仅限预装满的普通、大型或特大灵魂石";
  if (item.sealed) return "已封印，请先解封";
  if (item.locked) return "任务物品或无法单独标记的堆叠";
  if (!item.model) return "当前角色没有可用外观模型";
  if (step===0) {
    if (!item.source) return "这件装备无法单独标记";
    if (item.level>state.skill) return "附魔等级不足，需要 "+item.level+" 级";
  } else {
    if (picks[0] && item.base===picks[0].base) return "原装备与外观不能是同款";
    if (item.total!==1) return "同款外观只能携带一件";
    if (item.worn) return "穿戴中的外观不能封存";
    if (!item.style) return "这件装备不可封存";
  }
  return "";
}
function select(item) {
  if (locked) return;
  const why=explain(item);
  if (why) { say(why,true);return; }
  say("");
  if (step===0 && picks[1] && (picks[1].mask!==item.mask || picks[1].base===item.base)) picks[1]=null;
  picks[step]=item;
  if (!mode && !picks[0]) go(0);
  else if (!mode && !picks[1]) go(1);
  else if (!mode && !picks[2]) go(2);
  else render();
}
function drawList() {
  const list=$("list"), text=$("query").value.toLowerCase().trim();
  $("clear").hidden=!text;
  const scroll=list.scrollTop;
  list.textContent="";
  let items=(step===3 ? state.seals : state.items).filter(i=>{
    if (step===2 && i.kind!=="灵魂石") return false;
    if (step<2 && i.kind==="灵魂石") return false;
    if (step===1 && picks[0] && i.mask!==picks[0].mask) return false;
    if (category!=="全部" && group(i.mask)!==category) return false;
    return (i.name+" "+(step===3?i.style:"")+" "+parts(i.mask)+" "+(i.kind||"")).toLowerCase().indexOf(text)>=0;
  });
  if (step!==3) items.sort((a,b)=>{
    const delta=Number(!!explain(a))-Number(!!explain(b));
    if (delta) return delta;
    if (step===2) return a.base-b.base;
    return Number(b.worn)-Number(a.worn) || (a.mask-b.mask) || a.name.localeCompare(b.name);
  });
  $("total").textContent=items.length+" 项";
  if (!items.length) {
    list.appendChild(make("div","empty",text || category!=="全部"?"没有匹配的物品":step===3?"还没有封印的装备":step===2?"背包中没有灵魂石":step===1?"背包里没有占用相同槽位的外观":"背包里没有可选的护甲、服装或饰品"));
  }
  const frag=document.createDocumentFragment();
  items.forEach(i=>{
    const why=explain(i);
    const btn=make("button","row"+(why?" off":i.worn?" equipped":"")+(picks[step]===i?" on":""));
    btn.appendChild(icon(step===2?"gem":glyph(i.mask)));
    const name=make("span","name");
    const title=step===3?i.tag+(i.style||"外观缺失"):i.name+(i.n>1 && step!==2?" × "+i.n:"");
    name.appendChild(make("b","",title));
    let desc=why;
    if (!desc && step===3) desc=(i.worn?"穿戴中 · ":i.found?"":"原装备不在背包 · ")+i.name;
    if (!desc && step===2) desc="已充满 · 封印消耗一颗";
    if (!desc && step<2) desc=(i.worn?"穿戴中 · ":"")+parts(i.mask)+" · "+i.kind+(i.level===80?" · 神器":i.level===50?" · 附魔":"");
    name.appendChild(make("small","",desc));
    btn.appendChild(name); btn.title=title+"  "+desc;
    if (step<=1) {
      btn.appendChild(make("span","num",String(step===0?Math.round(i.armor):Math.round(i.weight*10)/10)));
      if (step===0) btn.appendChild(make("span","num",String(i.level)));
    } else btn.appendChild(make("span","num",step===2?"× "+i.n:group(i.mask)));
    btn.onclick=()=>select(i);
    frag.appendChild(btn);
  });
  list.appendChild(frag); list.scrollTop=scroll;
}
function choice(n,title,text,art) {
  const b=make("button","choice"+(n===step?" on":""));
  b.appendChild(icon(art)); const span=make("span");
  span.appendChild(make("small","",title));
  span.appendChild(make("strong","",text)); b.title=text;
  b.appendChild(span);
  if (n>=0) {
    b.appendChild(make("i","",n===step?"◇":"›"));
    b.onclick=()=>{ if (!locked) {say("");go(n);} };
  } else b.disabled=true;
  $("choices").appendChild(b);
}
function render() {
  $("bind").className=mode?"":"on"; $("release").className=mode?"on":"";
  $("heading").textContent=headings[step];
  $("filters").textContent="";
  if (step===2 || (step===1 && picks[0])) {
    $("filters").appendChild(make("span","",step===2?gems.join(" / ")+" · 仅限预装满的灵魂石":"部位匹配  ·  "+parts(picks[0].mask)));
  } else {
    ["全部","头部","躯干","手部","足部","盾牌","首饰","其他"].forEach(c=>{
      const b=make("button",category===c?"on":"",c);
      b.onclick=()=>{category=c;$("list").scrollTop=0;render();};$("filters").appendChild(b);
    });
  }
  $("columns").textContent="";
  [["装备名称","基础护甲","附魔要求"],["外观名称","重量"],["灵魂石","持有"],["外观与原装备","部位"]][step].forEach(s=>$("columns").appendChild(make("span","",s)));
  drawList();
  const a=picks[0],b=picks[1],g=picks[2],s=picks[3], note=$("note"),confirm=$("confirm");
  $("choices").textContent=""; note.textContent="";
  if (mode) {
    choice(3,"所选封印",s?s.tag+group(s.mask):"从左侧选择封印","shield");
    choice(-1,"恢复原装备",s?s.name:"等待选择",s?glyph(s.mask):"plate");
    choice(-1,"取回外观",s?s.style:"等待选择","dress");
    note.appendChild(make("b",s&&!s.found?"warn":"",s&&!s.found?"原装备不在背包，名称无法恢复":"取回封存的装备"));
    note.appendChild(make("span","","解封不消耗材料，已使用的灵魂石不会返还。"));
    confirm.textContent=s&&!s.found?"仅取回外观":"解除封印";
    confirm.disabled=!(s && s.stored);
  } else {
    for(let n=0;n<3;n++) choice(n,["壹","贰","叁"][n]+"  ·  "+stages[n],picks[n]?picks[n].name:headings[n],[a?glyph(a.mask):"plate","dress","gem"][n]);
    const full=state.seals.length>=12;
    const mismatch=a && b && (a.mask!==b.mask || a.base===b.base);
    note.appendChild(make("b",full||mismatch?"warn":"",full?"封印已满，请先解封":mismatch?"请重新选择匹配的外观":a?"附魔要求 "+a.level+" 级  ·  "+parts(a.mask):"仅改变所选原装备的外观"));
    note.appendChild(make("span","",g?"保留原有属性与附魔，消耗一颗所选灵魂石。":"保留原有属性与附魔，封存的外观可随时取回。"));
    confirm.textContent="确认封印"; confirm.disabled=!(a && b && g) || full || !!mismatch;
  }
}
window.aslReceive=function(payload) {
  state=typeof payload==="string"?JSON.parse(payload):payload;
  locked=false;
  if (state.fresh) mode=0;
  picks=[];
  $("panel").hidden=false;
  $("level").textContent=state.skill;
  $("count").textContent=state.seals.length;
  say(state.message || "选择背包中的物品，无需换装。",state.message && !state.success);
  go(mode?3:0);
  if (state.fresh) send(4);
};
$("bind").onclick=()=>switchMode(0);
$("release").onclick=()=>switchMode(1);
$("exit").onclick=()=>send(0);
$("reload").onclick=()=>send(3);
$("query").oninput=()=>{$("list").scrollTop=0;drawList();};
$("clear").onclick=()=>{$("query").value="";drawList();};
$("confirm").onclick=()=>{if (!$("confirm").disabled && !locked) {send(mode?2:1);$("confirm").disabled=true;}};
window.addEventListener("keydown",function(e) {
  if (e.repeat) return;
  if (e.key==="Escape" || e.keyCode===27 || (e.shiftKey && e.key==="F7")) {e.preventDefault();send(0);}
});
})();

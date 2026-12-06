/* Interactive appearance preview. All choices remain local to this browser. */
let activeRole='page', activeStop=0, hue=0, saturation=0, brightness=1;
const wheel=$('hue-wheel'), ctx=wheel.getContext('2d'), satBox=$('sat-box');
const roleName=Object.fromEntries(colors.map(([key,name])=>[key,name]));
const fillFor=role=>prefs.fills[role]||{mode:'solid',stops:[prefs.colors[role],prefs.colors[role]],angle:135};
function hsvToHex(h,s,v){
  const f=n=>{const k=(n+h/60)%6;return Math.round((v-v*s*Math.max(Math.min(k,4-k,1),0))*255)};
  return '#'+[f(5),f(3),f(1)].map(x=>x.toString(16).padStart(2,'0')).join('');
}
function hexToHsv(hex){
  const [r,g,b]=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
  const max=Math.max(r,g,b),min=Math.min(r,g,b),diff=max-min;
  let h=0;if(diff){if(max===r)h=((g-b)/diff)%6;else if(max===g)h=(b-r)/diff+2;else h=(r-g)/diff+4;h=(h*60+360)%360}
  return [h,max?diff/max:0,max];
}
function drawWheel(){
  const mid=125;ctx.clearRect(0,0,250,250);ctx.lineWidth=22;
  for(let degree=0;degree<360;degree++){
    ctx.beginPath();ctx.strokeStyle=`hsl(${degree} 100% 50%)`;
    ctx.arc(mid,mid,105,(degree-1)*Math.PI/180,degree*Math.PI/180+0.012);ctx.stroke();
  }
  const angle=hue*Math.PI/180;
  ctx.beginPath();ctx.fillStyle='#fff';ctx.arc(mid+105*Math.cos(angle),mid+105*Math.sin(angle),8,0,Math.PI*2);ctx.fill();
  ctx.strokeStyle='#12131b';ctx.lineWidth=2;ctx.stroke();
}
function updateWheel(){
  const color=fillFor(activeRole).stops[activeStop]||prefs.colors[activeRole];
  [hue,saturation,brightness]=hexToHsv(color);
  $('studio-hex').value=color;
  satBox.style.background=`linear-gradient(to top,#000,transparent),linear-gradient(to right,#fff,hsl(${hue} 100% 50%))`;
  $('sat-cursor').style.left=`${saturation*100}%`;$('sat-cursor').style.top=`${(1-brightness)*100}%`;
  $('fill-sample').style.background=prefs.fills[activeRole]?.mode!=='solid'&&prefs.fills[activeRole]?`var(--fill-${activeRole})`:color;
  drawWheel();
}
function selectRole(role){
  if(!roleName[role])return;
  activeRole=role;activeStop=0;
  document.querySelectorAll('[data-color]').forEach(el=>el.classList.toggle('editing-color',el.dataset.color===role));
  $('active-color-label').textContent=roleName[role];
  for(const option of $('fill-mode').options)option.disabled=option.value!=='solid'&&!gradientRoles.has(role);
  $('fill-mode').value=fillFor(role).mode;
  $('fill-stop').value='0';$('stop-label').classList.toggle('hidden',$('fill-mode').value==='solid');
  $('angle-label').classList.toggle('hidden',$('fill-mode').value!=='linear');
  $('fill-angle').value=fillFor(role).angle;$('angle-value').textContent=fillFor(role).angle+'°';
  $('color-popover').classList.remove('hidden');updateWheel();
}
function setWheelColor(hex){
  if(!/^#[0-9a-f]{6}$/i.test(hex))return;
  const fill={...fillFor(activeRole),stops:[...fillFor(activeRole).stops]};
  fill.stops[activeStop]=hex.toLowerCase();
  if(fill.mode==='solid')fill.stops=[hex.toLowerCase(),hex.toLowerCase()];
  prefs.fills[activeRole]=fill;prefs.colors[activeRole]=fill.stops[0];prefs.theme='custom';
  persist();applyPrefs();updateWheel();
}
function changeWheelPosition(event){
  const bounds=wheel.getBoundingClientRect(),x=(event.clientX-bounds.left)*250/bounds.width-125,y=(event.clientY-bounds.top)*250/bounds.height-125;
  const distance=Math.hypot(x,y);if(distance<65||distance>125)return;
  hue=(Math.atan2(y,x)*180/Math.PI+360)%360;setWheelColor(hsvToHex(hue,saturation,brightness));
}
wheel.addEventListener('pointerdown',event=>{wheel.setPointerCapture(event.pointerId);changeWheelPosition(event)});
wheel.addEventListener('pointermove',event=>{if(event.buttons)changeWheelPosition(event)});
function changeSaturation(event){
  const rect=satBox.getBoundingClientRect();
  saturation=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width));
  brightness=1-Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height));
  setWheelColor(hsvToHex(hue,saturation,brightness));
}
satBox.addEventListener('pointerdown',event=>{satBox.setPointerCapture(event.pointerId);changeSaturation(event)});
satBox.addEventListener('pointermove',event=>{if(event.buttons)changeSaturation(event)});
$('theme-preview').addEventListener('click',event=>{const target=event.target.closest('[data-color]');if(target)selectRole(target.dataset.color)});
$('close-color').onclick=()=>{$('color-popover').classList.add('hidden');document.querySelectorAll('.editing-color').forEach(el=>el.classList.remove('editing-color'))};
$('fill-mode').onchange=event=>{
  if(!gradientRoles.has(activeRole)&&event.target.value!=='solid')return;
  prefs.fills[activeRole]={...fillFor(activeRole),mode:event.target.value};persist();applyPrefs();
  $('stop-label').classList.toggle('hidden',event.target.value==='solid');
  $('angle-label').classList.toggle('hidden',event.target.value!=='linear');updateWheel();
};
$('fill-stop').onchange=event=>{activeStop=Number(event.target.value);updateWheel()};
$('fill-angle').oninput=event=>{prefs.fills[activeRole]={...fillFor(activeRole),angle:Number(event.target.value)};$('angle-value').textContent=event.target.value+'°';persist();applyPrefs();updateWheel()};
$('studio-hex').oninput=event=>{if(/^#[0-9a-f]{6}$/i.test(event.target.value))setWheelColor(event.target.value)};
$('studio-hex').onblur=updateWheel;
$('reset-colors').onclick=()=>{prefs.theme='night';prefs.baseTheme='night';prefs.colors=presetPalette('night','rose');prefs.fills={};persist();applyPrefs();updateWheel()};
const partList=document.createElement('div');partList.className='preview-parts';
const partTitle=document.createElement('span');partTitle.textContent='MORE ELEMENTS';partList.append(partTitle);
for(const [key,label] of colors){const item=document.createElement('button');item.type='button';item.dataset.color=key;item.textContent=label;partList.append(item)}
$('theme-preview').append(partList);

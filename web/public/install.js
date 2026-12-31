(()=>{
 const banner=document.getElementById('install-banner');
 const action=document.getElementById('install-action');
 const already=document.getElementById('install-already');
 const dismiss=document.getElementById('install-dismiss');
 const help=document.getElementById('install-help');
 const reopen=document.getElementById('install-reopen');
 const ios=/iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
 const mobile=ios||navigator.userAgentData?.mobile===true||/Android|Mobile/i.test(navigator.userAgent);
 const display=window.matchMedia('(display-mode: standalone)');
 const installed=()=>display.matches||navigator.standalone===true||window.matchMedia('(display-mode: fullscreen)').matches||window.matchMedia('(display-mode: minimal-ui)').matches;
 const installedKey='ktp.install.completed.v1';
 const read=()=>{try{return localStorage.getItem(installedKey)==='1'}catch{return false}};
 const remember=()=>{try{localStorage.setItem(installedKey,'1')}catch{}};
 const forget=()=>{try{localStorage.removeItem(installedKey)}catch{}};
 let promptEvent=null,dismissed=false;
 function hide(){banner.hidden=true;help.hidden=true;reopen.hidden=!mobile||installed();action.setAttribute('aria-expanded','false')}
 function render(){banner.hidden=false;already.hidden=!ios;reopen.hidden=true}
 function show(){
  if(!mobile||installed()||dismissed)return hide();
  // For Android, the browser's fresh event supersedes an old installation record.
  // iOS has no equivalent reliable browser-side uninstall signal.
  if((ios&&read())||(!ios&&!promptEvent))return hide();
  render();
 }
 function markInstalled(){remember();promptEvent=null;hide()}
 function manualHelp(){
  help.textContent=ios?'Safari’de Paylaş menüsünü açın, Ana Ekrana Ekle ve ardından Ekle seçeneğine dokunun.':'Chrome’un üç noktalı menüsünden Uygulamayı yükle veya Ana ekrana ekle seçeneğine dokunun. Seçenek görünmüyorsa tarayıcınızı güncelleyin.';
  help.hidden=false;action.setAttribute('aria-expanded','true');
 }
 window.addEventListener('beforeinstallprompt',event=>{
  if(!mobile||installed())return;
  event.preventDefault();promptEvent=event;
  // An installed WebAPK does not emit this event. If it fires after uninstall,
  // clear only our obsolete install marker — never touch favorites or notes.
  if(read()){forget();dismissed=false}
  show();
 });
 window.addEventListener('appinstalled',markInstalled);
 display.addEventListener?.('change',()=>{if(installed())markInstalled();else show()});
 window.addEventListener('pageshow',()=>{if(installed())markInstalled();else show()});
 dismiss.addEventListener('click',()=>{dismissed=true;hide()});
 already.addEventListener('click',markInstalled);
 reopen.addEventListener('click',()=>{
  if(installed())return;
  dismissed=false;forget();render();
  if(!promptEvent)manualHelp();
 });
 action.addEventListener('click',async()=>{
  if(installed()){markInstalled();return}
  if(promptEvent){
   const event=promptEvent;promptEvent=null;
   try{await event.prompt();const choice=await event.userChoice;if(choice?.outcome==='accepted')markInstalled();else{dismissed=true;hide()}}
   catch{manualHelp()}
  }else manualHelp();
 });
 if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js',{scope:'/'}).catch(()=>{});
 if(installed())markInstalled();else show();
})();

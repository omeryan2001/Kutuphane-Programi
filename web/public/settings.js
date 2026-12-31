const site=JSON.parse(document.getElementById('site').textContent);
const {classes,list}=site,digitalEditions={},isSearchOnlyBook=b=>b[7]===true;
document.title=site.program;
for(const el of document.querySelectorAll('[data-name]'))el.textContent=site.program;
for(const el of document.querySelectorAll('[data-school]'))el.textContent=site.kurum;
document.getElementById('contact').textContent=site.iletisim;
for(const [key,file] of [['logo','logo.png'],['photo','foto.png']]){
 const el=document.getElementById(key);
 if(site[key]){el.src='/'+file;el.hidden=false}
}
if(site.video){
 document.querySelector('.reading-guide').hidden=false;
 document.getElementById('guide-video').src='/rehber.mp4'
}

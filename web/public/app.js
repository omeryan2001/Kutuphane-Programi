const $=s=>document.getElementById(s),panel=$('panel'),content=$('content');
function node(tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e}
function get(key){try{const rows=JSON.parse(localStorage.getItem('ktp.'+key)||'[]');if(!Array.isArray(rows))return [];return key==='notes'?rows.filter(n=>n&&typeof n.book==='string'&&typeof n.note==='string'&&typeof n.date==='string'):rows.filter(n=>typeof n==='string')}catch{return []}}
function save(key,val){try{localStorage.setItem('ktp.'+key,JSON.stringify(val));return true}catch{alert('Bu tarayıcıda yerel kayıt yapılamıyor.');return false}}
function popup(title){content.replaceChildren(node('h2',title));if(!panel.open)panel.showModal();panel.scrollTop=0}
document.querySelector('.close').onclick=()=>panel.close();
function button(txt,click,cls){let b=node('button',txt,cls);b.type='button';b.onclick=click;return b}
function secureURL(value){try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password?u:null}catch{return null}}
function link(txt,url){const u=secureURL(url);if(!u)return;const a=node('a',txt+' ↗');a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';content.append(a)}
const google=q=>'https://www.google.com/search?tbm=bks&q='+encodeURIComponent(q);

const normalize=s=>String(s||'').toLocaleLowerCase('tr-TR').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
let saved=get('fav').map(t=>list.find(b=>b[0]===t)?.[3]||t),notes=get('notes');
const names=classes.map(label=>label.replace(/^\d+\s*–\s*/,''));
const FEATURED=-2;
let active=FEATURED;
const choices=['10 öneri','Tüm kategoriler',...names].map((label,i)=>{
 const choice=button(label,()=>{active=i-2;draw()});
 $('dewey').append(choice);
 return choice
});
function cover(b){
 const img=node('img','');img.alt=b[0]+' kitap kapağı';if(!b[8])return node('span','Kitap');img.src='/covers/'+encodeURIComponent(b[3])+'.webp';img.loading='lazy';return img
}
function detail(b){
 if(!list.includes(b))return;
 const [title,author,g,,about,url]=b;
 popup(title);
 const img=cover(b);img.className='large';content.append(img);
 if(author)content.append(node('strong',author));
 content.append(node('p',names[g]));
 if(about)for(const paragraph of about.split('\n'))content.append(node('p',paragraph));
 const source=secureURL(url);
 const edition=digitalEditions[b[3]];
 if(edition)link('E-kitabı aç',edition);
 if(source&&edition!==url){
  const labels={'ekitap.ktb.gov.tr':'Bakanlıkta kitap tanıtımı','ttk.gov.tr':'Yayın kataloğunda gör (PDF)','yayinsatis.diyanet.gov.tr':'Diyanet yayın kaydı','yayinlar.tubitak.gov.tr':'TÜBİTAK yayın kaydı'};
  link(labels[source.hostname]||'Kapak kaynağı · '+source.hostname.replace(/^www\./,''),source.href);
 }
 link('Google Kitaplar’da incele',google(title+' '+author));
 if(author&&!/^(Haz\. |Der\. |Ed\. |Komisyon|Türkçenin Eğitimi|Türk Edebiyatları)/.test(author))link('Yazarı Vikipedi’de araştır','https://tr.wikipedia.org/wiki/Özel:Ara?search='+encodeURIComponent(author));
 link('Okul kataloğunu aç',location.origin+'/kutuphane');
 content.append(button('Okuma günlüğüme yaz',()=>journal(title),'cta'))
}
function shuffle(a,random=Math.random){
 for(let i=a.length-1;i>0;i--){
  const j=Math.floor(random()*(i+1));
  [a[i],a[j]]=[a[j],a[i]]
 }
 return a
}
const featureLabels=new Map(),religionRemainder=new Set();
const browseList=list.filter(b=>!isSearchOnlyBook(b));
let featured=[],order,selection,shown;
function mix(){
 order=shuffle([...browseList]);
 featured=[];featureLabels.clear();
 for(const [label,limit] of site.kotalar){
  for(const b of order.filter(b=>b[6]===label&&!featured.includes(b)).slice(0,limit)){
   featured.push(b);featureLabels.set(b[3],label)
  }
 }
 featured=shuffle(featured.concat(order.filter(b=>!featured.includes(b))).slice(0,10));
 for(const b of featured)if(!featureLabels.has(b[3]))featureLabels.set(b[3],names[b[2]]);
 draw()
}
function draw(){
 const g=active;
 choices.forEach((choice,i)=>choice.setAttribute('aria-pressed',String(i-2===g)));
 selection=g===FEATURED?featured:order.filter(b=>(g<0||b[2]===g));
 shown=0;$('books').replaceChildren();if(!selection.length)$('books').append(node('p','Bu kategoride kitap yok.'));more()
}
function more(){
 // Only the first ten are curated. Shuffle the remaining eligible books once per list.
 if(active===FEATURED && shown===featured.length && selection===featured){
  const seen=new Set(featured.map(b=>normalize(b[0])));
  const extra=shuffle([...browseList]).filter(b=>{
   const title=normalize(b[0]);
   if(seen.has(title))return false;
   seen.add(title);
   return true
  });
  // Randomize distinct titles so multiple editions carry no extra weight.
  selection=featured.concat(shuffle(extra))
 }
 for(const b of selection.slice(shown,shown+(active===FEATURED?10:6))){
 const [title,author,g,id]=b,d=node('div','','card'),pic=button('',()=>detail(b),'photo'),a=node('article','');
 pic.append(cover(b));
 a.append(node('span',active===FEATURED?(shown<featured.length?featureLabels.get(id):names[g]):religionRemainder.has(id)?'Din · Diğer kitaplar':names[g],'subject'),node('h3',title),node('small',author),button('Kitabı tanı  →',()=>detail(b)));
 const h=button('',()=>{let next=saved.includes(id)?saved.filter(t=>t!==id):[...saved,id];if(save('fav',next)){saved=next;mark()}},'heart');
 function mark(){h.setAttribute('aria-pressed',saved.includes(id));h.setAttribute('aria-label',title+(saved.includes(id)?' favorilerden çıkar':' favorilere ekle'))}
 h.innerHTML='<svg><use href="#heart"/></svg>';mark();d.append(pic,a,h);$('books').append(d);shown++
 }
 $('count').textContent=active===FEATURED?shown+' kitap önerisi':shown+' / '+selection.length+' kitap';
 $('more').hidden=shown>=selection.length && !(active===FEATURED && selection===featured && browseList.length>shown)
}
$('more').onclick=more;$('mix').onclick=mix;
$('favs').onclick=()=>{
 const favorites=list.filter(b=>saved.includes(b[3]));
 popup('Favorilerim');content.append(node('p',favorites.length?'Bu tarayıcıda kaydettiğiniz kitaplar':'Uygun öneri havuzunda kayıtlı favoriniz yok. Bir kitabı kaydetmek için yanındaki kalbe dokunun.'));
 for(const b of favorites)content.append(button([b[0],b[1]].filter(Boolean).join(' · '),()=>detail(b),'item'))
};
function journal(title=''){
 popup('Okuma günlüğüm');
 const form=node('form',''),book=node('input',''),note=node('textarea',''),submit=node('button','Notu kaydet','cta');
 book.value=title;book.maxLength=130;note.maxLength=3000;book.required=note.required=true;note.rows=3;
 for(const [name,input] of [['Kitap adı',book],['Okuma notum',note]]){const l=node('label',name);l.append(input);form.append(l)}
 form.append(submit);form.onsubmit=e=>{e.preventDefault();if(!book.value.trim()||!note.value.trim())return;
 const next=[{book:book.value.trim(),note:note.value.trim(),date:new Date().toLocaleDateString('tr-TR')},...notes];if(save('notes',next)){notes=next;journal()}};
 content.append(node('p','Notlar yalnızca bu cihazdaki tarayıcıda saklanır. Ortak cihazlarda kişisel bilgi yazmayın.'),form);
 notes.forEach((n,i)=>{const d=node('div','','note');d.append(node('strong',n.book+' · '+n.date),node('p',n.note),button('Notu sil',()=>{if(!confirm('Bu not silinsin mi?'))return;const next=notes.filter((_,j)=>j!==i);if(save('notes',next)){notes=next;journal()}}));content.append(d)})
}
$('journal').onclick=()=>journal();$('footer-year').textContent=new Date().getFullYear();mix();


(()=>{
 const results=$('matches'),input=$('term'),browse=$('browse');
 let current;
 const clean=s=>normalize(s).replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 function best(rows,q){
  const phrase=clean(q), words=phrase.split(' ');
  let match=null,score=0;
  for(const row of rows){
   const title=clean(row.title),author=clean(row.author);
   if(!title)continue;
   const fields=(title+' '+author+' '+clean(row.keywords||'')).split(' ');
   if(!words.every(w=>fields.some(f=>f.startsWith(w))))continue;
   const rank=title===phrase?5:title.startsWith(phrase+' ')?4:title.includes(phrase)?3:author===phrase?2:1;
   if(rank>score){score=rank;match=row}
   if(rank===5)break;
  }
  return match
 }
 function schoolRows(books){
  if(!Array.isArray(books))throw Error();
  const groups=new Map();
  for(const [title,stock,author='',,shelf='',,,,total] of books){
   if(!title || !Number.isInteger(stock))throw Error();
   const key=JSON.stringify([title.trim(),author.trim()]);
   const row=groups.get(key)||{title,author,shelves:[],stock:0,total:0};
   if(shelf && !row.shelves.includes(shelf))row.shelves.push(shelf);
   row.stock+=stock;
   row.total=Number.isInteger(total)&&row.total!==null?row.total+total:null;
   groups.set(key,row);
  }
  return [...groups.values()]
 }
 async function read(url,signal){
  const r=await fetch(url,{signal:AbortSignal.any([signal,AbortSignal.timeout(6000)]),cache:'no-store',credentials:url.startsWith('/')?'same-origin':'omit',referrerPolicy:'no-referrer'});
  if(!r.ok)throw Error();
  return r.json()
 }
 async function online(q,signal){
  const term=encodeURIComponent(q);
  let completed=false;
  for(const googleBooks of [true,false]){
   try{
    const data=await read(googleBooks?
     'https://www.googleapis.com/books/v1/volumes?printType=books&maxResults=15&q='+term:
     'https://openlibrary.org/search.json?fields=key,title,author_name,subject&limit=12&lang=tr&q='+term,signal);
    const records=googleBooks?(data.totalItems===0?[]:data.items):data.docs;
    if(!Array.isArray(records))throw Error();
    const rows=[];
    for(const r of records){
     const info=googleBooks?r.volumeInfo:r;
     if(!info||info.maturityRating==='MATURE'||typeof info.title!=='string')continue;
     const labels=[info.title,info.categories,info.subject,info.subtitle].join(' ');
     if(/erotica|pornograph|erotik|pornograf|cinsellik|sexual content|adult fiction|explicit sex|sexually explicit|açık cinsel içerik|müstehcen/i.test(labels))continue;
     if(/pornographic|sexually explicit|explicit sex|açık erotik içerik|pornografik içerik/i.test(info.description||''))continue;
     if(googleBooks?!/^[\w-]+$/.test(r.id):!/^\/works\/OL\d+W$/.test(r.key))continue;
     rows.push({title:info.title,author:(info.authors||info.author_name||[]).join(', '),
      note:googleBooks?'Google Kitaplar':'Open Library',
      href:googleBooks?'https://books.google.com/books?id='+encodeURIComponent(r.id):'https://openlibrary.org'+r.key})
    }
    completed=true;
    const found=best(rows,q);
    if(found)return found
   }catch(err){if(signal.aborted)throw err}
  }
  if(!completed)throw Error();
  return null
 }
 function show(box,row,empty='Eşleşme bulunamadı.'){
  box.replaceChildren();
  if(!row){box.append(node('p',empty));return}
  box.append(node('h3',row.title));
  if(row.author)box.append(node('p',row.author));
  if(row.note)box.append(node('p',row.note));
  if(row.book)box.append(button('Kitabı tanı',()=>detail(row.book)));
  else if(row.href){
   const a=node('a','Kaydı incele');
   a.href=row.href;a.target='_blank';a.rel='noopener noreferrer';box.append(a)
  }
 }
 function reset(){
  current?.abort();results.hidden=true;browse.hidden=false;
  if(input.value==='')draw()
 }
 input.oninput=reset;
 $('web').onsubmit=async e=>{
  e.preventDefault();
  const q=input.value.trim();
  reset();
  if(!clean(q)){input.focus();return}
  current=new AbortController();
  const {signal}=current;
  results.replaceChildren();results.hidden=false;browse.hidden=true;
  const boxes=['Okul kütüphanesi','Kitap seçkisi','İnternet'].map((label,i)=>{
   const card=node('article',''),box=node('div',i?'Sırada…':'Aranıyor…');
   card.append(node('strong',label),box);results.append(card);return box
  });
  results.append(button('Seçkiye dön',()=>{input.value='';reset();input.focus()}));
  try{
   const data=await read('/api/kutuphane',signal);
   if(signal.aborted)return;
   if(data.paused)show(boxes[0],null,'Okul kataloğu şu anda yayında değil.');
   else if(data.books===null)show(boxes[0],null,'Okul kataloğunun güncellenmesi bekleniyor.');
   else {
    const school=best(schoolRows(data.books),q);
    show(boxes[0],school && {...school,note:[
     'Okul kataloğunda var',school.shelves.length && 'Raf '+school.shelves.join(', '),
     school.total!==null && 'Toplam '+school.total+' nüsha',
     school.stock>0?'Rafta '+school.stock+' nüsha':'Rafta uygun nüsha yok'
    ].filter(Boolean).join(' · ')},'Okul kitap listesinde eşleşme bulunamadı.');
    if(school && data.updated && Number.isFinite(Date.parse(data.updated)))
     boxes[0].append(node('p','Katalog güncellemesi: '+new Date(data.updated).toLocaleString('tr-TR',{timeZone:'Europe/Istanbul',dateStyle:'short',timeStyle:'short'}),'hint'));
   }
  }catch{if(signal.aborted)return;show(boxes[0],null,'Okul kataloğuna ulaşılamadı. Lütfen tekrar deneyin.')}
  show(boxes[1],best(list.map(book=>({title:book[0],author:book[1],note:names[book[2]],keywords:book[6]||'',book})),q));
  boxes[2].textContent='Aranıyor…';
  try{
   const row=await online(q,signal);
   if(signal.aborted)return;
   show(boxes[2],row);
   if(row)boxes[2].append(node('p','Bu kayıt okul önerisi değildir.','hint'))
  }catch{if(!signal.aborted)show(boxes[2],null,'Çevrim içi kitap servislerine ulaşılamadı.')}
 }
})();

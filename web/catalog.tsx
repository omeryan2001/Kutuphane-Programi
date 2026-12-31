import {site} from "./site";
"use client";
import {useState,useEffect,useMemo} from "react";


import {Ticket} from "./ticket";
import dewey from "./dewey.json";
type Book=[string,number] | [string,number,string,string,string,string,number|null,string,number];
const normalize=(s:string)=>s.toLowerCase().replaceAll("ı","i").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]/g,"");
function mainClass(value=""){
 const raw=value.trim();
 const code=/^([0-9])[0-9]{2}(?=$|[.,\s–—-])/.exec(raw);
 return (code ? dewey[Number(code[1])] : dewey.find(x=>normalize(x.slice(6))===normalize(raw))) || "Kategorisiz";
}
const colors=["#2c6b63","#a34b36","#4a526f","#806037","#735370"];
export default function Catalog(){
 const [paused,pause]=useState(false);
 const [query,setQuery]=useState(""),[category,setCategory]=useState(""),[status,setStatus]=useState("");

 const [enabled,enable]=useState(false),[holds,hold]=useState<number[]>([]),[book,select]=useState<Book|null>(null);
 const [limit,setLimit]=useState(40);
 const [books,setBooks]=useState<Book[]>([]),[updated,setUpdated]=useState(""),[notice,setNotice]=useState("Katalog yükleniyor…");

 useEffect(()=>{
   let active=true,tag="",busy=false;
   const controller=new AbortController();
   async function refresh(){
    if(busy||!active)return;
    busy=true;
    try{
     const r=await fetch("/api/kutuphane",{cache:"no-store",signal:controller.signal,headers:tag?{"If-None-Match":tag}:{}});
     if(!active)return;
     if(r.status===304){setNotice("");return}
     if(!r.ok)throw Error();
     const data=await r.json();
     if(!active)return;
     pause(!!data.paused);
     if(data.books===null){select(null);enable(false);hold([]);setNotice(data.paused?"Kütüphane kataloğu şu anda yayında değil.":"Kütüphaneden ilk güncelleme bekleniyor.");setBooks([]);setUpdated("");tag="";return}
     if(!Array.isArray(data.books))throw Error();
     tag=r.headers.get("etag")||"";
     enable(data.enabled===true);hold(data.held||[]);setBooks(data.books);setUpdated(new Date(data.updated).toLocaleString("tr-TR",{timeZone:"Europe/Istanbul"}));setNotice("");
    }catch{if(active)setNotice("Katalog güncellenemedi. Bağlantı yeniden denenecek.")}
    finally{busy=false}
   }
   const poll=()=>{if(!document.hidden)void refresh()};
   void refresh();const timer=setInterval(poll,20000);document.addEventListener("visibilitychange",poll);window.addEventListener("focus",poll);
   return ()=>{active=false;controller.abort();clearInterval(timer);document.removeEventListener("visibilitychange",poll);window.removeEventListener("focus",poll)};
 },[]);
 const index=useMemo(()=>books.map((row,i)=>{
   const [title,,author,genre,shelf,publisher,year,isbn]=row;
   const label=mainClass(genre);
   return {row,reserved:holds[i]||0,label,key:normalize(label),text:[title,author,label,shelf,publisher,year,isbn].filter(Boolean).map(v=>normalize(String(v)))};
 }).sort((a,b)=>a.row[0].localeCompare(b.row[0],"tr")), [books,holds]);
 const categories=[...dewey,"Kategorisiz"].map(label=>[normalize(label),label]);
 const words=query.split(/\s+/).map(normalize).filter(Boolean);
 const searching=!!(category||words.length||status);
 const rich=!books.length||books.some(row=>row.length===9);
 const results=searching?index.filter(({row,key,text,reserved})=>
   (!category||category===key)&&(!status||(status==="in"?row[1]>0:status==="held"?reserved>0:row[8]!==undefined&&row[8]>row[1]+reserved))
   &&(row[4] && /^[a-zA-Z]+-\d+$/.test(query.trim()) ? normalize(row[4])===normalize(query) : words.every(w=>text.some(t=>t.includes(w))))):[];
 function reset(){setQuery("");setCategory("");setStatus("");setLimit(40)}
 if(paused)return <main className="ktp"><div className="ktp-wrap"><a href="/">← {site.program}</a><h1>Kütüphane Kitap Listesi</h1><p role="status">Kütüphane kataloğu şu anda yayında değil.</p></div></main>;
 return <main className="ktp">
 <div className="ktp-wrap">
 <div className="ktp-nav"><a href="/">← {site.program}</a><span>KİTAP KATALOĞU</span></div>
 <header>{site.logo && <img src="/logo.png" width="64" height="80" alt=""/>}<div><div className="ktp-school">{site.kurum || site.program}</div><h1>Kütüphane Kitap Listesi</h1></div></header>
 <p role="status">{updated&&"Son güncelleme · "+updated+" (Türkiye saati) "} {notice}</p>
 <section aria-label="Katalogda ara">
 <label className="ktp-search"><svg width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 7 7"/></svg><input type="search" value={query} onChange={e=>{setQuery(e.target.value);setLimit(40)}} placeholder={rich?"Kitap adı, yazar, ISBN veya raf":"Kitap adı"} aria-label="Kitap ara"/></label>
 <select aria-label="Kitap kategorisi" title={categories.find(([key])=>key===category)?.[1]||"Tüm kategoriler"} value={category} onChange={e=>{setCategory(e.target.value);setLimit(40)}}>
 <option value="">Tüm kategoriler</option>{categories.map(([key,label])=><option key={key} value={key}>{label}</option>)}
 </select>
 <select aria-label="Ödünç durumu" value={status} onChange={e=>{setStatus(e.target.value);setLimit(40)}}>
 <option value="">Tüm durumlar</option><option value="in">Rafta olanlar</option>{rich&&<option value="out">Ödünç verilenler</option>}
 {enabled&&<option value="held">Rezerve edilenler</option>}</select>
 </section>
 <aside className="ktp-deadline" aria-label="Katalog bilgisi">
 <strong>Kitapların durumu son güncellemeyi gösterir.</strong>
 Ödünç ve iade işlemleri okul kütüphanesinde yapılır.
 {enabled&&" Rezervasyon süresi kitap ayrılınca başlar. Bir iş günü içinde alınmayan kitapların rezervasyonu otomatik olarak iptal edilir."}
 </aside>
 {book&&<Ticket book={book} close={()=>select(null)}/>}
 {category&&<p className="ktp-selected">{categories.find(([key])=>key===category)?.[1]}</p>}
 {updated&&<>
 {!books.length?<p>Katalogda henüz kayıt yok.</p>:!rich&&<p>Kitap adıyla arama yaparak mevcut kopya sayısını görebilirsiniz. Kategori, raf ve ödünç ayrıntıları için kütüphaneden güncelleme bekleniyor.</p>}
 {books.length>0&&!searching&&<p>{rich?"Bir kategori seçin veya arama alanına kitap adı, yazar, ISBN ya da raf kodu yazın.":"Aramak istediğiniz kitabın adını yazın."}</p>}
 {searching&&<>
 <div className="ktp-count"><strong role="status">{results.length} sonuç</strong><button onClick={reset}>Filtreleri temizle</button></div>
 {!results.length&&<p>Eşleşen kitap bulunamadı. Başka bir sözcük deneyin veya filtreleri temizleyin.</p>}
 <ul className="ktp-list">
 {results.slice(0,limit).map(({row,label,reserved},i)=>{
 const [title,stock,author,,shelf,publisher,year,isbn,total]=row;
 const lent=total===undefined?null:total-stock-reserved;
 return <li key={JSON.stringify(row)+i}>
 <span className="ktp-book" style={{backgroundColor:colors[i%colors.length]}} aria-hidden="true">{title[0]}</span>
 <div className="ktp-title"><strong>{title}</strong>
 {total!==undefined&&<><small>{[author,label].filter(Boolean).join(" · ")}</small>
 <small>{[publisher,year,isbn&&"ISBN "+isbn].filter(Boolean).join(" · ")}</small>
 <b>Raf · {shelf||"Belirtilmemiş"}</b></>}
 </div>
 <div className="ktp-condition">
 {stock>0&&<span className="ktp-yes">{stock} Rafta</span>}
 {lent!==null&&lent>0&&<span className="ktp-no">Ödünçte{lent>1?" · "+lent:""}</span>}
 {reserved>0&&<span style={{color:"#964311"}}>{reserved} Rezerve edildi</span>}
 {enabled&&stock>0&&<button className="ktp-request" onClick={()=>select(row)}>Rezervasyon iste</button>}
 {!stock&&!lent&&!reserved&&<span className="ktp-no">Mevcut değil</span>}
 {total!==undefined&&<small>{total} kopya{lent!==null&&lent>0&&" · "+lent+" ödünçte"}</small>}
 
 </div></li>
 })}
 </ul>{results.length>limit&&<button className="ktp-next" onClick={()=>setLimit(n=>n+40)}>Daha fazla kitap göster</button>}
 </>}
 </>}
 </div></main>
}

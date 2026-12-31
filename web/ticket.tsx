"use client";
import {useState,useEffect,useRef} from "react";
const messages:Record<string,string>={pending:"Rezervasyon talebiniz alınmıştır. Kitabınız ayrıldığında bir iş günü içinde okul kütüphanesinden teslim alınız.",held:"Kitap size ayrıldı.",denied:"Kitap ayrılamadı. Mevcut adedi ve ödünç sınırınızı kütüphaneden kontrol edin.",expired:"Teslim süresi doldu.",cancelled:"Rezervasyon iptal edildi.",delivered:"Kitap teslim edildi."};
export function Ticket({book,close}:{book:any[],close:()=>void}){
 const [no,setNo]=useState(""),[msg,setMsg]=useState(""),[busy,setBusy]=useState(false),[sent,setSent]=useState(false);
 const id=useRef(""), dialog=useRef<HTMLDialogElement>(null);
 const ref=JSON.stringify([book[0],...book.slice(2,8)]);
 useEffect(()=>{dialog.current?.showModal();id.current=crypto.randomUUID()},[]);
 async function post(){
  if(busy||sent)return;
  setBusy(true);
  try{
   const r=await fetch("/api/kutuphane",{method:"POST",headers:{"Content-Type":"application/json","X-Library-Action":"desk_request"},body:JSON.stringify({id:id.current,no:no.trim(),ref})});
   const data=await r.json();
   if(!r.ok){setMsg(data.error||"İşlem yapılamadı.");return}
   setSent(true);setNo("");setMsg(messages[data.state]+(data.state==="held"?" Son teslim zamanı "+data.until+" (Türkiye saati).":""));
  }catch{setMsg("Yanıt alınamadı. Aynı pencereden tekrar deneyin.")}
  finally{setBusy(false)}
 }
 return <dialog className="ktp-ticket" ref={dialog} onCancel={close} aria-label="Rezervasyon talebi">
 <form onSubmit={e=>{e.preventDefault();void post()}}>
 <strong>{book[0]}</strong><p>Raf · {book[4]||"Belirtilmemiş"}</p>
 {!sent&&<><label>Okul numaranız<input required inputMode="numeric" autoComplete="off" type="password" pattern="[0-9]{1,12}" maxLength={12} value={no} onChange={e=>setNo(e.target.value)}/></label>
 <p>Numaranız diğer okuyuculara gösterilmez.</p></>}
 <p role="status">{msg}</p>
 {!sent&&<button disabled={busy}>{busy?"Bekleyin…":"Talebi gönder"}</button>}
 <button type="button" onClick={close}>Kapat</button></form></dialog>
}

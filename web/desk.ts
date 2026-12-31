import {sealRoster,includesStudent,unsealNumber,invalidNumber,numberPattern,type Roster} from "./library-roster.ts";
type Row=[string,number,string,string,string,string,number|null,string,number];
type Ticket={id:string,ref:string,state:string,at:number,student?:Roster,until?:string};
export type Desk={active:boolean,rev:string,stamp:string,counts:number[],tickets:Ticket[],numbers?:Roster};
type DB={desk?:Desk,books:Row[]|null,updated:string};
const ref=(b:Row)=>JSON.stringify([b[0],...b.slice(2,8)]);
const error=(error:string,status=409)=>Response.json({error},{status,headers:{"Cache-Control":"no-store"}});
const valid=(r:Row)=>Array.isArray(r)&&r.length===9&&[0,2,3,4,5,7].every(i=>typeof r[i]==="string"&&String(r[i]).length<=1000)&&r[0].trim()&&Number.isSafeInteger(r[1])&&Number.isSafeInteger(r[8])&&r[1]>=0&&r[8]>=r[1]&&(r[6]===null||Number.isInteger(r[6]));
export async function operate(db:DB,action:string,x:any,save:()=>Promise<boolean>):Promise<Response|null>{
 const d=db.desk??{active:false,rev:"",stamp:"",counts:[],tickets:[]};
 const now=Date.now();
 const ok=(data:object)=>Response.json(data,{headers:{"Cache-Control":"no-store"}});
 const pending=d.tickets.filter(t=>t.state==="pending");
 if(action==="desk_read"){
  return ok({active:d.active,rev:d.rev,stamp:d.stamp,requests:await Promise.all(pending.slice(0,100).map(async t=>({id:t.id,ref:t.ref,no:await unsealNumber(t.student!)})))});
 }
 if(action==="desk_write"){
  if(x.rev!==d.rev)return error("Liste değişti, yeniden denenecek.");
  const books:Row[]=x.books;
  if(!Array.isArray(books)||books.length>50000||!books.every(valid)||new Set(books.map(ref)).size!==books.length||!Array.isArray(x.counts)||x.counts.length!==books.length||!books.every((b,i)=>Number.isSafeInteger(x.counts[i])&&x.counts[i]>=0&&x.counts[i]+b[1]<=b[8])||typeof x.active!=="boolean"||!Array.isArray(x.numbers)||x.numbers.length>50000||!x.numbers.every((n:unknown)=>typeof n==="string"&&numberPattern.test(n))||typeof x.stamp!=="string"||!Array.isArray(x.answers))return error("Geçersiz katalog",400);
  const answers=new Map<string,any>(x.answers.map((r:any)=>[r.id,r]));
  for(const t of d.tickets){
   const a=answers.get(t.id);
   if(a&&["held","denied","delivered","cancelled","expired"].includes(a.state)){
    t.state=a.state;t.until=String(a.until||"").slice(0,16);delete t.student;
   }
   if(!x.active&&["held","pending"].includes(t.state)){t.state="cancelled";delete t.student}
  }
  d.tickets=d.tickets.filter(t=>["held","pending"].includes(t.state)||t.at>now-7*86400000);
  d.active=x.active;d.rev=crypto.randomUUID();d.stamp=x.stamp;d.counts=x.counts;
  d.numbers=d.active?await sealRoster(x.numbers):undefined;
  if(!books.length && d.active)return error("Katalog boş.",400);
  db.desk=d;if(books.length)db.books=books;db.updated=new Date(now).toISOString();
  return await save()?ok({saved:books.length,rev:d.rev}):null;
 }
 if(typeof x.id!=="string"||!/^[-a-f0-9]{36}$/.test(x.id))return error("Geçersiz işlem.",400);
 const ticket=d.tickets.find(t=>t.id===x.id);
 if(ticket)return ok({state:ticket.state,until:ticket.until});
 if(action==="desk_status")return error("Talep bulunamadı.",404);
 if(!d.active||!d.numbers)return error("Talepler şu anda kapalı.");
 if(typeof x.no!=="string"||!numberPattern.test(x.no)||!await includesStudent(d.numbers,x.no))return error(invalidNumber,422);
 const row=db.books?.find(b=>ref(b)===x.ref);
 if(!row||row[1]<1)return error("Kitap şu an uygun değil.");
 if(pending.length>=500)return error("Bekleyen talepler için yer kalmadı.");
 if((await Promise.all(pending.map(t=>unsealNumber(t.student!)))).includes(x.no))return error("Zaten bekleyen bir talebiniz var.");
 d.tickets.push({id:x.id,at:now,ref:x.ref,state:"pending",student:await sealRoster([x.no])});
 db.desk=d;
 return await save()?ok({state:"pending"}):null;
}

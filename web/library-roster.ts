const env=process.env;
const enc=new TextEncoder();
const context=enc.encode("library-app/library/roster/v1");
export const numberPattern=/^[0-9]{1,12}$/;
export const invalidNumber="Girdiğiniz okul numarası kütüphane sisteminde kayıtlı değildir. Lütfen okul numaranızı kontrol ediniz.";
export const waiting="Okul numaraları henüz eşleştirilmedi. Lütfen kütüphane görevlisine başvurun.";
export type Roster={iv:string,body:string};
async function vault(){
 const secret=(env as unknown as {API_SETTINGS_ENCRYPTION_KEY?:string}).API_SETTINGS_ENCRYPTION_KEY;
 if(!secret)throw Error("Kayıt ayarları eksik.");
 const base=await crypto.subtle.importKey("raw",enc.encode(secret),"HKDF",false,["deriveKey"]);
 return crypto.subtle.deriveKey({name:"HKDF",hash:"SHA-256",salt:context,info:enc.encode("student-numbers")},base,
  {name:"AES-GCM",length:256},false,["encrypt","decrypt"]);
}
function encode(bytes:Uint8Array){
 let text="";
 for(let i=0;i<bytes.length;i+=8192)text+=String.fromCharCode(...bytes.subarray(i,i+8192));
 return btoa(text);
}
const decode=(s:string)=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
export async function sealRoster(numbers:string[]):Promise<Roster>{
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const raw=await crypto.subtle.encrypt({name:"AES-GCM",iv,additionalData:context},await vault(),enc.encode(JSON.stringify(numbers)));
 return {iv:encode(iv),body:encode(new Uint8Array(raw))};
}
export async function includesStudent(roster:Roster,no:string){
 const raw=await crypto.subtle.decrypt({name:"AES-GCM",iv:decode(roster.iv),additionalData:context},await vault(),decode(roster.body));
 const numbers:string[]=JSON.parse(new TextDecoder().decode(raw));
 return numbers.includes(no);
}
export async function unsealNumber(roster:Roster){
 const raw=await crypto.subtle.decrypt({name:"AES-GCM",iv:decode(roster.iv),additionalData:context},await vault(),decode(roster.body));
 return JSON.parse(new TextDecoder().decode(raw))[0] as string;
}

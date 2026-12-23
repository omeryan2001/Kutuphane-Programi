"""Yerel konu dizini. Kitap ve yazar birlikte eşleşmelidir."""
import re
import unicodedata
from kutuphane.database import database_connection


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("ı","i"))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(re.findall("[a-z0-9]+",s))

INDEX = {('1984', 'george orwell'): 'distopya,gözetim,siyaset',
 ('anayurt oteli', 'yusuf atilgan'): 'yalnızlık,yabancılaşma',
 ('anna karenina', 'lev tolstoy'): 'aşk,aile',
 ('atesten gomlek', 'halide edib adivar'): 'kurtuluş savaşı,savaş',
 ('aylak adam', 'yusuf atilgan'): 'yalnızlık,yabancılaşma',
 ('bereketli topraklar uzerinde', 'orhan kemal'): 'emek,yoksulluk,göç',
 ('beyaz dis', 'jack london'): 'hayvanlar,kurt,köpek,doğa,hayatta kalma',
 ('budala', 'fyodor dostoyevski'): 'ahlak,toplum',
 ('buyuk umutlar', 'charles dickens'): 'yoksulluk,sınıf',
 ('calikusu', 'resat nuri guntekin'): 'eğitim,aşk',
 ('cesur yeni dunya', 'aldous huxley'): 'bilim kurgu,distopya',
 ('denizler altinda yirmi bin fersah', 'jules verne'): 'bilim '
                                                       'kurgu,deniz,macera',
 ('dirilis', 'lev tolstoy'): 'adalet,vicdan',
 ('dokuzuncu hariciye kogusu', 'peyami safa'): 'hastalık,psikoloji',
 ('dracula', 'bram stoker'): 'korku,vampir',
 ('dudaktan kalbe', 'resat nuri guntekin'): 'aşk,müzik',
 ('dunya nin merkezine yolculuk', 'jules verne'): 'bilim kurgu,macera,jeoloji',
 ('dunyalar savasi', 'h g wells'): 'bilim kurgu,uzay',
 ('emma', 'jane austen'): 'aşk,evlilik',
 ('fahrenheit 451', 'ray bradbury'): 'distopya,kitaplar,sansür',
 ('fatih harbiye', 'peyami safa'): 'kültür,modernleşme',
 ('frankenstein', 'mary shelley'): 'bilim kurgu,korku,bilim etiği',
 ('gorunmez adam', 'h g wells'): 'bilim kurgu',
 ('gurur ve onyargi', 'jane austen'): 'aşk,evlilik',
 ('hayvan ciftligi', 'george orwell'): 'siyaset,hiciv,alegori',
 ('huzur', 'ahmet hamdi tanpinar'): 'istanbul,aşk',
 ('icimizdeki seytan', 'sabahattin ali'): 'aşk,psikoloji',
 ('iki sehrin hikayesi', 'charles dickens'): 'tarih,fransız devrimi',
 ('ince memed', 'yasar kemal'): 'adaletsizlik,başkaldırı',
 ('karamazov kardesler', 'fyodor dostoyevski'): 'aile,inanç,suç',
 ('kurk mantolu madonna', 'sabahattin ali'): 'aşk,yalnızlık',
 ('kuyucakli yusuf', 'sabahattin ali'): 'adaletsizlik,aşk',
 ('martin eden', 'jack london'): 'edebiyat,sınıf',
 ('moby dick', 'herman melville'): 'deniz,balina,balina avcılığı',
 ('murtaza', 'orhan kemal'): 'otorite,hiciv',
 ('notre dame in kamburu', 'victor hugo'): 'paris,aşk',
 ('oliver twist', 'charles dickens'): 'yoksulluk,çocuklar',
 ('saatleri ayarlama enstitusu', 'ahmet hamdi tanpinar'): 'modernleşme,hiciv',
 ('savas ve baris', 'lev tolstoy'): 'savaş,tarih',
 ('sefiller', 'victor hugo'): 'adalet,yoksulluk',
 ('seksen gunde dunya gezisi', 'jules verne'): 'macera,seyahat',
 ('sinekli bakkal', 'halide edib adivar'): 'istanbul,toplum',
 ('suc ve ceza', 'fyodor dostoyevski'): 'suç,vicdan,psikoloji',
 ('tehlikeli oyunlar', 'oguz atay'): 'yalnızlık,yabancılaşma',
 ('teneke', 'yasar kemal'): 'adaletsizlik,toplum',
 ('tutunamayanlar', 'oguz atay'): 'yabancılaşma,toplum',
 ('vahsetin cagrisi', 'jack london'): 'hayvanlar,köpek,doğa,hayatta kalma',
 ('yaprak dokumu', 'resat nuri guntekin'): 'aile,toplum',
 ('yer demir gok bakir', 'yasar kemal'): 'yoksulluk,inanç',
 ('zaman makinesi', 'h g wells'): 'bilim kurgu,zaman yolculuğu'}

ANIMAL_NOTES = {
    "beyaz dis": "Kurt köpek melezi Beyaz Diş’in doğada ve insanlar arasında verdiği yaşam mücadelesi.",
    "vahsetin cagrisi": "Buck adlı köpeğin kızak köpeği olarak yaşamı ve doğaya dönüşü.",
    "hayvan ciftligi": "Hayvan karakterler üzerinden iktidarı ve baskıyı eleştiren bir siyasi hiciv.",
    "moby dick": "Kaptan Ahab’ın beyaz balinayı avlama saplantısı ve balina avcılığı."
}


def search(database, question):
    q = norm(question)
    match = re.match(r"(?:(?:bana|lutfen|kutuphanede|kutuphanemizde|katalogda|rafta) )*(.+?) (?:ile ilgili|ilgili|hakkinda|konulu|temali|uzerine)(?: |$)", q)
    if match:
        topic = re.sub(r"(larla|lerle|yla|yle|la|le)$", "", match[1]) if " ilgili" in q and " ile ilgili" not in q else match[1]
    elif re.search(r"\bhayvan(?:lar|lari)? (?:kit|roman|yasam|davran|dunya|anlat)",q):
        topic = "hayvan"
    elif q.startswith("konu "):
        topic = q[5:]
    else:
        return None
    if not topic or len(topic.split())>5 or (not q.startswith("konu ") and not re.search(r"\b(kitap|kitab|roman|eser|oner|var ?mi|tavsiye)",q)):
        return None
    aliases = {"hayvanlar":"hayvan","hayvan yasami":"hayvan","hayvan davranislari":"hayvan",
               "kopekler":"kopek","kurtlar":"kurt","balinalar":"balina","bilimkurgu":"bilim kurgu"}
    topic = aliases.get(topic,topic)
    science = bool(re.search(r"\b(bilimsel|bilgi verici|zooloji|akademik|kurgu disi)",q))
    if science and topic=="hayvan":
        topic="zooloji"
    with database_connection(database) as conn:
        rows=conn.execute("""SELECT title,author,category,description,shelf_number,available_quantity
             FROM books WHERE is_active=1 ORDER BY available_quantity>0 DESC, title""").fetchall()
    direct, related = [], []
    for b in rows:
        title,author=norm(b["title"]),norm(b["author"])
        known=INDEX.get((title,author),"")
        tags = known.split(",")+[b["category"] or ""]
        text=b["description"] or ""
        for line in text.splitlines():
            key,sep,value=line.partition(":")
            if sep and norm(key) in ("konular","konu","etiketler"):
                tags.extend(re.split("[,;]",value))
        labels={aliases.get(norm(t),norm(t)) for t in tags}
        note=ANIMAL_NOTES.get(title) if known and topic in ("hayvan","kopek","kurt","balina") else None
        if topic in labels:
            group=direct
        elif topic=="hayvan" and known and title in ("hayvan ciftligi","moby dick"):
            group=related
        elif topic=="hayvan" and labels.intersection({"kopek","kedi","kus","kurt","zooloji","yaban hayati"}):
            group=direct
        else:
            continue
        status=("Raf " + b["shelf_number"] if b["shelf_number"] else "Mevcut") if b["available_quantity"] else "Şu an ödünçte"
        group.append(f"• {b['title']} — {b['author']} ({status})" + ("\n  "+note if note else ""))
    lines=[]
    if direct:
        lines.append(f"Konuyla doğrudan eşleşen kitaplar ({len(direct)})")
        lines.extend(direct[:15])
        if len(direct)>15:
            lines.append("İlk 15 sonuç gösterildi.")
    else:
        lines.append("Katalogdaki konu etiketlerinde doğrudan eşleşme bulamadım. Etiketi eksik kitaplar olabilir.")
    if related:
        lines.extend(["\nDolaylı bağlantılı eserler",*related[:5]])
    return "\n".join(lines)

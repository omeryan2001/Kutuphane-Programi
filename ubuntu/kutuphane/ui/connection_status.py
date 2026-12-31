"""Safe, short status messages. Never display private response bodies."""
from PySide6.QtNetwork import QNetworkRequest

def describe(reply):
    code=reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
    error=reply.error().name if hasattr(reply,"error") else ""
    if code==401:return "Anahtar kabul edilmedi (401). Mevcut anahtarı kontrol edin.",False
    if code==403:return "Erişim reddedildi (403).",False
    if code==429:return "İstek sınırı aşıldı (429). Biraz bekleyin.",False
    if code and code!=200:
        return f"Sunucu yanıtı HTTP {code}",code in (408,502,503,504)
    if error=="SslHandshakeFailedError":return "Güvenli bağlantı kurulamadı (TLS). Tarih ve saati kontrol edin.",False
    if error=="HostNotFoundError":return "Site adresi çözülemedi (DNS). İnterneti kontrol edin.",True
    if error in ("TimeoutError","OperationCanceledError"):return "Bağlantı zaman aşımına uğradı.",True
    if error=="RemoteHostClosedError":return "Sunucu bağlantıyı kapattı.",True
    if error=="ConnectionRefusedError":return "Sunucu bağlantıyı reddetti.",True
    if not code or error not in ("","NoError"):
        n=getattr(reply.error(),"value",0) if hasattr(reply,"error") else 0
        return f"Ağ bağlantısı kurulamadı (ağ kodu {n}).",True
    return "Liste biçimi okunamadı (HTTP 200).",False

# Kütüphane Programı

Kitap ve öğrenci kayıtları, ödünç ve iade takibi için Ubuntu masaüstü uygulaması. Kişisel verileri ve yerel yedekleri depoya eklemeyin.


Intel ve AMD işlemcili 64 bit Ubuntu 24.04 ve 26.04 masaüstü için hazırlanmıştır. Raspberry Pi, Jetson ve Apple Silicon için değildir. Terminalde dpkg --print-architecture komutunun sonucu amd64 olmalıdır.

## Kurulum ve açılış

.deb dosyasının bulunduğu klasörde sağ tıklayıp terminal açın.

    sudo apt install ./kutuphane-programi_1.7-11_amd64.deb

İlk kurulumda eksik sistem paketleri için internet gerekebilir. Uygulamalar menüsünde “Kütüphane Programı” adını arayın veya terminalde normal kullanıcı olarak kutuphane-programi çalıştırın. Kitap ve öğrenci kayıtları, ödünç, iade ve raporlar çevrimdışı çalışır.

İsteğe bağlı masaüstü kısayolu için masaüstü simgeleri etkinse aşağıdaki komutları kullanın. Ardından simgeye sağ tıklayıp başlatmaya izin verin.

    cp /usr/share/applications/kutuphane-programi.desktop "$(xdg-user-dir DESKTOP)/"
    chmod +x "$(xdg-user-dir DESKTOP)/kutuphane-programi.desktop"

## Windows kayıtlarını taşıma

1. Windows uygulamasında Ayarlar bölümünden güncel bir .db yedeği oluşturun. Asıl verileri koruyun. Öğrenci bilgilerini içeren dosyaları sohbete yüklemeyin.
2. Ubuntu'da daha önce kayıt varsa önce bunları da yedekleyin. Geri yükleme veritabanını değiştirir. İki liste birleşmez.
3. İlk açılışta istenirse yönetici hesabı oluşturup oturum açın. Ayarlar bölümünde Yedekten Geri Yükle düğmesiyle Windows yedeğini seçin. Uygulama önce mevcut kayıtların güvenlik kopyasını alır ve geri yüklemeden sonra kapanır.
4. Yeniden açıp Windows yedeğindeki yönetici bilgileriyle giriş yapın. Kitap, öğrenci ve aktif ödünç sayılarını karşılaştırın. Aktarımı doğrulayana kadar eski yedekleri saklayın. İki kurulum birbirini otomatik güncellemez.

Varsayılan yerel veri yolu ~/.local/share/KutuphaneProgrami/kutuphane.db dosyasıdır. XDG_DATA_HOME ayarlıysa başlangıç dizini değişir. Her Linux kullanıcısının kendi verileri vardır.

## İsteğe bağlı asistan

Paket Ollama veya model içermez. Ollama kuruluysa ollama pull qwen2.5:1.5b komutuyla modeli bir kez indirin. Uygulama yerel sunucuya 127.0.0.1 adresinden 11434 numaralı bağlantı noktasıyla ulaşır.

## Sorun giderme

Wayland altında açılmazsa terminalde QT_QPA_PLATFORM=xcb kutuphane-programi komutunu deneyin. Kaldırmadan önce yedek alın. sudo apt remove kutuphane-programi kullanıcı veri dizinini silmez.

## Geliştirme

Windows v1.7 kaynakları temel alınmıştır. Kaynak klasöründe python3-venv ve dpkg-dev kurulu bir amd64 Ubuntu sisteminde şu komutları kullanın.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests
    python kontrol.py
    bash build.sh

Paket üst dizine yazılır. Kaynaktan çalıştırmak için python main.py kullanın. Aynı kullanıcı hesabında kurulu uygulama ile aynı veri klasörüne erişir.

Paket ayrı dinamik kitaplıklar olarak PySide6 Essentials, Shiboken6 ve Qt 6.12.1 bileşenlerini kullanır (LGPL v3). Lisanslar /usr/share/doc/kutuphane-programi altında bulunur. İlgili kaynak arşivleri https://download.qt.io/archive/qt/ ve https://download.qt.io/archive/qtforpython/ adreslerinde bulunabilir. Bu kitaplıklar uygulamanın /opt/kutuphane-programi dizininde ayrı olarak değiştirilebilir.

## Excel güncellemesi 1.7-7

Önce Ayarlar üzerinden .db yedeği alın. Uygulamayı kapatıp yeni paketi aynı komutla kurun. Eski sürümü kaldırmak gerekmez. Ayarlar içindeki Excel sekmesinden Kitapları İçe Aktar seçeneğini kullanın.

.xlsx dosyasında Kitap Numarası, Kitap Adı, Yazar aynı satırda olmalı. Adet belirtilmezse 1 kabul edilir. İlk 50 satır taranır. Birden fazla uygun sayfa veya aynı alana karşılık gelen birden fazla başlık varsa aktarım başlamaz. Kitap numaralarını metin olarak kaydedin. Eski kayıtlar güncellenmez. Hatalı ve yinelenen satırlar atlanır, ilk 15 hata gösterilir.

## Asistan güncellemesi 1.7-7

Yapay Zekâ Asistanı penceresinde yerel modeli seçin. Liste Ollama üzerinden yenilenir. Otomatik seçim önce qwen2.5:1.5b, ardından gemma3:1b, gemma3:4b veya qwen3:4b modellerinden yüklü olanı tercih eder. Manuel tercih bu bilgisayardaki kullanıcı için saklanır. Her isteğin süresi en fazla 180 saniyedir.

## Konu araması 1.7-7

Kütüphane Sohbeti sekmesinde “Hayvanlarla ilgili kitap var mı?” veya “Konu: bilim kurgu” yazın. Doğrudan arama tüm aktif kayıtları tarar, ödünç durumunu gösterir ve Ollama çağırmaz. Örnek 50 eserin başlık ve yazarına göre hazırlanmış kısa konu dizini, kitap türü ve Açıklama alanında ayrı satırdaki “Konular: doğa, hayvanlar, köpek” gibi etiketleri kullanır. Serbest açıklamaları veya kitap metinlerini çözümlemez. Diğer sohbet soruları ve öğrenciye özel öneriler mevcut yöntemle çalışır.

## Otomatik yedekler • 1.7-7

Günlük kopya ilk başarılı girişte alınır. Uygulama açık kalırsa tarih değişikliği dakikada bir kontrol edilir. Ubuntu kullanıcı zamanlayıcısı oturum açılışından sonra ve 08.00'de mevcut veritabanını denetler. Aynı günün geçerli günlük kopyası varsa tekrar oluşturmaz. Kurulumdan sonra yeni oturumla etkinleşir. Hemen başlatmak için normal kullanıcı olarak şu komutları çalıştırın.

    systemctl --user daemon-reload
    systemctl --user start kutuphane-gunluk.timer
    systemctl --user list-timers kutuphane-gunluk.timer

Bilgisayar kapalıyken çalışmaz. Sonraki açılışta o güne ait kopya alınır. Normal program çıkışında ayrıca yedek alınır. Elektrik kesintisi veya zorla sonlandırmada kapanış yedeği oluşmayabilir. Kitap ya da öğrenci Excel aktarımı için önce ayrı bir yedek alınır. Yedek başarısız olursa aktarım başlamaz.

Varsayılan klasör ~/.local/share/KutuphaneProgrami/yedekler/otomatik/ dizinidir. Günlük, kapanış ve aktarım öncesi kopyalarda bugün ve önceki 29 gün tutulur. Daha eskiler yeni otomatik kopya doğrulandıktan sonra temizlenir. Elle alınan, USB, toplu silme ve geri yükleme öncesi güvenlik kopyaları bu temizliğe dahil değildir.

Ayarlar → Yedekleme ile klasörü açabilir, USB bellekte hedef klasörü seçebilir veya .db dosyasını geri yükleyebilirsiniz. USB işlemi elle başlatılır. Hedefin gerçekten USB bellekte olduğunu doğrulayın. Kopyalar öğrenci verilerini içerir. Şifreli bir bellek kullanın ve güvenle çıkarın. Ana ekran en son alınan yedeğin zamanını gösterir. USB çıkarıldığında da son kopyanın zamanı görünür.

## Kitap kayıt sistemi • 1.7-7

Yönetici olarak Ctrl ile tek tek veya Shift ile aralık seçip Seçilenleri sil düğmesini kullanın. Arama sonuçlarını sil, etkin filtrede listelenen tüm kayıtları kapsar. Tüm kitapları sil düğmesi arama boşken kullanılabilir. Örnek kitapları ayırmak için Tüm alanlar seçiliyken ORNEK- aratın ve sonuçları inceleyin.

İki onaydan sonra yedekler klasöründe kitap_silme_oncesi_ ile başlayan doğrulanmış güvenlik kopyası oluşturulur. Bunlar 30 günlük temizliğin dışındadır. Kayıtlar pasifleşir, eski ödünçler korunur. Tek nüshası bile ödünçte olan kitap kaydı tüm nüshalarıyla korunur. Geri yükleme tüm veritabanını yedek zamanına döndürür.

## Türkçe kitap araması 1.7-7

Hızlı arama, kitap listesi ve ödünç işlemlerinde kitap adını büyük veya küçük harfle, Türkçe karakterli veya sade biçimiyle arayabilirsiniz. Kitap numarası aramalarında yüzde ve alt çizgi düz metin olarak değerlendirilir. Kütüphane Sohbeti bölümünde “Tanrı ve Çoklu Evren var mı?” gibi başlık sorguları önce etkin katalogda aranır. Eşleşmelerde kitap numarası, raf ve mevcut adet gösterilir. Veritabanındaki özgün yazım korunur.

## Excel ile silinmiş kitapları geri getirme • 1.7-8

Ayarlar → Excel İşlemleri → Kitapları İçe Aktar yolundan listeyi seçin. Pasif kitapların numarası, adı ve yazarı eşleşiyorsa tek bir onay istenir. Hayır tüm aktarımı iptal eder. Evet seçilirse uygun kayıtlar eski kimlikleriyle açılır. Geçmiş korunur. Dolu Excel alanları uygulanır, boş bırakılan isteğe bağlı alanlar eski değerini korur. Aktif kitaplar, farklı eserler, çelişen ISBN bilgileri ve ödünçteki kayıtlar atlanır. Sonuç ekranında yeni, yeniden etkinleştirilen ve atlanan kayıtlar ayrı gösterilir. Aktarımdan önce otomatik yedek alınır.

## Raf bilgisi • 1.7-9

Kitap Kayıt Sistemi ekranında Raf numarası filtresiyle tam kodu arayın. A-1 araması A-10 rafını getirmez. Hızlı arama, ödünç verme ve iade alanları da raf kodunu kabul eder. Ödünç verme listesinde yalnızca mevcut nüshası olan kitaplar görünür. Kitabı seçince raf ve mevcut adet gösterilir. İade onayında kitap adı ve işlem anındaki raf gösterilir. Raf boşsa görevliye açıkça bildirilir. Gecikenler ekranına ve aktif ödünç ile geciken kitap Excel raporlarına raf sütunu eklendi.

## Öğrenci araması • 1.7-10

Öğrenci Kayıt Sistemi ekranındaki SQL parametre hatası düzeltildi. Ad, soyad, tam ad, öğrenci numarası ve şubeyle arama yapılabilir. Sınıf ve şubeyi birlikte filtrelemek için 9-A, 9/A veya 9 A yazın. Arama değiştiğinde eski satır seçimi kaldırılır. Öğrenci kayıtlarını yeniden içe aktarmak gerekmez.

## Öğrenci Excel aktarımı • 1.7-11

Ön yedekleme, Excel okuma ve kayıt işlemleri arka planda yürütülür. Pencere işlem aşamasını ve kayıt ilerlemesini gösterir. Geçerli satırlar tek işlemle kaydedilir. Kayıtlı numaralara sahip öğrenciler güncellenmez. Yinelenen numaralar ve geçersiz satırlar ayrı sayılır. Veritabanı hatasında bu aktarımın değişiklikleri geri alınır. Ön yedek başarısız olursa aktarım başlamaz. Veri klasöründeki ogrenci_aktarim.log yalnızca zaman, süre, sayılar ve hata türünü içerir.

# Kütüphane Programı

Kitap, öğrenci, ödünç ve iade kayıtlarını Ubuntu bilgisayarında yönetin. İsterseniz kendi sunucunuzda raf bilgileriyle aranabilen bir katalog ve rezervasyon sayfası açın. Yeni kurulumda öğrenci, kitap, kurum adı, site adresi veya yönetici parolası bulunmaz.

## Ubuntu masaüstü

Python 3.12 veya 3.13 ve grafik masaüstü ile proje dizininden çalıştırın.

    sudo apt update
    sudo apt install python3-venv libxcb-cursor0 libxkbcommon-x11-0 qt6-translations-l10n
    sh ubuntu/kur.sh
    ~/.local/bin/kutuphane-kurum
    ~/.local/bin/kutuphane-programi

Kurulum kaynak dizinini kullanır. Klasörü taşımayın. İlk açılışta yönetici hesabınızı oluşturun. Öğrenci modundan yönetici moduna geçip kendi kitap ve öğrenci kayıtlarınızı ekleyin veya Excel araçlarını kullanın. Önce birkaç kayıtla deneyin. Toplu güncellemeden önce yedek alın. Raf kodunu ve her fiziksel kitap için benzersiz demirbaş numarasını koruyun.

Programın verileri varsayılan olarak ~/.local/share/KutuphaneProgramiOSS altında tutulur. Testleri ayrı bir kullanıcı profiliyle çalıştırın.

    cd ubuntu
    HOME="$(mktemp -d)" QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests

## Kurum ayarları

Kurum ayarları penceresinde program adını, kurum adını, iletişim bilgisini, site adresini ve PNG görsellerini seçebilirsiniz. Site alanı boşken yerel kullanım devam eder. Site adresine yalnızca kendi HTTPS alan adınızı yazın. Aynı bilgisayarda deneme için http://127.0.0.1:3000 kullanılabilir.

Ayarlar ~/.config/kutuphane-programi dizininde saklanır. Alternatif olarak kurum.example.json dosyasını bu dizine kurum.json adıyla kopyalayıp düzenleyin. Web sunucusu farklı bir bilgisayardaysa yalnızca yayımlanmasını istediğiniz ayarları ve görselleri oradaki hizmet kullanıcısının ayar dizinine kopyalayın. Logo için logo.png, fotoğraf için foto.png, isteğe bağlı video için rehber.mp4 kullanılır. Medyayı kaldırmak için bu dosyaları ayar dizininden çıkarın. Değişiklikten sonra ilgili uygulamaları yeniden başlatın.

## İsteğe bağlı web sunucusu

Node.js 24 ve npm gerekir. Proje kökünden başlayın.

    cd web
    npm install
    npm run build
    npm start

Tarayıcıda http://127.0.0.1:3000/kutuphanem adresini açın. /kutuphane doğrudan katalogdur. İki sayfa da /api/kutuphane üzerinden aynı listeyi okur. GitHub Pages tek başına bu sunucuyu çalıştırmaz.

İlk çalıştırmada yazma ve rezervasyon kapalıdır. Katalog göndermek için aşağıdaki komutla iki bağımsız anahtar üretin. Komutu ilk kurulumda bir kez çalıştırın ve değerleri gizli tutun.

    umask 077
    mkdir -p ~/.config/kutuphane-programi
    node -e 'for(const k of ["WRITER_KEY","API_SETTINGS_ENCRYPTION_KEY"])console.log(k+"="+require("node:crypto").randomBytes(32).toString("hex"))' > ~/.config/kutuphane-programi/web.env
    node --env-file="$HOME/.config/kutuphane-programi/web.env" server.mjs

Önce önceki sunucuyu durdurun. Masaüstünde Ayarlar → Web ekranına yalnızca WRITER_KEY değerini girin ve kataloğu yayımlayın. İsteğe bağlı otomatik kontrolü seçin. Kataloğun güncel olduğunu doğruladıktan sonra rezervasyonları açabilirsiniz. İnternet yokken bilgisayardan ödünç ve iade yapabilirsiniz. Bağlantı geldiğinde güncellemeyi kontrol edin.

Sunucu tek süreç olarak 127.0.0.1 üzerinde çalışır. PORT, DATA_DIR ve KURUM_DIR değiştirilebilir. Kalıcı veriler varsayılan olarak ~/.local/share/kutuphane-web/state.json dosyasındadır. Bu dosyayı ve anahtarları ayrı, korumalı alanlara yedekleyin. İnternete açmadan önce HTTPS, istek sınırları ve kuruma uygun kimlik doğrulama sağlayan bir ters vekil yapılandırın. Öğrenci numarasını bilmek tek başına kimlik kanıtı değildir.

## Seçki ve gizlilik

- Okul kataloğu, öğrenci listesi ve seçki hazır veri içermez. Dewey dosyaları yalnızca sınıf başlıklarını içerir.
- Seçki için sunucunun kurum ayarları dizininde secki.json oluşturun. Boş başlangıç değeri [] şeklindedir. Her satır bir JSON dizisidir. Sütunlar sırasıyla başlık, yazar, Dewey ana sınıfı (0–9), benzersiz kimlik (harf, rakam, alt çizgi veya tire), açıklama, kaynak bağlantısı, kota etiketi, yalnızca aramada göster (true/false), kapak var (true/false). Kapak yolu covers/KIMLIK.webp biçimindedir. İlk öneriler kurum.json içindeki kotalar alanını kullanır. Eksik yerler diğer uygun kitaplarla tamamlanır.
- Kitap keşfet araması sorguyu Google Kitaplar ve gerekirse Open Library hizmetlerine gönderir. Kişisel bilgi yazmayın. Favoriler ve okuma günlüğü tarayıcıda tutulur.
- Rezervasyon açıldığında sayısal öğrenci numaraları eşleştirme için kendi sunucunuza gönderilir ve şifrelenerek saklanır. Ad, soyadı ve iletişim bilgileri katalog aktarımına girmez. Ortak bilgisayarda işletim sistemi hesabını ve yedekleri ayrıca koruyun.
- Gerçek verileri, görselleri, anahtarları ve kurum ayarlarını kaynak depoya eklemeyin.

## Lisans

Proje kodu MIT lisanslıdır. Bağımlılıklar kendi lisanslarına tabidir. Kurulum sırasında ayrıca indirilirler.

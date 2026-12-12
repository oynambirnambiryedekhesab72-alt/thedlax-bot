# DlaxSohbet
Bağımlılıksız (sadece Python 3.8+) web sohbet sitesi. Çalıştır: `python3 server.py` → http://localhost:8080
Ortam değişkenleri: PORT (8080), DB (veritabanı yolu), KLIPY_KEY (Klipy GIF araması için, isteğe bağlı), TOPLAM_MB (yükleme klasörü sınırı, 150).
Özellikler: hesap/giriş, odalar, gruplar (üye ekleme/çıkarma), özel mesaj, canlı mesajlaşma, "Görüldü", dosya/resim/video/ses yükleme (10 MB),
GIF (Klipy araması ya da bağlantı/dosya), emoji, gönderi akışı (resim, video yükleme, YouTube/Vimeo), beğeni, yorum,
takip/takipçi ve "Takip ettiklerim" akışı, profil (durum, hakkımda, emoji, renk), özel not, çevrimiçi göstergesi.
İlk kayıt olan hesap yönetici olur. Veri: sohbet.db ve yuklemeler/ — yedeklemeyi unutma.

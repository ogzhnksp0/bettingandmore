# BahisLab — Telefon Uygulaması & Günlük Otomatik Güncelleme Kurulumu

Bu paket sayesinde uygulamayı **ücretsiz olarak GitHub Pages** üzerinde barındırıp telefonunuzun ana ekranına gerçek bir uygulama (PWA) gibi yükleyebilir ve günlük bülteni otomatik güncelleyebilirsiniz.

## 1. Dosyaları GitHub'a Yükleyin
1. [GitHub](https://github.com) üzerinde yeni bir **Public** repository oluşturun (ör. `bahis-tahmin-app`).
2. Bu klasördeki tüm dosyaları (`.github/workflows/daily_update.yml` dahil) depoya yükleyin.
3. Deponun **Settings → Pages** bölümünde **Source** olarak `Deploy from a branch` → `main` / `/ (root)` seçip kaydedin.
4. Birkaç dakika içinde uygulamanız şu adreste yayına girer:  
   `https://<KULLANICI-ADINIZ>.github.io/bahis-tahmin-app/`

## 2. Telefonunuzda Uygulama Olarak Kullanın (PWA)
- **iPhone (Safari):** Yayınlanan linki Safari'de açın → **Paylaş** simgesi → **Ana Ekrana Ekle**.
- **Android (Chrome):** Linki Chrome'da açın → sağ üstteki **⋮** menüsü → **Uygulamayı yükle / Ana ekrana ekle**.

Uygulama tam ekran açılır ve çevrimdışı da son yüklenen bülteni gösterir.

## 3. Günlük Otomatik Tahmin Güncellemesi (İsteğe Bağlı API)
- **Yöntem A — Tam Otomatik (GitHub Actions):**
  1. [The Odds API](https://the-odds-api.com) üzerinden ücretsiz bir API anahtarı alın.
  2. GitHub deponuzda **Settings → Secrets and variables → Actions → New repository secret** yolunu izleyin.
  3. İsim: `ODDS_API_KEY`, Değer: aldığınız anahtar.
  4. **Actions → Günlük Bülten Güncelleme → Run workflow** diyerek hemen test edebilirsiniz. Bundan sonra her sabah **09:00 (TSİ)** otomatik güncellenir.
- **Yöntem B — API'siz / Telefondan Elle Güncelleme:**
  - Uygulama içindeki **Güncelle** sekmesinden tek tek yeni maç ekleyebilir, oran düzenleyebilir veya hazır bir `bulten.json` dosyasını içe/dışa aktarabilirsiniz.

## Dosya Yapısı
- `index.html` — Mobil uyumlu PWA arayüzü
- `bulten.json` — Günlük maç ve oran verileri
- `manifest.json`, `sw.js`, `icon.svg` — Telefon uygulaması (PWA) bileşenleri
- `guncelle_bulten.py` — Günlük oranları çekip `bulten.json` üreten Python betiği
- `.github/workflows/daily_update.yml` — Her gün 09:00 TSİ'de çalışan otomasyon

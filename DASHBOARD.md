# Velrix Hunter Dashboard

Bu repo artık bir web paneli içeriyor.

## Çalıştırma

Repo kökünde:

```bash
python dashboard_server.py
```

Sonra tarayıcıda aç:

```text
http://127.0.0.1:8000
```

## Docker ile çalıştırma

```bash
docker build -t velrix-hunter-dashboard .
docker run --rm -p 8000:8000 velrix-hunter-dashboard
```

veya:

```bash
docker compose up --build
```

## API uçları

- `GET /` → canlı HTML panel
- `GET /api/dashboard` → JSON dashboard çıktısı
- `GET /healthz` → sağlık kontrolü
- `GET /api/raw?file=dosya_adi` → repo içindeki düz metin dosyasını okumak için

## Verinin güncellenmesi

Panel, `product_dashboard.py` ve onun ürettiği `product_dashboard.json` / `product_dashboard.md` dosyalarını okur. `dashboard_server.py` açıldığında bu çıktıları yeniden üretmeyi dener; veri akışı güncellendikçe panel de güncellenir.

Arka planda veriyi yenilemek için ayrıca:

```bash
python orchestrator.py
```

çalıştırabilirsin.

## Not

Bu panel, tek başına bir arayüzdür; ek servis bağımlılığı istemez. Python 3.11 ile çalışacak şekilde tasarlanmıştır.

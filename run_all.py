import subprocess
import sys

STEPS = [
    ("Modül 1: Radar (Canlı Sinyal Tarama)", "radar.py"),
    ("Modül 2: Analist (Eleme & Kişiselleştirme)", "analyst.py"),
    ("Modül 3: İletişim Avcısı (Kurumsal Mail Bulma)", "finder.py"),
]

def main():
    print("=== VELRIX AI OTOMATİK SOURCING MOTORU BAŞLATILDI ===\n")
    for title, script in STEPS:
        print(f">>> {title} ({script}) çalıştırılıyor...")
        result = subprocess.run([sys.executable, script])
        if result.returncode != 0:
            print(f"[HATA] {script} çalışırken bir sorun oluştu.")
            sys.exit(result.returncode)
        print()
    print("=== TÜM ADIMLAR TAMAMLANDI! 'leads_ready.csv' dosyasını kontrol edebilirsin. ===")

if __name__ == "__main__":
    main()

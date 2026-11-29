"""Hapus gambar di folder yang tidak tercatat di gambar_file pada JSON.
Pakai: python bersihkan_gambar.py [akun] [--hapus]   (tanpa --hapus = dry-run)"""
import json, os, sys

args = [a for a in sys.argv[1:] if a != "--hapus"]
akun = args[0] if args else "creamydreamy_cake"
folder = f"{akun}_images"

with open(f"{akun}_posts.json", encoding="utf-8") as f:
    dipakai = {os.path.basename(p["gambar_file"]) for p in json.load(f) if p.get("gambar_file")}

ada = set(os.listdir(folder))
sisa = sorted(ada - dipakai)
hilang = dipakai - ada

print(f"Di folder: {len(ada)} | Di JSON: {len(dipakai)} | Akan dihapus: {len(sisa)} | Hilang dari folder: {len(hilang)}")
if "--hapus" in sys.argv:
    for nama in sisa:
        os.remove(os.path.join(folder, nama))
    print(f"Terhapus {len(sisa)} file.")
else:
    print("Dry-run. Tambahkan --hapus untuk benar-benar menghapus.")

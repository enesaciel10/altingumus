import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cekirdek import check_source

KOK = Path(__file__).parent
VERI = KOK / "veri.json"
EN_AZ_GRAM_TL = {"altin": 1000, "gumus": 20}  # bunun altı yanlış okuma sayılır

kaynaklar = []
for dosya in ("kaynaklar.json", "altin.json"):
    kaynaklar += json.loads((KOK / dosya).read_text(encoding="utf-8-sig"))["kaynaklar"]
gecmis = json.loads(VERI.read_text(encoding="utf-8")) if VERI.exists() else []
ts = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")

for k in kaynaklar:
    if not k.get("aktif"):
        continue
    metal = k.get("metal", "gumus")
    try:
        fiyat, aciklama = check_source(k)
    except Exception as exc:
        fiyat, aciklama = None, str(exc)
    if fiyat is not None and fiyat / k["gram"] < EN_AZ_GRAM_TL[metal]:
        fiyat, aciklama = None, f"Şüpheli fiyat okundu: {fiyat}"
    print(k["id"], fiyat, aciklama)
    gecmis.append({"ts": ts, "id": k["id"], "ad": k["ad"], "marka": k.get("marka", ""),
                   "metal": metal, "gram": k["gram"], "url": k["url"],
                   "fiyat": fiyat, "aciklama": aciklama[:200]})

VERI.write_text(json.dumps(gecmis[-4000:], ensure_ascii=False), encoding="utf-8")

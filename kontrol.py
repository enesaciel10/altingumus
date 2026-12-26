import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cekirdek import check_source

KOK = Path(__file__).parent
VERI = KOK / "veri.json"

cfg = json.loads((KOK / "kaynaklar.json").read_text(encoding="utf-8-sig"))
gecmis = json.loads(VERI.read_text(encoding="utf-8")) if VERI.exists() else []
ts = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%Y-%m-%d %H:%M")

for k in cfg["kaynaklar"]:
    if not k.get("aktif"):
        continue
    try:
        fiyat, aciklama = check_source(k)
    except Exception as exc:
        fiyat, aciklama = None, str(exc)
    print(k["id"], fiyat, aciklama)
    gecmis.append({"ts": ts, "id": k["id"], "ad": k["ad"], "gram": k["gram"],
                   "url": k["url"], "fiyat": fiyat, "aciklama": aciklama[:200]})

VERI.write_text(json.dumps(gecmis[-3000:], ensure_ascii=False), encoding="utf-8")

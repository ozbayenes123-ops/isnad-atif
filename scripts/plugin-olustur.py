"""Bu depodaki skill'i Agent Plugins 1.0.0 paketine çevirir.

Kullanım:
    python scripts/plugin-olustur.py <hedef-klasor> [--surum 0.2.0]

Paket yapısı (agent-plugins.org/schemas/1.0.0):
    <hedef>/
    ├── plugin.json          <- manifest (bu betik yazar)
    └── skills/
        └── zotero-atif/     <- skills/zotero-atif kopyası

Tek doğruluk kaynağı depodaki `skills/zotero-atif` klasörüdür; paket her
seferinde buradan üretilir.
"""
import io
import json
import os
import re
import shutil
import sys

SKILL_ADI = "zotero-atif"
SEMASI = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
ACIKLAMA = (
    "Zotero kütüphanesindeki kaynakları WordCraft belgesine İSNAD 2. Edisyon "
    "dipnotu ve kaynakça olarak, canlı Zotero alanı şeklinde yerleştirir."
)
ANAHTARLAR = ["zotero", "wordcraft", "isnad", "atıf", "kaynakça", "docx"]

# Windows'ta konsol kodlaması için
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    hedef = os.path.abspath(os.path.expanduser(sys.argv[1]))
    surum = "0.2.0"
    if "--surum" in sys.argv:
        surum = sys.argv[sys.argv.index("--surum") + 1]

    proje_kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    skill_kok = os.path.join(proje_kok, "skills", SKILL_ADI)
    if not os.path.isfile(os.path.join(skill_kok, "SKILL.md")):
        raise SystemExit("Skill klasörü bulunamadı: %s" % skill_kok)

    if not re.match(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$", SKILL_ADI):
        raise SystemExit("Plugin adı şemaya uymuyor: %s" % SKILL_ADI)

    if os.path.abspath(hedef) == proje_kok or os.path.abspath(hedef).startswith(
        os.path.join(proje_kok, "skills")
    ):
        raise SystemExit("Hedef klasör depo kökü ya da skills altında olamaz: %s" % hedef)

    skills_hedef = os.path.join(hedef, "skills")
    os.makedirs(skills_hedef, exist_ok=True)
    kopya = os.path.join(skills_hedef, SKILL_ADI)
    if os.path.exists(kopya):
        shutil.rmtree(kopya)
    shutil.copytree(skill_kok, kopya)

    manifest = {
        "$schema": SEMASI,
        "name": SKILL_ADI,
        "version": surum,
        "description": ACIKLAMA,
        "keywords": ANAHTARLAR,
    }
    manifest_yolu = os.path.join(hedef, "plugin.json")
    with io.open(manifest_yolu, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")

    yuklenen = json.load(io.open(manifest_yolu, encoding="utf-8"))
    zorunlu = {"$schema", "name"}
    eksik = zorunlu - set(yuklenen)
    if eksik:
        raise SystemExit("Manifest eksik alanlar: %s" % eksik)
    if not os.path.exists(os.path.join(kopya, "SKILL.md")):
        raise SystemExit("SKILL.md kopyalanmadı")

    print("plugin oluşturuldu: %s" % hedef)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Restaure les réponses brutes exactes auditées le 27/11/2026 à partir du gist GitHub secret.

L'environnement d'analyse ne pouvait pas joindre Yahoo : les réponses ont été téléchargées dans le
navigateur de l'utilisatrice, regroupées (gzip + base64) avec l'empreinte SHA-256 de chaque fichier,
et stockées dans un gist secret :
    https://gist.github.com/fatma2708/e4fd9c51cfd48c88af5d4f16d6c6f4a5
Télécharger `volta_phase1_transfer.json` depuis ce gist (bouton « Raw »), puis :

    python scripts/unpack_transfer_bundle.py chemin/vers/volta_phase1_transfer.json
    python scripts/data_audit.py raw/yahoo/20261127T073600Z

Chaque empreinte est vérifiée ; le script n'écrit rien si l'une d'elles ne correspond pas.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUGS = {"yahoo/siemens_energy_raw.json": "siemens_energy", "yahoo/dax_raw.json": "dax",
         "yahoo/dax_price_index_raw.json": "dax_price"}
RUN_ID = "20261127T073600Z"


def main(path: str) -> None:
    transfer = json.loads(Path(path).read_text(encoding="utf-8"))
    plain = gzip.decompress(base64.b64decode(transfer["b64"].replace("\n", "")))
    if hashlib.sha256(plain).hexdigest() != transfer["plain_sha256"]:
        raise SystemExit("Empreinte de l'archive incorrecte : fichier corrompu")
    bundle = json.loads(plain)
    out = ROOT / "raw" / "yahoo" / RUN_ID
    staged = {}
    for name, meta in bundle["files"].items():
        content = meta.pop("content")
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != meta["sha256"]:
            raise SystemExit(f"Empreinte incorrecte pour {name}")
        staged[SLUGS[name]] = (content, meta)
    out.mkdir(parents=True, exist_ok=False)
    for slug, (content, meta) in staged.items():
        (out / f"{slug}_raw.json").write_text(content, encoding="utf-8")
        meta["note"] = "retrieved in the user's Chrome session (Claude in Chrome), transferred via secret gist"
        (out / f"{slug}_raw.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"{slug}: {meta['symbol']} {meta['bytes']} octets sha256={meta['sha256'][:16]}... OK")
    print(f"Restauré dans {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])

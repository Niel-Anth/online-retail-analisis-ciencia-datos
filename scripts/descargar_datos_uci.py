from __future__ import annotations

"""Obtiene el archivo público Online Retail desde la descarga oficial de UCI.

La copia se guarda solo en data/raw/ (carpeta excluida de Git). No sobrescribe
una copia que ya exista y no modifica los datos originales del proyecto padre.
"""

from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
from zipfile import ZipFile, is_zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DESTINATION = ROOT / "data" / "raw" / "Online Retail.xlsx"


def workbook_from_archive(payload: bytes) -> bytes:
    with ZipFile(BytesIO(payload)) as archive:
        matches = [name for name in archive.namelist()
                   if PurePosixPath(name).name.casefold() == "online retail.xlsx"]
        if len(matches) != 1:
            raise ValueError(f"Se esperaba un libro Online Retail.xlsx; encontrados: {len(matches)}")
        workbook = archive.read(matches[0])
    if not is_zipfile(BytesIO(workbook)):
        raise ValueError("El archivo extraído no parece un libro XLSX válido.")
    return workbook


def main() -> None:
    if DESTINATION.exists():
        raise FileExistsError(f"Ya existe {DESTINATION}; no se sobrescribe.")
    request = Request(URL, headers={"User-Agent": "Online-Retail-Data-Project/1.0"})
    with urlopen(request, timeout=90) as response:
        payload = response.read()
    workbook = workbook_from_archive(payload)
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    with DESTINATION.open("xb") as target:
        target.write(workbook)
    print(f"Archivo UCI obtenido en {DESTINATION} ({len(workbook):,} bytes).")
    print("Fuente: Chen (2015), UCI Online Retail, CC BY 4.0.")


if __name__ == "__main__":
    main()

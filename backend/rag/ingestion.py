import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

CHUNK_MAX = 700
CHUNK_OVERLAP = 100


@dataclass
class Chunk:
    id: str
    texto: str
    metadata: dict


def _metadatos(texto: str) -> dict:
    pares = (l.split(":", 1) for l in texto.splitlines() if ":" in l)
    return {k.strip().lower(): v.strip() for k, v in pares}


def leer_documento(path: Path) -> tuple[str, dict]:
    """Markdown: metadatos en la cabecera. PDF: metadatos en <archivo>.pdf.meta."""
    if path.suffix.lower() == ".pdf":
        texto = "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
        meta_path = path.with_name(path.name + ".meta")
        return texto, _metadatos(meta_path.read_text("utf-8-sig")) if meta_path.exists() else {}
    texto = path.read_text("utf-8-sig")
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", texto, re.S)
    return (m[2], _metadatos(m[1])) if m else (texto, {})


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto).replace("\r\n", "\n").replace("\u00ad", "")
    texto = re.sub(r"[ \t]+", " ", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def fragmentar(texto: str) -> list[tuple[str, str]]:
    """Divide por encabezados y, si la sección es larga, por tamaño con solapamiento."""
    fragmentos: list[tuple[str, str]] = []
    seccion, buffer = "", []

    def volcar():
        cuerpo = "\n".join(buffer).strip()
        inicio = 0
        while inicio < len(cuerpo):
            fin = min(inicio + CHUNK_MAX, len(cuerpo))
            if fin < len(cuerpo):
                corte = cuerpo.rfind(" ", inicio + CHUNK_MAX // 2, fin)
                fin = corte if corte > 0 else fin
            fragmentos.append((seccion, cuerpo[inicio:fin].strip()))
            if fin == len(cuerpo):
                break
            inicio = fin - CHUNK_OVERLAP
        buffer.clear()

    for linea in texto.split("\n"):
        if m := re.match(r"#{1,6}\s+(.*)", linea):
            volcar()
            seccion = m[1].strip()
        else:
            buffer.append(linea)
    volcar()
    return fragmentos


def cargar_documentos(carpeta: Path) -> list[Chunk]:
    chunks = []
    for path in sorted(p for p in carpeta.iterdir() if p.suffix.lower() in {".md", ".pdf"}):
        crudo, meta = leer_documento(path)
        rutas = {r.strip().upper() for r in meta.get("rutas", "A,B,C").split(",")}
        for i, (seccion, cuerpo) in enumerate(fragmentar(normalizar(crudo)), 1):
            # «Material para ruta B» solo aplica a B aunque el documento cubra las tres.
            propia = re.search(r"\bruta ([ABC])\b", seccion)
            aplica = {propia[1]} if propia else rutas
            chunks.append(Chunk(
                id=f"{path.name}#{i}", texto=cuerpo,
                metadata={
                    "documento": path.name, "titulo": meta.get("titulo", path.stem),
                    "seccion": seccion, "fragmento": i, "tema": meta.get("tema", "general"),
                    "respalda": meta.get("respalda", ""),
                    **{f"ruta_{r}": r in aplica for r in "ABC"},
                },
            ))
    return chunks

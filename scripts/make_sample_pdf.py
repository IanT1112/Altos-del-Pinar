"""Genera data/documents/08_politica_reservas.pdf sin dependencias adicionales."""
from pathlib import Path

LINEAS = [
    "Política de reservas de citas (simulación)",
    "",
    "Orden de atención",
    "Cada horario del closer admite una sola reserva. Si dos compradores piden",
    "el mismo horario, se confirma al primero que fue procesado.",
    "",
    "Alternativa para el segundo comprador",
    "Al segundo comprador se le ofrece el siguiente horario libre del mismo closer.",
    "La alternativa se confirma solo cuando el comprador la acepta.",
    "",
    "Solicitudes repetidas",
    "Repetir la misma solicitud no crea otra cita: se devuelve el resultado existente.",
]


def build() -> bytes:
    esc = lambda t: t.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    texto = "BT /F1 12 Tf 60 780 Td 18 TL " + " ".join(f"({esc(x)}) Tj T*" for x in LINEAS) + " ET"
    stream = texto.encode("cp1252")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % x for x in offsets)
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)


if __name__ == "__main__":
    destino = Path(__file__).resolve().parents[1] / "data" / "documents" / "08_politica_reservas.pdf"
    destino.write_bytes(build())
    print(destino)

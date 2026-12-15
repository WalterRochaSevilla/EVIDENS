"""Conversión local de instrucciones .docx a HTML autocontenido y normalización de .pdf."""

import html
import shutil
from pathlib import Path

_ESTILO_HTML = """
body { font-family: 'Segoe UI', system-ui, sans-serif; max-width: 900px; margin: 28px auto;
  padding: 0 24px 40px; color: #1e293b; background: #f8fafc; line-height: 1.55; }
main { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 28px 32px; }
h1, h2, h3 { color: #0f172a; margin-top: 1.2em; }
img { max-width: 100%; height: auto; border-radius: 6px; margin: 10px 0; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 0.92rem; }
th, td { border: 1px solid #cbd5e1; padding: 6px 10px; text-align: left; }
th { background: #f1f5f9; }
pre, code { font-family: Consolas, monospace; background: #f1f5f9; padding: 2px 5px; border-radius: 4px; }
""".strip()


def construir_html_instrucciones(cuerpo_html: str, titulo_doc: str = "instrucciones.html") -> str:
    """Envuelve el HTML convertido por mammoth en un documento autocontenido limpio."""
    titulo_seguro = html.escape(titulo_doc)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{titulo_seguro} - EVIDENS</title>\n"
        f"<style>{_ESTILO_HTML}</style>\n"
        f"</head>\n<body><main>{cuerpo_html}</main></body>\n</html>\n"
    )


def convertir_docx_a_html(ruta_docx: Path, ruta_salida: Path) -> Path | None:
    """Convierte un .docx a HTML autocontenido con imágenes base64 usando mammoth."""
    try:
        import mammoth
    except ImportError:
        return None
    try:
        with ruta_docx.open("rb") as archivo:
            resultado = mammoth.convert_to_html(archivo)
        documento = construir_html_instrucciones(resultado.value, "instrucciones.html")
        ruta_salida.parent.mkdir(parents=True, exist_ok=True)
        ruta_salida.write_text(documento, encoding="utf-8")
        return ruta_salida
    except Exception:
        return None


def _normalizar_pdf_destino(ruta_descargada: Path, carpeta_destino: Path) -> Path:
    destino_pdf = carpeta_destino / "instrucciones.pdf"
    if ruta_descargada.resolve() == destino_pdf.resolve():
        return destino_pdf
    try:
        shutil.move(str(ruta_descargada), str(destino_pdf))
        return destino_pdf
    except OSError:
        return ruta_descargada


def preparar_archivo_instrucciones(ruta_descargada: Path, carpeta_destino: Path) -> Path:
    """Prepara las instrucciones descargadas: .docx -> instrucciones.html, .pdf -> instrucciones.pdf."""
    ext = ruta_descargada.suffix.lower()
    if ext == ".pdf":
        return _normalizar_pdf_destino(ruta_descargada, carpeta_destino)
    if ext == ".docx":
        destino_html = carpeta_destino / "instrucciones.html"
        convertido = convertir_docx_a_html(ruta_descargada, destino_html)
        if convertido is not None:
            try:
                ruta_descargada.unlink(missing_ok=True)
            except OSError:
                pass
            return convertido
    return ruta_descargada

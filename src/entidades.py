from __future__ import annotations

from pathlib import Path
from typing import Iterable

from docx import Document

from src.abstracciones import PRIORIDADES_VALIDAS
from src.excepciones import ErrorAuditoria, ErrorReglas


class Hallazgo:
    """Representa un incumplimiento detectado en un documento y controla sus revisiones."""

    def __init__(
        self,
        codigo_regla: str,
        prioridad: str,
        seccion: str,
        detalle: str,
        max_revisiones: int = 2,
    ) -> None:
        self._codigo_regla: str = ""
        self._prioridad: str = ""
        self._seccion: str = ""
        self._detalle: str = ""
        self._revisiones: int = 0
        self._max_revisiones: int = 1

        self.codigo_regla = codigo_regla
        self.prioridad = prioridad
        self.seccion = seccion
        self.detalle = detalle
        self.max_revisiones = max_revisiones

    @property
    def codigo_regla(self) -> str:
        return self._codigo_regla

    @codigo_regla.setter
    def codigo_regla(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas("El código de regla del hallazgo es obligatorio.", campo="codigo_regla")
        self._codigo_regla = valor.strip().upper()

    @property
    def prioridad(self) -> str:
        return self._prioridad

    @prioridad.setter
    def prioridad(self, valor: str) -> None:
        if not isinstance(valor, str) or valor.strip().upper() not in PRIORIDADES_VALIDAS:
            raise ErrorReglas("Prioridad inválida en el hallazgo.", campo="prioridad")
        self._prioridad = valor.strip().upper()

    @property
    def seccion(self) -> str:
        return self._seccion

    @seccion.setter
    def seccion(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas("La sección del hallazgo es obligatoria.", campo="seccion")
        self._seccion = valor.strip()

    @property
    def detalle(self) -> str:
        return self._detalle

    @detalle.setter
    def detalle(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas("El detalle del hallazgo no puede estar vacío.", campo="detalle")
        self._detalle = valor.strip()

    @property
    def revisiones(self) -> int:
        return self._revisiones

    @property
    def max_revisiones(self) -> int:
        return self._max_revisiones

    @max_revisiones.setter
    def max_revisiones(self, valor: int) -> None:
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
            raise ErrorReglas(
                "El máximo de revisiones debe ser un entero mayor o igual a 1.",
                campo="max_revisiones",
            )
        self._max_revisiones = valor

    def registrar_revision(self) -> int:
        """Incrementa el contador de revisiones; lanza ErrorAuditoria si supera el límite."""
        if self._revisiones >= self._max_revisiones:
            raise ErrorAuditoria(
                f"Se alcanzó el límite máximo de revisiones ({self._max_revisiones}).",
                codigo_regla=self._codigo_regla,
            )
        self._revisiones += 1
        return self._revisiones

    def a_diccionario(self) -> dict[str, object]:
        return {
            "codigo_regla": self._codigo_regla,
            "prioridad": self._prioridad,
            "seccion": self._seccion,
            "detalle": self._detalle,
            "revisiones": self._revisiones,
            "max_revisiones": self._max_revisiones,
        }


class InformeDocx:
    """Encapsula un documento .docx, extrae sus secciones y compone sus Hallazgo."""

    def __init__(self, ruta_archivo: str, secciones: dict[str, str] | None = None) -> None:
        self.ruta_archivo = ruta_archivo
        # Composición: los hallazgos existen dentro del ciclo de revisión del informe
        self._hallazgos: list[Hallazgo] = []
        self._secciones: dict[str, str] = {}

        if secciones is not None:
            self._secciones = {k.strip(): v for k, v in secciones.items()}
        else:
            self._cargar_desde_docx()

    def _cargar_desde_docx(self) -> None:
        ruta = Path(self.ruta_archivo)
        if not ruta.exists():
            raise ErrorAuditoria(f"El archivo '{self.ruta_archivo}' no existe.")
        if ruta.suffix.lower() != ".docx":
            raise ErrorAuditoria(f"El archivo '{self.ruta_archivo}' no tiene extensión .docx.")

        try:
            doc = Document(str(ruta))
        except Exception as exc:
            raise ErrorAuditoria(f"No se pudo abrir el archivo .docx: {exc}") from exc

        secciones_extraidas: dict[str, list[str]] = {"General": []}
        seccion_actual = "General"

        for parrafo in doc.paragraphs:
            texto = parrafo.text.strip()
            if not texto:
                continue
            estilo = (parrafo.style.name or "").lower() if parrafo.style else ""
            if "heading" in estilo or "título" in estilo or "title" in estilo:
                seccion_actual = texto
                secciones_extraidas.setdefault(seccion_actual, [])
            else:
                secciones_extraidas.setdefault(seccion_actual, []).append(texto)

        for indice, tabla in enumerate(doc.tables, start=1):
            filas_texto: list[str] = []
            for fila in tabla.rows:
                celdas = [celda.text.strip() for celda in fila.cells if celda.text.strip()]
                if celdas:
                    filas_texto.append(" | ".join(celdas))
            if filas_texto:
                secciones_extraidas.setdefault(seccion_actual, []).extend(filas_texto)
                secciones_extraidas[f"Tabla_{indice}"] = filas_texto

        self._secciones = {
            clave: "\n".join(lineas) for clave, lineas in secciones_extraidas.items()
        }

    @property
    def secciones(self) -> dict[str, str]:
        return dict(self._secciones)

    @property
    def hallazgos(self) -> list[Hallazgo]:
        return list(self._hallazgos)

    def obtener_texto_seccion(self, seccion: str) -> str:
        """Busca el texto de una sección; si no coincide exactamente, retorna todo el texto."""
        objetivo = seccion.strip().lower()
        for nombre, contenido in self._secciones.items():
            if nombre.strip().lower() == objetivo:
                return contenido
        return "\n".join(self._secciones.values())

    def agregar_hallazgos(self, nuevos: Iterable[Hallazgo]) -> None:
        for item in nuevos:
            if not isinstance(item, Hallazgo):
                raise ErrorAuditoria("Solo se pueden agregar instancias de Hallazgo al informe.")
            self._hallazgos.append(item)

    def limpiar_hallazgos(self) -> None:
        self._hallazgos.clear()

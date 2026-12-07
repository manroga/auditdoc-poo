from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path

from openpyxl import Workbook, load_workbook

from src.abstracciones import ReglaBase
from src.entidades import Hallazgo, InformeDocx
from src.excepciones import ErrorAuditoria, ErrorReglas
from src.motor import MotorValidacionPython
from src.reglas import ReglaContenido, ReglaUmbralFecha


ORDEN_PRIORIDAD = {
    "PRIORITARIA": 0,
    "ALTA": 1,
    "MEDIA": 2,
    "BAJA": 3,
}


class GestorAuditoria:
    """Coordina reglas (agregación), auditorías, historial y persistencia local."""

    def __init__(self, ruta_historial: str = "data/historial_auditorias.json") -> None:
        self.ruta_historial = ruta_historial
        self._reglas: list[ReglaBase] = []
        self._indice_reglas: dict[str, ReglaBase] = {}
        self._historial: list[dict[str, object]] = []

    @property
    def reglas(self) -> list[ReglaBase]:
        return list(self._reglas)

    @property
    def indice_reglas(self) -> dict[str, ReglaBase]:
        return dict(self._indice_reglas)

    @property
    def historial(self) -> list[dict[str, object]]:
        return list(self._historial)

    def agregar_regla(self, regla: ReglaBase) -> None:
        if not isinstance(regla, ReglaBase):
            raise ErrorReglas("La regla debe heredar de ReglaBase.", campo="regla")
        self._reglas.append(regla)
        self._indice_reglas[regla.codigo] = regla

    def obtener_regla(self, codigo: str) -> ReglaBase | None:
        return self._indice_reglas.get(codigo.strip().upper())

    def _construir_regla_desde_dict(self, item: dict[str, object]) -> ReglaBase:
        if not isinstance(item, dict):
            raise ErrorReglas("Cada regla debe ser un objeto/fila válido.", campo="reglas")

        tipo = str(item.get("tipo", "contenido")).strip().lower()
        codigo = str(item.get("codigo", "")).strip()
        prioridad = str(item.get("prioridad", "MEDIA")).strip()
        seccion = str(item.get("seccion", "General")).strip()
        texto_requerido = str(item.get("texto_requerido", "")).strip()

        activa_raw = item.get("activa", True)
        if isinstance(activa_raw, str):
            activa = activa_raw.strip().lower() in {"true", "1", "si", "sí", "yes"}
        else:
            activa = bool(activa_raw)

        if tipo == "umbral_fecha":
            umbral_raw = item.get("umbral_minimo", 0.0)
            if umbral_raw is None or str(umbral_raw).strip() == "":
                raise ErrorReglas(
                    "Las reglas de tipo 'umbral_fecha' requieren 'umbral_minimo'.",
                    campo="umbral_minimo",
                )
            try:
                umbral = float(str(umbral_raw).replace(",", "."))
            except ValueError as exc:
                raise ErrorReglas(
                    f"Valor de 'umbral_minimo' no numérico: {umbral_raw}",
                    campo="umbral_minimo",
                ) from exc

            validar_mes_raw = item.get("validar_mes_actual", True)
            if isinstance(validar_mes_raw, str):
                validar_mes = validar_mes_raw.strip().lower() in {"true", "1", "si", "sí", "yes"}
            else:
                validar_mes = bool(validar_mes_raw)

            return ReglaUmbralFecha(
                codigo=codigo,
                prioridad=prioridad,
                seccion=seccion,
                texto_requerido=texto_requerido,
                umbral_minimo=umbral,
                validar_mes_actual=validar_mes,
                activa=activa,
            )

        if tipo == "contenido":
            return ReglaContenido(
                codigo=codigo,
                prioridad=prioridad,
                seccion=seccion,
                texto_requerido=texto_requerido,
                activa=activa,
            )

        raise ErrorReglas(f"Tipo de regla desconocido: '{tipo}'.", campo="tipo")

    def cargar_reglas_json(self, ruta_archivo: str) -> int:
        ruta = Path(ruta_archivo)
        if not ruta.exists():
            raise ErrorReglas(f"No se encontró el archivo de reglas '{ruta_archivo}'.", campo="archivo")

        try:
            with ruta.open("r", encoding="utf-8-sig") as archivo:
                contenido = json.load(archivo)
        except Exception as exc:
            raise ErrorReglas(f"Error al leer JSON de reglas: {exc}", campo="json") from exc

        if not isinstance(contenido, dict) or not isinstance(contenido.get("reglas"), list):
            raise ErrorReglas("El JSON debe contener una clave 'reglas' con una lista.", campo="reglas")

        self._reglas.clear()
        self._indice_reglas.clear()

        for item in contenido["reglas"]:
            regla = self._construir_regla_desde_dict(item)
            self.agregar_regla(regla)

        return len(self._reglas)

    def cargar_reglas_excel(self, ruta_archivo: str, hoja: str | None = None) -> int:
        ruta = Path(ruta_archivo)
        if not ruta.exists():
            raise ErrorReglas(f"No se encontró el Excel de reglas '{ruta_archivo}'.", campo="archivo")

        try:
            wb = load_workbook(filename=str(ruta), data_only=True)
            ws = wb[hoja] if hoja and hoja in wb.sheetnames else wb.active
            filas = list(ws.iter_rows(values_only=True))
        except Exception as exc:
            raise ErrorReglas(f"Error al leer Excel de reglas: {exc}", campo="excel") from exc

        if len(filas) < 2:
            raise ErrorReglas("El Excel de reglas debe tener encabezados y al menos una fila.", campo="excel")

        encabezados = [str(col).strip().lower() if col is not None else "" for col in filas[0]]
        self._reglas.clear()
        self._indice_reglas.clear()

        for fila in filas[1:]:
            if all(celda is None or str(celda).strip() == "" for celda in fila):
                continue
            item = {encabezados[i]: fila[i] for i in range(len(encabezados)) if encabezados[i]}
            regla = self._construir_regla_desde_dict(item)
            self.agregar_regla(regla)

        return len(self._reglas)

    def reglas_ordenadas_por_prioridad(self) -> list[ReglaBase]:
        return sorted(
            self._reglas,
            key=lambda r: ORDEN_PRIORIDAD.get(r.prioridad, 99),
        )

    def auditar_informe(
        self,
        informe: InformeDocx,
        motor: MotorValidacionPython | None = None,
        fecha_ref: date | None = None,
    ) -> list[Hallazgo]:
        if not isinstance(informe, InformeDocx):
            raise ErrorAuditoria("El objeto 'informe' debe ser una instancia de InformeDocx.")

        motor_activo = motor or MotorValidacionPython()
        referencia = fecha_ref or date.today()
        informe.limpiar_hallazgos()

        for regla in self.reglas_ordenadas_por_prioridad():
            hallazgos_regla = motor_activo.ejecutar_regla(regla, informe, referencia)
            informe.agregar_hallazgos(hallazgos_regla)

        return informe.hallazgos

    def registrar_en_historial(self, informe: InformeDocx, fecha_ref: date | None = None) -> dict[str, object]:
        referencia = fecha_ref or date.today()
        hallazgos_dict = [h.a_diccionario() for h in informe.hallazgos]
        evento: dict[str, object] = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "fecha_referencia": referencia.isoformat(),
            "archivo": informe.ruta_archivo,
            "total_hallazgos": len(hallazgos_dict),
            "estado": "APROBADO" if len(hallazgos_dict) == 0 else "CON_HALLAZGOS",
            "hallazgos": hallazgos_dict,
        }
        self._historial.append(evento)
        self.guardar_historial_json()
        return evento

    def guardar_historial_json(self, ruta_destino: str | None = None) -> str:
        destino = Path(ruta_destino or self.ruta_historial)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with destino.open("w", encoding="utf-8") as archivo:
            json.dump(self._historial, archivo, indent=2, ensure_ascii=False)
        return str(destino)

    def cargar_historial_json(self, ruta_origen: str | None = None) -> list[dict[str, object]]:
        origen = Path(ruta_origen or self.ruta_historial)
        if not origen.exists():
            self._historial = []
            return []
        try:
            with origen.open("r", encoding="utf-8") as archivo:
                datos = json.load(archivo)
        except Exception as exc:
            raise ErrorAuditoria(f"Error al cargar historial JSON: {exc}") from exc

        if not isinstance(datos, list):
            raise ErrorAuditoria("El archivo de historial JSON debe contener una lista.")
        self._historial = datos
        return self.historial

    def exportar_hallazgos_excel(self, informe: InformeDocx, ruta_xlsx: str) -> str:
        destino = Path(ruta_xlsx)
        destino.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        ws = wb.active
        ws.title = "Hallazgos"
        ws.append(["Codigo Regla", "Prioridad", "Seccion", "Detalle", "Revisiones", "Max Revisiones"])
        for h in informe.hallazgos:
            ws.append([h.codigo_regla, h.prioridad, h.seccion, h.detalle, h.revisiones, h.max_revisiones])
        wb.save(str(destino))
        return str(destino)


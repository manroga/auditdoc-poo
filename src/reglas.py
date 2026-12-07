from __future__ import annotations

from datetime import date
import re
from typing import TYPE_CHECKING

from src.abstracciones import ReglaBase
from src.excepciones import ErrorAuditoria, ErrorReglas

if TYPE_CHECKING:
    from src.entidades import Hallazgo, InformeDocx


class ReglaContenido(ReglaBase):
    """Nivel 2 de herencia: valida la presencia de un texto o sección requerida."""

    def __init__(
        self,
        codigo: str,
        prioridad: str,
        seccion: str,
        texto_requerido: str,
        activa: bool = True,
    ) -> None:
        self._texto_requerido: str = ""
        super().__init__(codigo=codigo, prioridad=prioridad, seccion=seccion, activa=activa)
        self.texto_requerido = texto_requerido

    @property
    def texto_requerido(self) -> str:
        return self._texto_requerido

    @texto_requerido.setter
    def texto_requerido(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas(
                "El texto requerido no puede estar vacío.",
                campo="texto_requerido",
            )
        self._texto_requerido = valor.strip()

    def evaluar(self, informe: InformeDocx, fecha_ref: date) -> list[Hallazgo]:
        from src.entidades import Hallazgo

        if not self.activa:
            return []

        try:
            texto = informe.obtener_texto_seccion(self.seccion)
        except Exception as exc:
            raise ErrorAuditoria(
                f"No se pudo leer la sección '{self.seccion}': {exc}",
                codigo_regla=self.codigo,
            ) from exc

        if self._texto_requerido.lower() not in texto.lower():
            return [
                Hallazgo(
                    codigo_regla=self.codigo,
                    prioridad=self.prioridad,
                    seccion=self.seccion,
                    detalle=f"Falta el contenido obligatorio '{self._texto_requerido}' en '{self.seccion}'.",
                    max_revisiones=2,
                )
            ]
        return []


class ReglaUmbralFecha(ReglaContenido):
    """Nivel 3 de herencia: valida umbrales numéricos/porcentuales y fechas del mes en curso."""

    def __init__(
        self,
        codigo: str,
        prioridad: str,
        seccion: str,
        texto_requerido: str,
        umbral_minimo: float,
        validar_mes_actual: bool = True,
        activa: bool = True,
    ) -> None:
        self._umbral_minimo: float = 0.0
        self._validar_mes_actual: bool = True
        super().__init__(
            codigo=codigo,
            prioridad=prioridad,
            seccion=seccion,
            texto_requerido=texto_requerido,
            activa=activa,
        )
        self.umbral_minimo = umbral_minimo
        self.validar_mes_actual = validar_mes_actual

    @property
    def umbral_minimo(self) -> float:
        return self._umbral_minimo

    @umbral_minimo.setter
    def umbral_minimo(self, valor: float) -> None:
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ErrorReglas("El umbral mínimo debe ser numérico.", campo="umbral_minimo")
        numero = float(valor)
        if numero < 0.0 or numero > 100.0:
            raise ErrorReglas(
                "El umbral mínimo debe estar entre 0 y 100.",
                campo="umbral_minimo",
            )
        self._umbral_minimo = numero

    @property
    def validar_mes_actual(self) -> bool:
        return self._validar_mes_actual

    @validar_mes_actual.setter
    def validar_mes_actual(self, valor: bool) -> None:
        if not isinstance(valor, bool):
            raise ErrorReglas(
                "El indicador 'validar_mes_actual' debe ser booleano.",
                campo="validar_mes_actual",
            )
        self._validar_mes_actual = valor

    def _extraer_valores_porcentaje(self, texto: str) -> list[float]:
        matches = re.findall(r"(\d+(?:[.,]\d+)?)\s*%", texto)
        valores: list[float] = []
        for match in matches:
            valores.append(float(match.replace(",", ".")))
        return valores

    def _tiene_fecha_mes_actual(self, texto: str, fecha_ref: date) -> bool:
        anio = fecha_ref.year
        mes = f"{fecha_ref.month:02d}"
        mes_sin_cero = str(fecha_ref.month)

        patrones = [
            rf"\b{anio}[-/]{mes}(?:[-/]\d{{1,2}})?\b",
            rf"\b\d{{1,2}}[-/]{mes}[-/]{anio}\b",
            rf"\b{mes}[-/]{anio}\b",
            rf"\b{mes_sin_cero}/{anio}\b",
        ]
        return any(re.search(patron, texto) for patron in patrones)

    # Polimorfismo: sobrescribe evaluar() desde ReglaContenido / ReglaBase
    def evaluar(self, informe: InformeDocx, fecha_ref: date) -> list[Hallazgo]:
        from src.entidades import Hallazgo

        hallazgos = super().evaluar(informe, fecha_ref)
        if not self.activa:
            return hallazgos

        texto = informe.obtener_texto_seccion(self.seccion)

        porcentajes = self._extraer_valores_porcentaje(texto)
        if porcentajes:
            max_valor = max(porcentajes)
            if max_valor < self._umbral_minimo:
                hallazgos.append(
                    Hallazgo(
                        codigo_regla=self.codigo,
                        prioridad=self.prioridad,
                        seccion=self.seccion,
                        detalle=(
                            f"Valor detectado ({max_valor}%) inferior al umbral mínimo "
                            f"requerido ({self._umbral_minimo}%)."
                        ),
                        max_revisiones=3,
                    )
                )
        else:
            hallazgos.append(
                Hallazgo(
                    codigo_regla=self.codigo,
                    prioridad=self.prioridad,
                    seccion=self.seccion,
                    detalle=(
                        f"No se encontró ningún valor porcentual para comparar contra el "
                        f"umbral mínimo ({self._umbral_minimo}%)."
                    ),
                    max_revisiones=3,
                )
            )

        if self._validar_mes_actual and not self._tiene_fecha_mes_actual(texto, fecha_ref):
            periodo_esperado = f"{fecha_ref.year}-{fecha_ref.month:02d}"
            hallazgos.append(
                Hallazgo(
                    codigo_regla=self.codigo,
                    prioridad=self.prioridad,
                    seccion=self.seccion,
                    detalle=f"No se encontró fecha correspondiente al mes en curso ({periodo_esperado}).",
                    max_revisiones=3,
                )
            )

        return hallazgos

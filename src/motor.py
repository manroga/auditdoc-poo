from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from src.abstracciones import ReglaBase
from src.excepciones import ErrorAuditoria, ErrorReglas

if TYPE_CHECKING:
    from src.entidades import Hallazgo, InformeDocx


class MotorValidacionPython:
    """Ejecuta reglas de validación en Python puro mediante invocación polimórfica."""

    def ejecutar_regla(
        self,
        regla: ReglaBase,
        informe: InformeDocx,
        fecha_ref: date,
    ) -> list[Hallazgo]:
        if not isinstance(regla, ReglaBase):
            raise ErrorAuditoria("El objeto recibido no es una instancia válida de ReglaBase.")

        try:
            # Invocación polimórfica desde la referencia de la clase base ReglaBase
            return regla.evaluar(informe, fecha_ref)
        except (ErrorReglas, ErrorAuditoria):
            raise
        except Exception as exc:
            raise ErrorAuditoria(
                f"Fallo inesperado al evaluar el documento: {exc}",
                codigo_regla=regla.codigo,
            ) from exc

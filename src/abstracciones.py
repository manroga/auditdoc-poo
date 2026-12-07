from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING

from src.excepciones import ErrorReglas

if TYPE_CHECKING:
    from src.entidades import Hallazgo, InformeDocx


PRIORIDADES_VALIDAS = {"BAJA", "MEDIA", "ALTA", "PRIORITARIA"}


class Auditable(ABC):
    """Interfaz que define el contrato obligatorio para cualquier elemento auditable."""

    @abstractmethod
    def evaluar(self, informe: InformeDocx, fecha_ref: date) -> list[Hallazgo]:
        """Evalúa un documento respecto a una fecha de referencia y retorna los hallazgos."""
        raise NotImplementedError


class ReglaBase(Auditable, ABC):
    """Clase abstracta base para reglas de auditoría determinista en Python puro."""

    def __init__(
        self,
        codigo: str,
        prioridad: str,
        seccion: str,
        activa: bool = True,
    ) -> None:
        self._codigo: str = ""
        self._prioridad: str = ""
        self._seccion: str = ""
        self._activa: bool = True

        self.codigo = codigo
        self.prioridad = prioridad
        self.seccion = seccion
        self.activa = activa

    @property
    def codigo(self) -> str:
        return self._codigo

    @codigo.setter
    def codigo(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas("El código de la regla es obligatorio y debe ser texto.", campo="codigo")
        self._codigo = valor.strip().upper()

    @property
    def prioridad(self) -> str:
        return self._prioridad

    @prioridad.setter
    def prioridad(self, valor: str) -> None:
        if not isinstance(valor, str):
            raise ErrorReglas("La prioridad debe ser una cadena de texto.", campo="prioridad")
        normalizada = valor.strip().upper()
        if normalizada not in PRIORIDADES_VALIDAS:
            raise ErrorReglas(
                f"Prioridad '{valor}' no permitida. Use: {', '.join(sorted(PRIORIDADES_VALIDAS))}.",
                campo="prioridad",
            )
        self._prioridad = normalizada

    @property
    def seccion(self) -> str:
        return self._seccion

    @seccion.setter
    def seccion(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ErrorReglas("La sección objetivo no puede estar vacía.", campo="seccion")
        self._seccion = valor.strip()

    @property
    def activa(self) -> bool:
        return self._activa

    @activa.setter
    def activa(self, valor: bool) -> None:
        if not isinstance(valor, bool):
            raise ErrorReglas("El estado 'activa' debe ser booleano (True/False).", campo="activa")
        self._activa = valor

    @abstractmethod
    def evaluar(self, informe: InformeDocx, fecha_ref: date) -> list[Hallazgo]:
        """Cada subclase concreta define cómo audita el documento."""
        raise NotImplementedError

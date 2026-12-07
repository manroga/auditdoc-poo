class ErrorReglas(Exception):
    """Se lanza cuando hay fallos al cargar, parsear o validar reglas de auditoría."""

    def __init__(self, mensaje: str, campo: str | None = None):
        self.campo = campo
        detalle = f"[{campo}] {mensaje}" if campo else mensaje
        super().__init__(detalle)
        self.mensaje = detalle


class ErrorAuditoria(Exception):
    """Se lanza cuando ocurre un error al leer el .docx, ejecutar reglas o exceder revisiones."""

    def __init__(self, mensaje: str, codigo_regla: str | None = None):
        self.codigo_regla = codigo_regla
        detalle = f"(Regla {codigo_regla}) {mensaje}" if codigo_regla else mensaje
        super().__init__(detalle)
        self.mensaje = detalle

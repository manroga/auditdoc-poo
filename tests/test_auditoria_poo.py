from __future__ import annotations

from datetime import date
from pathlib import Path
import tempfile
import unittest

from docx import Document

from src.abstracciones import ReglaBase
from src.entidades import Hallazgo, InformeDocx
from src.excepciones import ErrorAuditoria, ErrorReglas
from src.gestor import GestorAuditoria
from src.motor import MotorValidacionPython
from src.reglas import ReglaContenido, ReglaUmbralFecha


class TestAuditDocPOO(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base_path = Path(self.temp_dir.name)
        self.ruta_docx = self.base_path / "informe_prueba.docx"
        self.ruta_historial = self.base_path / "historial.json"

        doc = Document()
        doc.add_heading("Resumen Ejecutivo", level=1)
        doc.add_paragraph("Resumen Ejecutivo del periodo 2026-12.")

        doc.add_heading("Alcance", level=1)
        doc.add_paragraph("Alcance del servicio cubierto en el mes.")

        doc.add_heading("Riesgos", level=1)
        doc.add_paragraph("Sin bloque de matriz en esta sección para provocar hallazgo.")

        doc.add_heading("Cambios", level=1)
        doc.add_paragraph("Control de cambios aprobado.")

        doc.add_heading("Capacidad", level=1)
        doc.add_paragraph("Capacidad operativa dentro de parámetros.")

        doc.add_heading("Observaciones", level=1)
        doc.add_paragraph("Observaciones generales registradas.")

        doc.add_heading("Indicadores", level=1)
        doc.add_paragraph("Disponibilidad: 99.5% en fecha 2026-12-07.")

        doc.add_heading("Cumplimiento", level=1)
        doc.add_paragraph("Cumplimiento: 92.0% en fecha 2026-12-07.")

        doc.add_heading("Continuidad", level=1)
        doc.add_paragraph("Pruebas de continuidad: 96% con fecha 2026-12-07.")

        doc.add_heading("Mejora Continua", level=1)
        doc.add_paragraph("Plan de mejora con 85% de avance.")

        doc.save(str(self.ruta_docx))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_01_diez_reglas_y_polimorfismo_sobre_docx(self) -> None:
        gestor = GestorAuditoria(ruta_historial=str(self.ruta_historial))
        total_reglas = gestor.cargar_reglas_json("data/reglas_ejemplo.json")
        self.assertEqual(total_reglas, 10)
        self.assertEqual(len(gestor.indice_reglas), 10)

        for regla in gestor.reglas:
            self.assertIsInstance(regla, ReglaBase)

        informe = InformeDocx(str(self.ruta_docx))
        motor = MotorValidacionPython()
        hallazgos = gestor.auditar_informe(informe, motor=motor, fecha_ref=date(2026, 12, 7))

        # En el documento de prueba fallan R-03 (falta 'Matriz de riesgos') y R-08 (92.0% < 95.0%)
        codigos = [h.codigo_regla for h in hallazgos]
        self.assertIn("R-03", codigos)
        self.assertIn("R-08", codigos)
        self.assertNotIn("R-01", codigos)
        self.assertNotIn("R-07", codigos)

        # Verifica orden por prioridad: PRIORITARIA / ALTA antes que MEDIA / BAJA
        self.assertEqual(hallazgos[0].prioridad, "ALTA")

    def test_02_encapsulamiento_y_excepciones_personalizadas(self) -> None:
        with self.assertRaises(ErrorReglas):
            ReglaContenido("R-BAD", "INVALIDA", "General", "Texto")

        with self.assertRaises(ErrorReglas):
            ReglaUmbralFecha("R-UMBRAL", "ALTA", "General", "Texto", umbral_minimo=150.0)

        with self.assertRaises(ErrorAuditoria):
            InformeDocx(str(self.base_path / "no_existe.docx"))

    def test_03_limite_revisiones_hallazgo_y_persistencia_historial(self) -> None:
        hallazgo = Hallazgo("R-03", "ALTA", "Riesgos", "Falta matriz", max_revisiones=2)
        self.assertEqual(hallazgo.registrar_revision(), 1)
        self.assertEqual(hallazgo.registrar_revision(), 2)
        with self.assertRaises(ErrorAuditoria):
            hallazgo.registrar_revision()

        gestor = GestorAuditoria(ruta_historial=str(self.ruta_historial))
        gestor.cargar_reglas_json("data/reglas_ejemplo.json")
        informe = InformeDocx(str(self.ruta_docx))
        gestor.auditar_informe(informe, fecha_ref=date(2026, 12, 7))
        gestor.registrar_en_historial(informe, fecha_ref=date(2026, 12, 7))

        gestor_recargado = GestorAuditoria(ruta_historial=str(self.ruta_historial))
        historial = gestor_recargado.cargar_historial_json()
        self.assertEqual(len(historial), 1)
        self.assertEqual(historial[0]["estado"], "CON_HALLAZGOS")


if __name__ == "__main__":
    unittest.main()


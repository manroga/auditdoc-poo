from __future__ import annotations

from datetime import date
from pathlib import Path

from src.entidades import InformeDocx
from src.excepciones import ErrorAuditoria, ErrorReglas
from src.gestor import GestorAuditoria
from src.motor import MotorValidacionPython


def _leer_fecha_referencia() -> date:
    """Permite usar la fecha actual o ingresar una fecha YYYY-MM-DD para pruebas deterministas."""
    entrada = input(f"Fecha de referencia [Enter para hoy {date.today().isoformat()}]: ").strip()
    if not entrada:
        return date.today()
    try:
        return date.fromisoformat(entrada)
    except ValueError as exc:
        raise ErrorAuditoria(f"Formato de fecha inválido '{entrada}'. Use YYYY-MM-DD.") from exc


def _mostrar_hallazgos(informe: InformeDocx, prioridad: str | None = None, seccion: str | None = None) -> None:
    hallazgos = informe.hallazgos
    if prioridad:
        p_norm = prioridad.strip().upper()
        hallazgos = [h for h in hallazgos if h.prioridad == p_norm]
    if seccion:
        s_norm = seccion.strip().lower()
        hallazgos = [h for h in hallazgos if s_norm in h.seccion.lower()]

    if not hallazgos:
        print("\nNo hay hallazgos que coincidan con el filtro indicado.")
        return

    print(f"\n--- Hallazgos encontrados ({len(hallazgos)}) ---")
    for idx, h in enumerate(hallazgos, start=1):
        print(
            f"{idx}. [{h.prioridad}] Regla: {h.codigo_regla} | Sección: {h.seccion} "
            f"| Revisiones: {h.revisiones}/{h.max_revisiones}\n"
            f"   Detalle: {h.detalle}"
        )


def ejecutar_menu() -> None:
    gestor = GestorAuditoria(ruta_historial="data/historial_auditorias.json")
    motor = MotorValidacionPython()
    informe_actual: InformeDocx | None = None

    # Carga previa del historial si existe (RF-05)
    try:
        gestor.cargar_historial_json()
    except ErrorAuditoria as exc:
        print(f"Aviso al cargar historial previo: {exc}")

    while True:
        reglas_cargadas = len(gestor.reglas)
        doc_cargado = informe_actual.ruta_archivo if informe_actual else "Ninguno"

        print("\n==========================================")
        print("        AUDITDOC - MENU PRINCIPAL         ")
        print("==========================================")
        print(f"Reglas cargadas: {reglas_cargadas} | Documento: {doc_cargado}")
        print("1. Cargar reglas desde archivo (JSON o XLSX) [RF-01]")
        print("2. Cargar documento .docx para auditar [RF-02]")
        print("3. Ejecutar auditoría determinista [RF-03]")
        print("4. Ver hallazgos y registrar revisión [RF-04]")
        print("5. Consultar historial de auditorías [RF-05]")
        print("6. Filtrar y exportar resumen de hallazgos [RF-07]")
        print("0. Salir [RF-06]")
        print("------------------------------------------")

        opcion = input("Seleccione una opción: ").strip()

        try:
            if opcion == "1":
                ruta = input("Ruta del archivo de reglas (.json o .xlsx): ").strip().strip('"')
                extension = Path(ruta).suffix.lower()
                if extension == ".json":
                    total = gestor.cargar_reglas_json(ruta)
                elif extension in {".xlsx", ".xlsm"}:
                    hoja = input("Nombre de hoja [Enter para hoja activa]: ").strip() or None
                    total = gestor.cargar_reglas_excel(ruta, hoja=hoja)
                else:
                    raise ErrorReglas("Formato no soportado. Use un archivo .json o .xlsx.", campo="archivo")
                print(f"Se cargaron y validaron {total} reglas correctamente.")

            elif opcion == "2":
                ruta_docx = input("Ruta del archivo .docx: ").strip().strip('"')
                informe_actual = InformeDocx(ruta_docx)
                print(
                    f"Documento cargado: {informe_actual.ruta_archivo} "
                    f"({len(informe_actual.secciones)} secciones detectadas)."
                )

            elif opcion == "3":
                if informe_actual is None:
                    raise ErrorAuditoria("Primero debe cargar un documento .docx (opción 2).")
                if not gestor.reglas:
                    raise ErrorAuditoria("Primero debe cargar reglas de auditoría (opción 1).")

                fecha_ref = _leer_fecha_referencia()
                hallazgos = gestor.auditar_informe(informe_actual, motor=motor, fecha_ref=fecha_ref)
                evento = gestor.registrar_en_historial(informe_actual, fecha_ref=fecha_ref)
                print(
                    f"Auditoría completada. Estado: {evento['estado']} | "
                    f"Total hallazgos: {len(hallazgos)}"
                )
                _mostrar_hallazgos(informe_actual)

            elif opcion == "4":
                if informe_actual is None:
                    raise ErrorAuditoria("No hay un documento auditado en sesión.")
                _mostrar_hallazgos(informe_actual)
                if informe_actual.hallazgos:
                    resp = input("\n¿Desea registrar una revisión en algún hallazgo? (s/n): ").strip().lower()
                    if resp == "s":
                        nro = int(input("Número de hallazgo a revisar: ").strip())
                        if nro < 1 or nro > len(informe_actual.hallazgos):
                            raise ErrorAuditoria("Número de hallazgo fuera de rango.")
                        hallazgo_sel = informe_actual.hallazgos[nro - 1]
                        nueva_rev = hallazgo_sel.registrar_revision()
                        print(
                            f"Revisión registrada ({nueva_rev}/{hallazgo_sel.max_revisiones}) "
                            f"para regla {hallazgo_sel.codigo_regla}."
                        )

            elif opcion == "5":
                eventos = gestor.historial
                if not eventos:
                    print("\nNo hay registros en el historial.")
                else:
                    print(f"\n--- Historial de auditorías ({len(eventos)}) ---")
                    for i, ev in enumerate(eventos, start=1):
                        print(
                            f"{i}. [{ev.get('timestamp')}] {ev.get('archivo')} | "
                            f"Estado: {ev.get('estado')} | Hallazgos: {ev.get('total_hallazgos')}"
                        )

            elif opcion == "6":
                if informe_actual is None:
                    raise ErrorAuditoria("No hay un documento auditado para filtrar o exportar.")
                filtro_prio = input("Filtrar por prioridad (PRIORITARIA/ALTA/MEDIA/BAJA o Enter): ").strip() or None
                filtro_sec = input("Filtrar por sección o parte del nombre (o Enter): ").strip() or None
                _mostrar_hallazgos(informe_actual, prioridad=filtro_prio, seccion=filtro_sec)

                exportar = input("\n¿Exportar hallazgos actuales a Excel (.xlsx)? (s/n): ").strip().lower()
                if exportar == "s":
                    salida = input("Ruta de salida [Enter para data/resumen_hallazgos.xlsx]: ").strip().strip('"')
                    ruta_xlsx = salida or "data/resumen_hallazgos.xlsx"
                    guardado = gestor.exportar_hallazgos_excel(informe_actual, ruta_xlsx)
                    print(f"Resumen exportado en: {guardado}")

            elif opcion == "0":
                print("Saliendo de AuditDoc. ¡Hasta pronto!")
                break

            else:
                print("Opción no válida. Intente nuevamente.")

        except (ErrorReglas, ErrorAuditoria) as err:
            print(f"\n[Error controlado]: {err}")
        except ValueError as err:
            print(f"\n[Entrada inválida]: {err}")


if __name__ == "__main__":
    ejecutar_menu()

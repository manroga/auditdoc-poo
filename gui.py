from __future__ import annotations

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.entidades import InformeDocx
from src.excepciones import ErrorAuditoria, ErrorReglas
from src.gestor import GestorAuditoria
from src.motor import MotorValidacionPython


class AuditDocGUI(tk.Tk):
    """Interfaz gráfica Tkinter desacoplada para operar el motor POO AuditDoc."""

    def __init__(self) -> None:
        super().__init__()
        self.title("AuditDoc - Validador Determinista de Documentos .docx (POO)")
        self.geometry("1040x680")
        self.minsize(920, 600)

        self.gestor = GestorAuditoria(ruta_historial="data/historial_auditorias.json")
        self.motor = MotorValidacionPython()
        self.informe_actual: InformeDocx | None = None

        self.var_ruta_reglas = tk.StringVar()
        self.var_ruta_docx = tk.StringVar()
        self.var_fecha_ref = tk.StringVar(value=date.today().isoformat())
        self.var_filtro_prioridad = tk.StringVar(value="TODAS")
        self.var_filtro_seccion = tk.StringVar()
        self.var_estado = tk.StringVar(value="Listo. Cargue un archivo de reglas y un documento .docx.")

        self._construir_interfaz()
        self._cargar_historial_inicial()

    def _construir_interfaz(self) -> None:
        contenedor = ttk.Frame(self, padding=12)
        contenedor.pack(fill=tk.BOTH, expand=True)

        # Sección 1: Carga de reglas y documento (RF-01 y RF-02)
        marco_archivos = ttk.LabelFrame(contenedor, text="1. Configuración de Reglas y Documento (.docx)", padding=10)
        marco_archivos.pack(fill=tk.X, pady=(0, 8))
        marco_archivos.columnconfigure(1, weight=1)

        ttk.Label(marco_archivos, text="Archivo de reglas (.json / .xlsx):").grid(row=0, column=0, sticky=tk.W, padx=(0, 8), pady=3)
        ttk.Entry(marco_archivos, textvariable=self.var_ruta_reglas).grid(row=0, column=1, sticky=tk.EW, pady=3)
        ttk.Button(marco_archivos, text="Seleccionar y Cargar...", command=self._accion_cargar_reglas).grid(row=0, column=2, padx=(8, 0), pady=3)

        ttk.Label(marco_archivos, text="Documento a auditar (.docx):").grid(row=1, column=0, sticky=tk.W, padx=(0, 8), pady=3)
        ttk.Entry(marco_archivos, textvariable=self.var_ruta_docx).grid(row=1, column=1, sticky=tk.EW, pady=3)
        ttk.Button(marco_archivos, text="Seleccionar y Cargar...", command=self._accion_cargar_docx).grid(row=1, column=2, padx=(8, 0), pady=3)

        # Sección 2: Ejecución de auditoría (RF-03)
        marco_ejecucion = ttk.LabelFrame(contenedor, text="2. Ejecución de Auditoría Determinista", padding=10)
        marco_ejecucion.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(marco_ejecucion, text="Fecha de referencia (YYYY-MM-DD):").pack(side=tk.LEFT, padx=(0, 8))
        ttk.Entry(marco_ejecucion, textvariable=self.var_fecha_ref, width=14).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Button(marco_ejecucion, text="Ejecutar Auditoría", command=self._accion_ejecutar_auditoria).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(marco_ejecucion, text="Registrar Revisión en Hallazgo", command=self._accion_registrar_revision).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(marco_ejecucion, text="Exportar Resumen a Excel (.xlsx)", command=self._accion_exportar_excel).pack(side=tk.RIGHT)

        # Pestañas: Hallazgos actuales (RF-04 / RF-07) e Historial (RF-05)
        notebook = ttk.Notebook(contenedor)
        notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        tab_hallazgos = ttk.Frame(notebook, padding=8)
        tab_historial = ttk.Frame(notebook, padding=8)
        notebook.add(tab_hallazgos, text="Hallazgos del Documento")
        notebook.add(tab_historial, text="Historial de Auditorías")

        # Barra de filtros de hallazgos (RF-07)
        barra_filtros = ttk.Frame(tab_hallazgos)
        barra_filtros.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(barra_filtros, text="Prioridad:").pack(side=tk.LEFT, padx=(0, 6))
        combo_prio = ttk.Combobox(
            barra_filtros,
            textvariable=self.var_filtro_prioridad,
            values=["TODAS", "PRIORITARIA", "ALTA", "MEDIA", "BAJA"],
            state="readonly",
            width=14,
        )
        combo_prio.pack(side=tk.LEFT, padx=(0, 14))
        combo_prio.bind("<<ComboboxSelected>>", lambda _e: self._refrescar_tabla_hallazgos())

        ttk.Label(barra_filtros, text="Filtrar por sección:").pack(side=tk.LEFT, padx=(0, 6))
        entry_sec = ttk.Entry(barra_filtros, textvariable=self.var_filtro_seccion, width=26)
        entry_sec.pack(side=tk.LEFT, padx=(0, 8))
        entry_sec.bind("<KeyRelease>", lambda _e: self._refrescar_tabla_hallazgos())

        ttk.Button(barra_filtros, text="Limpiar filtros", command=self._limpiar_filtros).pack(side=tk.LEFT)

        # Tabla de hallazgos
        columnas_h = ("indice", "codigo", "prioridad", "seccion", "revisiones", "detalle")
        self.tabla_hallazgos = ttk.Treeview(tab_hallazgos, columns=columnas_h, show="headings", selectmode="browse")
        self.tabla_hallazgos.heading("indice", text="#")
        self.tabla_hallazgos.heading("codigo", text="Regla")
        self.tabla_hallazgos.heading("prioridad", text="Prioridad")
        self.tabla_hallazgos.heading("seccion", text="Sección")
        self.tabla_hallazgos.heading("revisiones", text="Revisiones")
        self.tabla_hallazgos.heading("detalle", text="Detalle del Hallazgo")

        self.tabla_hallazgos.column("indice", width=40, anchor=tk.CENTER)
        self.tabla_hallazgos.column("codigo", width=85, anchor=tk.CENTER)
        self.tabla_hallazgos.column("prioridad", width=105, anchor=tk.CENTER)
        self.tabla_hallazgos.column("seccion", width=160, anchor=tk.W)
        self.tabla_hallazgos.column("revisiones", width=95, anchor=tk.CENTER)
        self.tabla_hallazgos.column("detalle", width=460, anchor=tk.W)

        scroll_h = ttk.Scrollbar(tab_hallazgos, orient=tk.VERTICAL, command=self.tabla_hallazgos.yview)
        self.tabla_hallazgos.configure(yscrollcommand=scroll_h.set)
        self.tabla_hallazgos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_h.pack(side=tk.RIGHT, fill=tk.Y)

        # Pestaña Historial (RF-05)
        barra_hist = ttk.Frame(tab_historial)
        barra_hist.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(barra_hist, text="Recargar Historial JSON", command=self._cargar_historial_inicial).pack(side=tk.LEFT)

        columnas_hist = ("timestamp", "fecha_ref", "archivo", "estado", "total")
        self.tabla_historial = ttk.Treeview(tab_historial, columns=columnas_hist, show="headings")
        self.tabla_historial.heading("timestamp", text="Fecha / Hora Registro")
        self.tabla_historial.heading("fecha_ref", text="Fecha Ref.")
        self.tabla_historial.heading("archivo", text="Archivo Auditado")
        self.tabla_historial.heading("estado", text="Estado")
        self.tabla_historial.heading("total", text="Hallazgos")

        self.tabla_historial.column("timestamp", width=160, anchor=tk.CENTER)
        self.tabla_historial.column("fecha_ref", width=105, anchor=tk.CENTER)
        self.tabla_historial.column("archivo", width=420, anchor=tk.W)
        self.tabla_historial.column("estado", width=130, anchor=tk.CENTER)
        self.tabla_historial.column("total", width=90, anchor=tk.CENTER)

        scroll_hist = ttk.Scrollbar(tab_historial, orient=tk.VERTICAL, command=self.tabla_historial.yview)
        self.tabla_historial.configure(yscrollcommand=scroll_hist.set)
        self.tabla_historial.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_hist.pack(side=tk.RIGHT, fill=tk.Y)

        # Barra de estado inferior
        barra_estado = ttk.Label(contenedor, textvariable=self.var_estado, relief=tk.SUNKEN, anchor=tk.W, padding=(6, 4))
        barra_estado.pack(fill=tk.X)

    def _cargar_historial_inicial(self) -> None:
        try:
            eventos = self.gestor.cargar_historial_json()
            for item in self.tabla_historial.get_children():
                self.tabla_historial.delete(item)
            for ev in reversed(eventos):
                self.tabla_historial.insert(
                    "",
                    tk.END,
                    values=(
                        ev.get("timestamp", ""),
                        ev.get("fecha_referencia", ""),
                        ev.get("archivo", ""),
                        ev.get("estado", ""),
                        ev.get("total_hallazgos", 0),
                    ),
                )
        except ErrorAuditoria as exc:
            messagebox.showwarning("Historial", str(exc))

    def _accion_cargar_reglas(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo de reglas",
            filetypes=[("Reglas JSON o Excel", "*.json *.xlsx *.xlsm"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        try:
            ext = Path(ruta).suffix.lower()
            if ext == ".json":
                total = self.gestor.cargar_reglas_json(ruta)
            elif ext in {".xlsx", ".xlsm"}:
                total = self.gestor.cargar_reglas_excel(ruta)
            else:
                raise ErrorReglas("Formato no soportado. Use .json o .xlsx.", campo="archivo")

            self.var_ruta_reglas.set(ruta)
            self.var_estado.set(f"Reglas cargadas correctamente: {total} reglas activas.")
            messagebox.showinfo("Reglas cargadas", f"Se cargaron y validaron {total} reglas.")
        except ErrorReglas as exc:
            messagebox.showerror("Error en reglas", str(exc))

    def _accion_cargar_docx(self) -> None:
        ruta = filedialog.askopenfilename(
            title="Seleccionar documento Word (.docx)",
            filetypes=[("Documentos Word", "*.docx"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        try:
            self.informe_actual = InformeDocx(ruta)
            self.var_ruta_docx.set(ruta)
            self._refrescar_tabla_hallazgos()
            self.var_estado.set(
                f"Documento cargado: {Path(ruta).name} ({len(self.informe_actual.secciones)} secciones detectadas)."
            )
        except ErrorAuditoria as exc:
            messagebox.showerror("Error al cargar .docx", str(exc))

    def _accion_ejecutar_auditoria(self) -> None:
        try:
            if self.informe_actual is None:
                raise ErrorAuditoria("Primero debe seleccionar y cargar un documento .docx.")
            if not self.gestor.reglas:
                raise ErrorAuditoria("Primero debe cargar un archivo de reglas (.json o .xlsx).")

            texto_fecha = self.var_fecha_ref.get().strip()
            try:
                fecha_ref = date.fromisoformat(texto_fecha) if texto_fecha else date.today()
            except ValueError as exc:
                raise ErrorAuditoria(f"Fecha de referencia inválida '{texto_fecha}'. Use YYYY-MM-DD.") from exc

            hallazgos = self.gestor.auditar_informe(self.informe_actual, motor=self.motor, fecha_ref=fecha_ref)
            evento = self.gestor.registrar_en_historial(self.informe_actual, fecha_ref=fecha_ref)
            self._refrescar_tabla_hallazgos()
            self._cargar_historial_inicial()

            self.var_estado.set(
                f"Auditoría completada | Estado: {evento['estado']} | Total hallazgos: {len(hallazgos)}"
            )
            messagebox.showinfo(
                "Auditoría completada",
                f"Estado: {evento['estado']}\nTotal de hallazgos: {len(hallazgos)}",
            )
        except (ErrorReglas, ErrorAuditoria) as exc:
            messagebox.showerror("Error en auditoría", str(exc))

    def _refrescar_tabla_hallazgos(self) -> None:
        for item in self.tabla_hallazgos.get_children():
            self.tabla_hallazgos.delete(item)

        if self.informe_actual is None:
            return

        prio_filtro = self.var_filtro_prioridad.get().strip().upper()
        sec_filtro = self.var_filtro_seccion.get().strip().lower()

        for idx, h in enumerate(self.informe_actual.hallazgos):
            if prio_filtro != "TODAS" and h.prioridad != prio_filtro:
                continue
            if sec_filtro and sec_filtro not in h.seccion.lower():
                continue

            self.tabla_hallazgos.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    idx + 1,
                    h.codigo_regla,
                    h.prioridad,
                    h.seccion,
                    f"{h.revisiones}/{h.max_revisiones}",
                    h.detalle,
                ),
            )

    def _limpiar_filtros(self) -> None:
        self.var_filtro_prioridad.set("TODAS")
        self.var_filtro_seccion.set("")
        self._refrescar_tabla_hallazgos()

    def _accion_registrar_revision(self) -> None:
        try:
            if self.informe_actual is None or not self.informe_actual.hallazgos:
                raise ErrorAuditoria("No hay hallazgos disponibles para registrar revisión.")

            seleccion = self.tabla_hallazgos.selection()
            if not seleccion:
                raise ErrorAuditoria("Seleccione un hallazgo en la tabla para registrar una revisión.")

            idx = int(seleccion[0])
            hallazgo = self.informe_actual.hallazgos[idx]
            nueva_rev = hallazgo.registrar_revision()
            self._refrescar_tabla_hallazgos()
            self.var_estado.set(
                f"Revisión registrada ({nueva_rev}/{hallazgo.max_revisiones}) en regla {hallazgo.codigo_regla}."
            )
        except ErrorAuditoria as exc:
            messagebox.showwarning("Control de revisiones", str(exc))

    def _accion_exportar_excel(self) -> None:
        try:
            if self.informe_actual is None:
                raise ErrorAuditoria("No hay un documento auditado para exportar.")

            ruta_salida = filedialog.asksaveasfilename(
                title="Guardar resumen de hallazgos en Excel",
                defaultextension=".xlsx",
                initialfile="resumen_hallazgos.xlsx",
                filetypes=[("Archivo Excel", "*.xlsx")],
            )
            if not ruta_salida:
                return

            guardado = self.gestor.exportar_hallazgos_excel(self.informe_actual, ruta_salida)
            self.var_estado.set(f"Resumen exportado en: {guardado}")
            messagebox.showinfo("Exportación exitosa", f"Archivo generado:\n{guardado}")
        except ErrorAuditoria as exc:
            messagebox.showerror("Error al exportar", str(exc))


if __name__ == "__main__":
    app = AuditDocGUI()
    app.mainloop()

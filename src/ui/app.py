"""Interfaz gráfica moderna de escritorio en CustomTkinter para SMC-Operaciones.

Diseño tipo Dashboard corporativo con navegación lateral, KPIs en tiempo real,
filtros dedicados por sección y formularios en ventanas modales estilizadas.
Compatible con Windows, Linux y macOS.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable, Optional

import customtkinter as ctk

from src.core.calculator import (
    calculate_operation_total_usd,
    calculate_proforma_totals,
    calculate_total_time,
)
from src.core.database import DatabaseManager
from src.core.excel_service import (
    export_operations_to_excel,
    generate_orden_compra_excel,
    generate_proforma_excel,
    import_operations_from_excel,
)
from src.core.models import (
    DuplicateOrdenCompraError,
    DuplicateProformaError,
    Operacion,
    OrdenCompraSummary,
    ProformaSummary,
    ValidationError,
)
from src.core.pdf_service import (
    generate_orden_compra_pdf,
    generate_proforma_pdf,
)

TERMINALES_IQQ = ["GIRA", "SITIO 1", "SITIO 2", "SITIO 3", "SITIO 4", "COMAP", "ESMAX", "COPEC"]
ESTADOS_OP = ["PENDIENTE", "AGENCIA", "FACTURA", "INTERNO"]
SERVICIOS_COMUNES = [
    "RECEPCIÓN",
    "DESPACHO",
    "REGIMEN UP",
    "REGIMEN OUT",
    "SHIPCHANDLER",
    "AMARRA",
    "DESAMARRA",
    "MANIOBRA ABORTADA",
    "RELEVO CONECTORES",
    "RELEVO L/M",
    "EMBARQUE DE ITO VETTING",
]

# Paleta de colores corporativa (Dashboard moderno marítimo)
COLOR_SIDEBAR = "#0F172A"
COLOR_SIDEBAR_HOVER = "#1E293B"
COLOR_PRIMARY = "#2563EB"
COLOR_PRIMARY_HOVER = "#1D4ED8"
COLOR_NAVY = "#1B365D"
COLOR_NAVY_HOVER = "#25477A"
COLOR_SUCCESS = "#10B981"
COLOR_SUCCESS_HOVER = "#059669"
COLOR_TEAL = "#0D9488"
COLOR_TEAL_HOVER = "#0F766E"
COLOR_AMBER = "#D97706"
COLOR_DANGER = "#EF4444"
COLOR_DANGER_HOVER = "#DC2626"
COLOR_SLATE_BTN = "#475569"
COLOR_SLATE_BTN_HOVER = "#334155"
COLOR_BG_MAIN = "#F1F5F9"
COLOR_CARD = "#FFFFFF"
COLOR_CARD_ALT = "#F8FAFC"
COLOR_BORDER = "#E2E8F0"
COLOR_TEXT_MAIN = "#0F172A"
COLOR_TEXT_MUTED = "#64748B"


def _mono_font_family() -> str:
    if sys.platform == "darwin":
        return "Menlo"
    if sys.platform.startswith("win"):
        return "Consolas"
    return "DejaVu Sans Mono"


def _tree_font_family() -> str:
    if sys.platform == "darwin":
        return "Helvetica"
    if sys.platform.startswith("win"):
        return "Segoe UI"
    return "DejaVu Sans"


# =============================================================================
# SISTEMA DE MODALES ESTILIZADOS ACORDES AL DISEÑO DE LA APP
# =============================================================================
class BaseSMCModal(ctk.CTkToplevel):
    """Ventana modal base centrada, con cabecera corporativa y tarjeta interior."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        subtitle: str = "",
        accent_color: str = COLOR_NAVY,
        width: int = 560,
        height: int = 420,
    ) -> None:
        super().__init__(parent)
        self.parent_app = parent
        self._modal_w = width
        self._modal_h = height

        self.title(title)
        self.configure(fg_color=COLOR_BG_MAIN)
        self.resizable(False, False)
        self.transient(parent)
        self.bind("<Escape>", lambda _e: self.destroy())

        # Cabecera corporativa del modal
        header = ctk.CTkFrame(self, fg_color=accent_color, corner_radius=0, height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text=title,
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#FFFFFF",
            anchor="w",
        ).pack(fill="x", padx=20, pady=(12, 0))

        if subtitle:
            ctk.CTkLabel(
                header,
                text=subtitle,
                font=ctk.CTkFont(size=11),
                text_color="#E2E8F0",
                anchor="w",
            ).pack(fill="x", padx=20, pady=(2, 8))

        # Pie de página fijo con botones
        self.footer_bar = ctk.CTkFrame(
            self, fg_color=COLOR_CARD, corner_radius=0, height=58, border_width=1, border_color=COLOR_BORDER
        )
        self.footer_bar.pack(fill="x", side="bottom")
        self.footer_bar.pack_propagate(False)

        # Contenedor principal con tarjeta limpia
        self.body_container = ctk.CTkFrame(
            self, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        self.body_container.pack(fill="both", expand=True, padx=16, pady=14)

        self._center_over_parent()
        self.after(40, self._finalize_modal)

    def _center_over_parent(self) -> None:
        self.update_idletasks()
        try:
            px = self.parent_app.winfo_rootx()
            py = self.parent_app.winfo_rooty()
            pw = self.parent_app.winfo_width()
            ph = self.parent_app.winfo_height()
            x = max(20, px + (pw - self._modal_w) // 2)
            y = max(20, py + (ph - self._modal_h) // 2)
        except Exception:
            x, y = 120, 80
        self.geometry(f"{self._modal_w}x{self._modal_h}+{x}+{y}")

    def _finalize_modal(self) -> None:
        try:
            self.lift()
            self.focus_force()
            self.grab_set()
        except Exception:
            pass


class SMCMessageDialog(BaseSMCModal):
    """Diálogo modal estilizado para alertas, confirmaciones y mensajes de éxito."""

    STYLES = {
        "info": ("ℹ️", COLOR_PRIMARY),
        "success": ("✅", COLOR_SUCCESS),
        "warning": ("⚠️", COLOR_AMBER),
        "error": ("❌", COLOR_DANGER),
        "confirm": ("❓", COLOR_NAVY),
    }

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        message: str,
        kind: str = "info",
        confirm_mode: bool = False,
        confirm_text: str = "Confirmar",
        cancel_text: str = "Cancelar",
        confirm_color: Optional[str] = None,
        extra_action_text: Optional[str] = None,
        extra_action_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        icon, default_color = self.STYLES.get(kind, ("ℹ️", COLOR_NAVY))
        header_color = confirm_color or default_color
        lines = max(3, message.count("\n") + (len(message) // 58) + 1)
        calc_h = min(460, max(235, 165 + lines * 20))

        super().__init__(
            parent=parent,
            title=f"{icon}  {title}",
            accent_color=header_color,
            width=490,
            height=calc_h,
        )
        self.result: bool = False

        ctk.CTkLabel(
            self.body_container,
            text=message,
            font=ctk.CTkFont(size=12),
            text_color=COLOR_TEXT_MAIN,
            justify="left",
            wraplength=425,
            anchor="nw",
        ).pack(fill="both", expand=True, padx=18, pady=16)

        if confirm_mode:
            ctk.CTkButton(
                self.footer_bar,
                text=confirm_text,
                width=145,
                height=34,
                corner_radius=8,
                fg_color=header_color,
                hover_color=COLOR_NAVY_HOVER if header_color == COLOR_NAVY else COLOR_DANGER_HOVER,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._on_confirm,
            ).pack(side="right", padx=(6, 16), pady=12)

            ctk.CTkButton(
                self.footer_bar,
                text=cancel_text,
                width=110,
                height=34,
                corner_radius=8,
                fg_color="#E2E8F0",
                hover_color="#CBD5E1",
                text_color=COLOR_TEXT_MAIN,
                font=ctk.CTkFont(size=12),
                command=self._on_cancel,
            ).pack(side="right", padx=6, pady=12)
        else:
            ctk.CTkButton(
                self.footer_bar,
                text="Aceptar",
                width=120,
                height=34,
                corner_radius=8,
                fg_color=header_color,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._on_confirm,
            ).pack(side="right", padx=(6, 16), pady=12)

            if extra_action_text and extra_action_callback:
                def _run_extra() -> None:
                    extra_action_callback()
                    self._on_confirm()

                ctk.CTkButton(
                    self.footer_bar,
                    text=extra_action_text,
                    width=205,
                    height=34,
                    corner_radius=8,
                    fg_color=COLOR_NAVY,
                    hover_color=COLOR_NAVY_HOVER,
                    font=ctk.CTkFont(size=12, weight="bold"),
                    command=_run_extra,
                ).pack(side="left", padx=16, pady=12)

    def _on_confirm(self) -> None:
        self.result = True
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = False
        self.destroy()


class OperacionFormModal(BaseSMCModal):
    """Modal moderno para agregar o editar una maniobra portuaria."""

    def __init__(
        self,
        parent: "SMCOperacionesApp",
        operacion: Optional[Operacion] = None,
        default_lancha: Optional[str] = None,
        on_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        self.app = parent
        self.db = parent.db
        self.operacion = operacion
        self.on_saved = on_saved
        is_edit = operacion is not None

        super().__init__(
            parent=parent,
            title="✏️  Editar Maniobra" if is_edit else "➕  Agregar Nueva Maniobra",
            subtitle=(
                f"Editando registro ID #{operacion.id} • Los totales se recalculan en vivo"
                if is_edit and operacion
                else "Completa los datos de la maniobra • Total Time y Tarifa USD se autocompletan"
            ),
            accent_color=COLOR_PRIMARY if is_edit else COLOR_SUCCESS,
            width=760,
            height=595,
        )

        clientes = [c.codigo_agencia for c in self.db.list_clientes()] or ["LBH"]
        lanchas = [l.nombre for l in self.db.list_lanchas()] or ["DOÑA RENATA", "BUCA LAUREL"]

        scroll = ctk.CTkScrollableFrame(self.body_container, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=10, pady=8)
        scroll.grid_columnconfigure(0, weight=1)
        scroll.grid_columnconfigure(1, weight=1)

        # Sección 1: Datos Operativos y Horario
        self._section_title(scroll, "1. Horario, Nave y Agencia", row=0)

        self.e_fecha = self._field_entry(scroll, "Fecha (YYYY-MM-DD) *", row=1, col=0)
        self.e_nave = self._field_entry(scroll, "Nombre de Nave *", row=1, col=1, placeholder="Ej. SHUN XING 17")

        time_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        time_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=4)
        for idx in range(3):
            time_frame.grid_columnconfigure(idx, weight=1)

        self.e_inicio = self._compact_entry(time_frame, "Hrs Inicio (HH:MM:SS) *", col=0)
        self.e_termino = self._compact_entry(time_frame, "Hrs Término (HH:MM:SS) *", col=1)
        self.e_tt = self._compact_entry(time_frame, "Total Time (Auto)", col=2)
        self.e_inicio.bind("<KeyRelease>", lambda _e: self._recalculate())
        self.e_termino.bind("<KeyRelease>", lambda _e: self._recalculate())

        self.cb_cliente = self._field_combo(
            scroll, "Agencia Cliente *", clientes, row=3, col=0, command=lambda _v: self._autofill_tariff()
        )
        self.cb_servicio = self._field_combo(
            scroll, "Tipo de Servicio *", SERVICIOS_COMUNES, row=3, col=1, command=lambda _v: self._autofill_tariff()
        )

        self.cb_terminal = self._field_combo(scroll, "Terminal Portuario", TERMINALES_IQQ, row=4, col=0)
        self.cb_lancha = self._field_combo(scroll, "Lancha Ejecutora *", lanchas, row=4, col=1)

        # Sección 2: Valorización USD
        self._section_title(scroll, "2. Valorización Comercial (USD)", row=5)

        money_frame = ctk.CTkFrame(
            scroll, fg_color=COLOR_CARD_ALT, corner_radius=8, border_width=1, border_color=COLOR_BORDER
        )
        money_frame.grid(row=6, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        for idx in range(3):
            money_frame.grid_columnconfigure(idx, weight=1)

        self.e_valor = self._compact_entry(money_frame, "Valor Base USD *", col=0, pad_y=8)
        self.e_extra = self._compact_entry(money_frame, "Extra / Recargo USD", col=1, pad_y=8)
        self.e_total = self._compact_entry(money_frame, "Total USD (Auto)", col=2, pad_y=8)
        self.e_valor.bind("<KeyRelease>", lambda _e: self._recalculate())
        self.e_extra.bind("<KeyRelease>", lambda _e: self._recalculate())

        # Sección 3: Estado y Trazabilidad
        self._section_title(scroll, "3. Estado y Trazabilidad Comercial (Opcional)", row=7)

        self.cb_estado = self._field_combo(scroll, "Estado Operativo", ESTADOS_OP, row=8, col=0)
        self.e_proforma = self._field_entry(scroll, "Folio Proforma SMC", row=8, col=1, placeholder="Ej. SMC-PDS-IQQ-...")

        self.e_oc_cte = self._field_entry(scroll, "OC Cliente", row=9, col=0, placeholder="Opcional")
        self.e_factura = self._field_entry(scroll, "Factura SMC", row=9, col=1, placeholder="Opcional")

        self.e_lbh_ag = self._field_entry(scroll, "LBH Agenciamiento", row=10, col=0, placeholder="Opcional")
        self.e_obs = self._field_entry(scroll, "Observaciones", row=10, col=1, placeholder="Detalles o notas de maniobra")

        # Precargar datos
        if is_edit and operacion is not None:
            self.e_fecha.insert(0, operacion.fecha)
            self.e_inicio.insert(0, operacion.hrs_inicio)
            self.e_termino.insert(0, operacion.hrs_termino)
            self.e_tt.insert(0, operacion.total_time)
            self.e_nave.insert(0, operacion.nave)
            self.cb_cliente.set(operacion.cliente)
            self.cb_servicio.set(operacion.servicio)
            self.cb_terminal.set(operacion.terminal or "GIRA")
            self.cb_lancha.set(operacion.lancha or "DOÑA RENATA")
            self.e_valor.insert(0, f"{operacion.valor_usd:.2f}")
            self.e_extra.insert(0, f"{operacion.extra_usd:.2f}")
            self.e_total.insert(0, f"{operacion.total_usd:.2f}")
            self.cb_estado.set(operacion.estado or "PENDIENTE")
            self.e_proforma.insert(0, operacion.proforma_smc)
            self.e_oc_cte.insert(0, operacion.oc_cte)
            self.e_factura.insert(0, operacion.factura_smc)
            self.e_lbh_ag.insert(0, operacion.lbh_agenciamiento)
            self.e_obs.insert(0, operacion.observaciones)
        else:
            self.e_fecha.insert(0, date.today().isoformat())
            self.e_inicio.insert(0, "08:00:00")
            self.e_termino.insert(0, "09:00:00")
            self.cb_cliente.set("LBH" if "LBH" in clientes else clientes[0])
            self.cb_servicio.set("RECEPCIÓN")
            self.cb_terminal.set("GIRA")
            self.cb_lancha.set(default_lancha if default_lancha in lanchas else "DOÑA RENATA")
            self.e_extra.insert(0, "0.00")
            self.cb_estado.set("PENDIENTE")
            self._autofill_tariff()
            self._recalculate()

        # Botones del footer
        ctk.CTkButton(
            self.footer_bar,
            text="💾  Guardar Cambios" if is_edit else "💾  Guardar Maniobra",
            width=180,
            height=36,
            corner_radius=8,
            fg_color=COLOR_PRIMARY if is_edit else COLOR_SUCCESS,
            hover_color=COLOR_PRIMARY_HOVER if is_edit else COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._save,
        ).pack(side="right", padx=(8, 18), pady=11)

        ctk.CTkButton(
            self.footer_bar,
            text="Cancelar",
            width=110,
            height=36,
            corner_radius=8,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(size=12),
            command=self.destroy,
        ).pack(side="right", padx=6, pady=11)

    def _section_title(self, parent: ctk.CTkFrame, text: str, row: int) -> None:
        ctk.CTkLabel(
            parent,
            text=text,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLOR_NAVY,
            anchor="w",
        ).grid(row=row, column=0, columnspan=2, sticky="ew", padx=8, pady=(10, 2))

    def _field_entry(
        self, parent: ctk.CTkFrame, label: str, row: int, col: int, placeholder: str = ""
    ) -> ctk.CTkEntry:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, sticky="ew", padx=8, pady=4)
        ctk.CTkLabel(
            box, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        entry = ctk.CTkEntry(box, height=32, corner_radius=6, placeholder_text=placeholder)
        entry.pack(fill="x", pady=(2, 0))
        return entry

    def _compact_entry(self, parent: ctk.CTkFrame, label: str, col: int, pad_y: int = 2) -> ctk.CTkEntry:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col, sticky="ew", padx=6, pady=pad_y)
        ctk.CTkLabel(
            box, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        entry = ctk.CTkEntry(box, height=32, corner_radius=6)
        entry.pack(fill="x", pady=(2, 0))
        return entry

    def _field_combo(
        self,
        parent: ctk.CTkFrame,
        label: str,
        values: list[str],
        row: int,
        col: int,
        command: Optional[Callable[[str], None]] = None,
    ) -> ctk.CTkComboBox:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, sticky="ew", padx=8, pady=4)
        ctk.CTkLabel(
            box, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        combo = ctk.CTkComboBox(box, height=32, corner_radius=6, values=values, command=command)
        combo.pack(fill="x", pady=(2, 0))
        return combo

    def _autofill_tariff(self) -> None:
        suggested = self.db.get_suggested_tariff(self.cb_cliente.get().strip(), self.cb_servicio.get().strip())
        if suggested is not None:
            self.e_valor.delete(0, "end")
            self.e_valor.insert(0, f"{suggested:.2f}")
            self._recalculate()

    def _recalculate(self) -> None:
        try:
            tt = calculate_total_time(self.e_inicio.get(), self.e_termino.get())
            self.e_tt.delete(0, "end")
            self.e_tt.insert(0, tt)
        except ValueError:
            pass

        try:
            val = float(self.e_valor.get() or 0.0)
            extra = float(self.e_extra.get() or 0.0)
            tot = calculate_operation_total_usd(val, extra)
            self.e_total.delete(0, "end")
            self.e_total.insert(0, f"{tot:.2f}")
        except ValueError:
            pass

    def _save(self) -> None:
        try:
            nave = self.e_nave.get().strip()
            cliente = self.cb_cliente.get().strip()
            servicio = self.cb_servicio.get().strip()
            fecha = self.e_fecha.get().strip()
            if not fecha or not nave or not cliente or not servicio:
                self.app._show_warning("Campos Obligatorios", "Fecha, Nave, Cliente y Servicio son obligatorios.")
                return

            op = Operacion(
                id=self.operacion.id if self.operacion else None,
                fecha=fecha,
                hrs_inicio=self.e_inicio.get().strip(),
                hrs_termino=self.e_termino.get().strip(),
                nave=nave,
                cliente=cliente,
                servicio=servicio,
                terminal=self.cb_terminal.get().strip(),
                lancha=self.cb_lancha.get().strip(),
                valor_usd=float(self.e_valor.get() or 0.0),
                extra_usd=float(self.e_extra.get() or 0.0),
                observaciones=self.e_obs.get().strip(),
                estado=self.cb_estado.get().strip(),
                proforma_smc=self.e_proforma.get().strip(),
                oc_cte=self.e_oc_cte.get().strip(),
                factura_smc=self.e_factura.get().strip(),
                lbh_agenciamiento=self.e_lbh_ag.get().strip(),
                oc_proveedor_folio=self.operacion.oc_proveedor_folio if self.operacion else "",
            )

            is_edit = self.operacion is not None and self.operacion.id is not None
            if is_edit and self.operacion and self.operacion.id is not None:
                self.db.update_operacion(self.operacion.id, op)
            else:
                self.db.create_operacion(op)

            self.destroy()
            if self.on_saved:
                self.on_saved()
            self.app._show_success(
                "Maniobra Actualizada" if is_edit else "Maniobra Registrada",
                f"La maniobra de la nave {op.nave.upper()} ({op.servicio.upper()}) fue guardada correctamente.",
            )
        except Exception as exc:
            self.app._show_error("Error al Guardar Maniobra", str(exc))


class TarifaFormModal(BaseSMCModal):
    """Modal estilizado para agregar o modificar una tarifa por Cliente + Servicio."""

    def __init__(
        self,
        parent: "SMCOperacionesApp",
        cliente_inicial: Optional[str] = None,
        servicio_inicial: Optional[str] = None,
        valor_inicial: Optional[str] = None,
        on_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        self.app = parent
        self.db = parent.db
        self.on_saved = on_saved
        is_edit = bool(cliente_inicial and servicio_inicial)

        super().__init__(
            parent=parent,
            title="💲  Editar Tarifa Comercial" if is_edit else "➕  Nueva Tarifa Comercial",
            subtitle="El valor en USD se sugerirá automáticamente al registrar nuevas maniobras",
            accent_color=COLOR_NAVY if is_edit else COLOR_SUCCESS,
            width=480,
            height=370,
        )

        clientes = [c.codigo_agencia for c in self.db.list_clientes()] or ["LBH"]

        form = ctk.CTkFrame(self.body_container, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=14)

        ctk.CTkLabel(
            form, text="Agencia Cliente *", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).pack(anchor="w")
        self.cb_cliente = ctk.CTkComboBox(form, height=34, corner_radius=6, values=clientes)
        self.cb_cliente.pack(fill="x", pady=(2, 10))
        self.cb_cliente.set(cliente_inicial if cliente_inicial in clientes else clientes[0])

        ctk.CTkLabel(
            form, text="Tipo de Servicio *", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).pack(anchor="w")
        self.cb_servicio = ctk.CTkComboBox(form, height=34, corner_radius=6, values=SERVICIOS_COMUNES)
        self.cb_servicio.pack(fill="x", pady=(2, 10))
        if servicio_inicial:
            self.cb_servicio.set(servicio_inicial)
        else:
            self.cb_servicio.set(SERVICIOS_COMUNES[0])

        ctk.CTkLabel(
            form, text="Tarifa Base (USD) *", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).pack(anchor="w")
        self.e_valor = ctk.CTkEntry(form, height=34, corner_radius=6, placeholder_text="Ej. 650.00")
        self.e_valor.pack(fill="x", pady=(2, 6))
        if valor_inicial:
            self.e_valor.insert(0, valor_inicial)

        ctk.CTkButton(
            self.footer_bar,
            text="💾  Guardar Tarifa",
            width=155,
            height=36,
            corner_radius=8,
            fg_color=COLOR_SUCCESS,
            hover_color=COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._save,
        ).pack(side="right", padx=(8, 18), pady=11)

        ctk.CTkButton(
            self.footer_bar,
            text="Cancelar",
            width=105,
            height=36,
            corner_radius=8,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(size=12),
            command=self.destroy,
        ).pack(side="right", padx=6, pady=11)

    def _save(self) -> None:
        try:
            cliente = self.cb_cliente.get().strip()
            servicio = self.cb_servicio.get().strip()
            raw_val = self.e_valor.get().strip().replace("$", "").replace(",", "")
            if not cliente or not servicio or not raw_val:
                self.app._show_warning("Campos Obligatorios", "Completa Cliente, Servicio y Valor USD.")
                return
            val = float(raw_val)
            self.db.upsert_tariff(cliente, servicio, val)
            self.destroy()
            if self.on_saved:
                self.on_saved()
            self.app._show_success(
                "Tarifario Actualizado",
                f"Se guardó la tarifa correctamente:\n\n• Agencia: {cliente}\n• Servicio: {servicio}\n• Tarifa Base: ${val:,.2f} USD",
            )
        except Exception as exc:
            self.app._show_error("Error al Guardar Tarifa", str(exc))


class EmitirProformaModal(BaseSMCModal):
    """Modal estilizado para configurar y emitir la Proforma de Servicios (Excel + PDF)."""

    def __init__(
        self,
        parent: "SMCOperacionesApp",
        cliente_codigo: str,
        nave_nombre: str,
        selected_ops: list[Operacion],
        on_emitted: Optional[Callable[[], None]] = None,
    ) -> None:
        self.app = parent
        self.db = parent.db
        self.cliente_codigo = cliente_codigo
        self.nave_nombre = nave_nombre
        self.selected_ops = selected_ops
        self.on_emitted = on_emitted

        super().__init__(
            parent=parent,
            title="📄  Emitir Proforma de Servicios",
            subtitle=f"Cliente: {cliente_codigo}  •  Nave: {nave_nombre}  •  {len(selected_ops)} maniobra(s) incluida(s)",
            accent_color=COLOR_NAVY,
            width=640,
            height=485,
        )

        container = ctk.CTkFrame(self.body_container, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=16, pady=12)
        container.grid_columnconfigure(0, weight=1)
        container.grid_columnconfigure(1, weight=1)

        self.e_folio = self._entry_field(container, "Folio Proforma *", 0, 0)
        self.e_folio.insert(0, f"SMC-PDS-IQQ-{cliente_codigo}-V0001")

        self.e_fecha = self._entry_field(container, "Fecha de Emisión (YYYY-MM-DD) *", 0, 1)
        self.e_fecha.insert(0, date.today().isoformat())

        self.e_clasif = self._entry_field(container, "Clasificación de Nave", 1, 0)
        self.e_clasif.insert(0, "F/V")

        self.e_dolar = self._entry_field(container, "Dólar Observado (CLP)", 1, 1)
        self.e_dolar.insert(0, "981.08")
        self.e_dolar.bind("<KeyRelease>", lambda _e: self._recalc_preview())

        self.e_dcto = self._entry_field(container, "Descuento (USD)", 2, 0)
        self.e_dcto.insert(0, "0.00")
        self.e_dcto.bind("<KeyRelease>", lambda _e: self._recalc_preview())

        self.e_otros = self._entry_field(container, "Otros Cargos (USD)", 2, 1)
        self.e_otros.insert(0, "0.00")
        self.e_otros.bind("<KeyRelease>", lambda _e: self._recalc_preview())

        summary_card = ctk.CTkFrame(
            container, fg_color=COLOR_CARD_ALT, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        summary_card.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=(14, 4))

        ctk.CTkLabel(
            summary_card,
            text="RESUMEN DE LIQUIDACIÓN COMERCIAL",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=14, pady=(8, 4))

        self.lbl_summary = ctk.CTkLabel(
            summary_card,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_NAVY,
            justify="left",
            anchor="w",
        )
        self.lbl_summary.pack(fill="x", padx=14, pady=(0, 10))
        self._recalc_preview()

        ctk.CTkButton(
            self.footer_bar,
            text="🚀  Generar Proforma (Excel + PDF)",
            width=235,
            height=36,
            corner_radius=8,
            fg_color=COLOR_SUCCESS,
            hover_color=COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._confirm_emit,
        ).pack(side="right", padx=(8, 18), pady=11)

        ctk.CTkButton(
            self.footer_bar,
            text="Cancelar",
            width=110,
            height=36,
            corner_radius=8,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(size=12),
            command=self.destroy,
        ).pack(side="right", padx=6, pady=11)

    def _entry_field(self, parent: ctk.CTkFrame, label: str, row: int, col: int) -> ctk.CTkEntry:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(
            box, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        entry = ctk.CTkEntry(box, height=34, corner_radius=6)
        entry.pack(fill="x", pady=(2, 0))
        return entry

    def _recalc_preview(self) -> None:
        try:
            dcto = float(self.e_dcto.get() or 0.0)
            otros = float(self.e_otros.get() or 0.0)
            dolar = float(self.e_dolar.get() or 981.08)
        except ValueError:
            return
        totals = calculate_proforma_totals(
            [op.total_usd for op in self.selected_ops],
            descuento_usd=dcto,
            otros_usd=otros,
            valor_dolar_clp=dolar,
        )
        self.lbl_summary.configure(
            text=(
                f"Subtotal: ${totals['subtotal_usd']:,.2f} USD    |    "
                f"IVA (19%): ${totals['iva_usd']:,.2f} USD\n"
                f"TOTAL PROFORMA: ${totals['total_usd']:,.2f} USD    "
                f"(Referencia CLP: ${totals['total_clp']:,.0f} CLP)"
            )
        )

    def _confirm_emit(self) -> None:
        cliente = self.db.get_cliente_by_codigo(self.cliente_codigo)
        if not cliente:
            self.app._show_error("Error", f"Cliente '{self.cliente_codigo}' no encontrado.")
            return

        folio = self.e_folio.get().strip()
        if not folio:
            self.app._show_warning("Folio Requerido", "Debe ingresar un folio para la Proforma.")
            return

        try:
            dcto = float(self.e_dcto.get() or 0.0)
            otros = float(self.e_otros.get() or 0.0)
            dolar = float(self.e_dolar.get() or 981.08)
        except ValueError:
            self.app._show_error("Montos Inválidos", "Revisa los valores numéricos de Dólar, Descuento u Otros.")
            return

        totals = calculate_proforma_totals(
            [op.total_usd for op in self.selected_ops],
            descuento_usd=dcto,
            otros_usd=otros,
            valor_dolar_clp=dolar,
        )
        proforma = ProformaSummary(
            folio=folio,
            fecha_emision=self.e_fecha.get().strip(),
            cliente=cliente,
            nave_nombre=self.nave_nombre,
            nave_clasificacion=self.e_clasif.get().strip() or "M/N",
            valor_dolar_clp=dolar,
            operaciones=self.selected_ops,
            descuento_usd=dcto,
            subtotal_usd=totals["subtotal_usd"],
            iva_usd=totals["iva_usd"],
            otros_usd=otros,
            total_usd=totals["total_usd"],
            total_clp_referencial=totals["total_clp"],
        )

        op_ids = [op.id for op in self.selected_ops if op.id is not None]
        try:
            self.db.register_proforma(proforma, op_ids, force_reissue=False)
        except DuplicateProformaError as exc:
            if not self.app._ask_confirm(
                "Prevención de Doble Cobro",
                f"{exc}\n\n¿Deseas autorizar la re-emisión sobrescribiendo el folio asignado?",
                confirm_text="Sí, Re-emitir",
                confirm_color=COLOR_AMBER,
            ):
                return
            self.db.register_proforma(proforma, op_ids, force_reissue=True)
        except ValidationError as exc:
            self.app._show_error("Validación", str(exc))
            return

        safe_folio = folio.replace("/", "-")
        xlsx_path = generate_proforma_excel(proforma, self.app.export_dir / f"{safe_folio}.xlsx")
        pdf_path = generate_proforma_pdf(proforma, self.app.export_dir / f"{safe_folio}.pdf")

        self.destroy()
        if self.on_emitted:
            self.on_emitted()

        self.app._show_success(
            "Proforma Emitida Exitosamente",
            f"Folio: {folio}\n"
            f"Nave: {proforma.nave_nombre} ({len(self.selected_ops)} maniobras)\n"
            f"Total: ${proforma.total_usd:,.2f} USD (${proforma.total_clp_referencial:,.0f} CLP)\n\n"
            f"Excel: {xlsx_path.name}\nPDF: {pdf_path.name}",
            extra_action_text="📂  Abrir Carpeta Exportados",
            extra_action_callback=self.app._open_export_folder,
        )


class EmitirOCModal(BaseSMCModal):
    """Modal estilizado para configurar y emitir una Orden de Compra a proveedor de lancha externa."""

    def __init__(
        self,
        parent: "SMCOperacionesApp",
        lancha_nombre: str,
        selected_ops: list[Operacion],
        on_emitted: Optional[Callable[[], None]] = None,
    ) -> None:
        self.app = parent
        self.db = parent.db
        self.lancha_nombre = lancha_nombre
        self.selected_ops = selected_ops
        self.on_emitted = on_emitted

        super().__init__(
            parent=parent,
            title="🚤  Emitir Orden de Compra (Lancha Externa)",
            subtitle=f"Embarcación: {lancha_nombre}  •  {len(selected_ops)} maniobra(s) seleccionada(s)",
            accent_color=COLOR_TEAL,
            width=620,
            height=465,
        )

        container = ctk.CTkFrame(self.body_container, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=16, pady=12)
        container.grid_columnconfigure(0, weight=1)
        container.grid_columnconfigure(1, weight=1)

        self.e_folio = self._entry_field(container, "Folio Orden de Compra *", 0, 0)
        self.e_folio.insert(0, "SMC-OC-IQQ-BL-V001")

        self.e_fecha = self._entry_field(container, "Fecha de Emisión (YYYY-MM-DD) *", 0, 1)
        self.e_fecha.insert(0, date.today().isoformat())

        box_prov = ctk.CTkFrame(container, fg_color="transparent")
        box_prov.grid(row=1, column=0, columnspan=2, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(
            box_prov,
            text="Proveedor / Armador Externo *",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(fill="x")
        self.e_proveedor = ctk.CTkEntry(box_prov, height=34, corner_radius=6)
        self.e_proveedor.pack(fill="x", pady=(2, 0))
        self.e_proveedor.insert(0, "Servicios Marítimos Bucalemu / Armador Externo")

        box_obs = ctk.CTkFrame(container, fg_color="transparent")
        box_obs.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(
            box_obs,
            text="Observaciones de Compra",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(fill="x")
        self.e_obs = ctk.CTkEntry(
            box_obs, height=34, corner_radius=6, placeholder_text="Liquidación de servicios de lancha subcontratada"
        )
        self.e_obs.pack(fill="x", pady=(2, 0))

        totals = calculate_proforma_totals([op.total_usd for op in selected_ops])
        summary_card = ctk.CTkFrame(
            container, fg_color=COLOR_CARD_ALT, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        summary_card.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=(12, 4))

        ctk.CTkLabel(
            summary_card,
            text="TOTAL A LIQUIDAR AL PROVEEDOR",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_TEXT_MUTED,
        ).pack(anchor="w", padx=14, pady=(8, 4))

        ctk.CTkLabel(
            summary_card,
            text=(
                f"Subtotal OC: ${totals['subtotal_usd']:,.2f} USD    |    "
                f"IVA (19%): ${totals['iva_usd']:,.2f} USD    |    "
                f"TOTAL OC: ${totals['total_usd']:,.2f} USD"
            ),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_TEAL,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 10))

        ctk.CTkButton(
            self.footer_bar,
            text="🚀  Generar Orden de Compra (Excel + PDF)",
            width=260,
            height=36,
            corner_radius=8,
            fg_color=COLOR_TEAL,
            hover_color=COLOR_TEAL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._confirm_emit,
        ).pack(side="right", padx=(8, 18), pady=11)

        ctk.CTkButton(
            self.footer_bar,
            text="Cancelar",
            width=110,
            height=36,
            corner_radius=8,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(size=12),
            command=self.destroy,
        ).pack(side="right", padx=6, pady=11)

    def _entry_field(self, parent: ctk.CTkFrame, label: str, row: int, col: int) -> ctk.CTkEntry:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=col, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(
            box, text=label, font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x")
        entry = ctk.CTkEntry(box, height=34, corner_radius=6)
        entry.pack(fill="x", pady=(2, 0))
        return entry

    def _confirm_emit(self) -> None:
        folio_oc = self.e_folio.get().strip()
        if not folio_oc:
            self.app._show_warning("Folio Requerido", "Ingresa un Folio para la Orden de Compra.")
            return

        totals = calculate_proforma_totals([op.total_usd for op in self.selected_ops])
        oc = OrdenCompraSummary(
            folio_oc=folio_oc,
            fecha_emision=self.e_fecha.get().strip(),
            proveedor_nombre=self.e_proveedor.get().strip(),
            lancha_nombre=self.lancha_nombre,
            operaciones=self.selected_ops,
            subtotal_usd=totals["subtotal_usd"],
            iva_usd=totals["iva_usd"],
            total_usd=totals["total_usd"],
            observaciones=self.e_obs.get().strip(),
        )

        op_ids = [op.id for op in self.selected_ops if op.id is not None]
        try:
            self.db.register_orden_compra(oc, op_ids, force_reissue=False)
        except DuplicateOrdenCompraError as exc:
            if not self.app._ask_confirm(
                "Maniobras ya Liquidadas",
                f"{exc}\n\n¿Deseas autorizar la re-emisión de esta Orden de Compra?",
                confirm_text="Sí, Re-emitir OC",
                confirm_color=COLOR_AMBER,
            ):
                return
            self.db.register_orden_compra(oc, op_ids, force_reissue=True)
        except ValidationError as exc:
            self.app._show_error("Validación OC", str(exc))
            return

        safe_folio = folio_oc.replace("/", "-")
        xlsx_path = generate_orden_compra_excel(oc, self.app.export_dir / f"{safe_folio}.xlsx")
        pdf_path = generate_orden_compra_pdf(oc, self.app.export_dir / f"{safe_folio}.pdf")

        self.destroy()
        if self.on_emitted:
            self.on_emitted()

        self.app._show_success(
            "Orden de Compra Emitida",
            f"Folio OC: {folio_oc}\n"
            f"Lancha Externa: {oc.lancha_nombre} ({len(self.selected_ops)} maniobras)\n"
            f"Total OC: ${oc.total_usd:,.2f} USD\n\n"
            f"Excel: {xlsx_path.name}\nPDF: {pdf_path.name}",
            extra_action_text="📂  Abrir Carpeta Exportados",
            extra_action_callback=self.app._open_export_folder,
        )


# =============================================================================
# APLICACIÓN PRINCIPAL (DASHBOARD + 4 SECCIONES LIMPIAS)
# =============================================================================
class SMCOperacionesApp(ctk.CTk):
    """Aplicación principal de escritorio de Servicios Marítimos Carrere (SMC)."""

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        data_dir: Optional[Path] = None,
    ) -> None:
        super().__init__()

        ctk.set_appearance_mode("Light")
        ctk.set_default_color_theme("blue")

        self.data_dir = Path(data_dir) if data_dir else Path("data")
        self.export_dir = self.data_dir / "export"
        self.export_dir.mkdir(parents=True, exist_ok=True)

        self.db = db_manager or DatabaseManager(self.data_dir / "smc_operaciones.db")
        self.db.init_db()

        self.title("Servicios Marítimos Carrere (SMC) — Gestión de Operaciones Portuarias")
        self.geometry("1280x720")
        self.minsize(1020, 600)
        self.resizable(True, True)
        self.configure(fg_color=COLOR_BG_MAIN)

        self._is_fullscreen = False
        self.bind("<F11>", self._toggle_fullscreen)
        self.after(100, self._maximize_window)

        self._selected_op_id: Optional[int] = None
        self._proforma_ops_map: dict[int, Operacion] = {}
        self._proforma_selected_ids: set[int] = set()
        self._oc_ops_map: dict[int, Operacion] = {}
        self._oc_selected_ids: set[int] = set()

        self._configure_treeview_style()
        self._build_layout()
        self._refresh_all_views()
        self._switch_view("ops")

    # -------------------------------------------------------------------------
    # Helpers de Modales Estilizados (reemplazan messagebox nativo)
    # -------------------------------------------------------------------------
    def _show_info(
        self,
        title: str,
        message: str,
        extra_action_text: Optional[str] = None,
        extra_action_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        dlg = SMCMessageDialog(
            self,
            title,
            message,
            kind="info",
            extra_action_text=extra_action_text,
            extra_action_callback=extra_action_callback,
        )
        self.wait_window(dlg)

    def _show_success(
        self,
        title: str,
        message: str,
        extra_action_text: Optional[str] = None,
        extra_action_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        dlg = SMCMessageDialog(
            self,
            title,
            message,
            kind="success",
            extra_action_text=extra_action_text,
            extra_action_callback=extra_action_callback,
        )
        self.wait_window(dlg)

    def _show_warning(self, title: str, message: str) -> None:
        dlg = SMCMessageDialog(self, title, message, kind="warning")
        self.wait_window(dlg)

    def _show_error(self, title: str, message: str) -> None:
        dlg = SMCMessageDialog(self, title, message, kind="error")
        self.wait_window(dlg)

    def _ask_confirm(
        self,
        title: str,
        message: str,
        confirm_text: str = "Confirmar",
        confirm_color: str = COLOR_PRIMARY,
    ) -> bool:
        dlg = SMCMessageDialog(
            self,
            title,
            message,
            kind="confirm",
            confirm_mode=True,
            confirm_text=confirm_text,
            confirm_color=confirm_color,
        )
        self.wait_window(dlg)
        return dlg.result

    # -------------------------------------------------------------------------
    # Ventana, Sistema Operativo y Estilos
    # -------------------------------------------------------------------------
    def _maximize_window(self) -> None:
        """Maximiza la ventana de forma segura en Windows, Linux y macOS."""
        try:
            if sys.platform.startswith("linux"):
                self.attributes("-zoomed", True)
            elif sys.platform == "darwin":
                w = self.winfo_screenwidth()
                h = max(640, self.winfo_screenheight() - 70)
                self.geometry(f"{w}x{h}+0+0")
            else:
                self.state("zoomed")
        except Exception:
            pass

    def _toggle_fullscreen(self, _event: object = None) -> None:
        self._is_fullscreen = not self._is_fullscreen
        try:
            self.attributes("-fullscreen", self._is_fullscreen)
        except Exception:
            pass

    def _open_export_folder(self) -> None:
        """Abre la carpeta data/export/ en el explorador nativo (Windows, Linux o macOS)."""
        try:
            self.export_dir.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(str(self.export_dir))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(self.export_dir)])
            else:
                subprocess.Popen(["xdg-open", str(self.export_dir)])
        except Exception as exc:
            self._show_info("Carpeta de Exportados", f"Los archivos se guardan en:\n{self.export_dir}\n\n({exc})")

    def _configure_treeview_style(self) -> None:
        font_family = _tree_font_family()
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=COLOR_CARD,
            foreground=COLOR_TEXT_MAIN,
            rowheight=29,
            fieldbackground=COLOR_CARD,
            borderwidth=0,
            font=(font_family, 9),
        )
        style.configure(
            "Treeview.Heading",
            background=COLOR_NAVY,
            foreground="#FFFFFF",
            relief="flat",
            padding=(6, 7),
            font=(font_family, 9, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", "#DBEAFE")],
            foreground=[("selected", "#1E3A8A")],
        )
        style.map("Treeview.Heading", background=[("active", COLOR_NAVY_HOVER)])

    def _configure_tree_tags(self, tree: ttk.Treeview) -> None:
        tree.tag_configure("FACTURA", background="#DCFCE7", foreground="#14532D")
        tree.tag_configure("AGENCIA", background="#DBEAFE", foreground="#1E3A8A")
        tree.tag_configure("PENDIENTE", background="#FEF3C7", foreground="#78350F")
        tree.tag_configure("INTERNO", background="#F1F5F9", foreground="#475569")
        tree.tag_configure("SELECTED_ROW", background="#ECFDF5", foreground="#065F46")
        tree.tag_configure("BILLED_ROW", background="#FFFBEB", foreground="#92400E")
        tree.tag_configure("PAID_OC_ROW", background="#F1F5F9", foreground="#64748B")
        tree.tag_configure("EVEN", background="#FFFFFF")
        tree.tag_configure("ODD", background="#F8FAFC")

    # -------------------------------------------------------------------------
    # Layout Principal (Sidebar + KPI Strip + Vistas)
    # -------------------------------------------------------------------------
    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar izquierdo
        self.sidebar = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color=COLOR_SIDEBAR)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.pack(fill="x", padx=16, pady=(20, 14))

        ctk.CTkLabel(
            brand_frame,
            text="⚓ SMC CARRERE",
            font=ctk.CTkFont(size=19, weight="bold"),
            text_color="#FFFFFF",
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            brand_frame,
            text="Gestión Portuaria • Iquique",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        ctk.CTkFrame(self.sidebar, height=1, fg_color="#1E293B").pack(fill="x", padx=14, pady=(0, 14))

        ctk.CTkLabel(
            self.sidebar,
            text="MÓDULOS PRINCIPALES",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#64748B",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 6))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        nav_items = [
            ("ops", "📋   Control de Operaciones"),
            ("proforma", "📄   Proformas de Servicio"),
            ("oc", "🚤   Órdenes de Compra (OC)"),
            ("tarifas", "📊   Tarifarios y Dashboard"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                height=42,
                corner_radius=8,
                font=ctk.CTkFont(size=12, weight="bold"),
                fg_color="transparent",
                text_color="#CBD5E1",
                hover_color=COLOR_SIDEBAR_HOVER,
                command=lambda k=key: self._switch_view(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = btn

        footer_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer_frame.pack(fill="x", side="bottom", padx=12, pady=16)

        ctk.CTkLabel(
            footer_frame,
            text="ACCESOS RÁPIDOS",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#64748B",
            anchor="w",
        ).pack(fill="x", padx=6, pady=(0, 6))

        for text, cmd in [
            ("➕  Nueva Maniobra", lambda: self._open_operacion_modal()),
            ("📂  Abrir Carpeta Exportados", self._open_export_folder),
            ("📥  Importar Planilla Excel", self._import_excel_dialog),
            ("🖥️  Pantalla Completa (F11)", self._toggle_fullscreen),
        ]:
            ctk.CTkButton(
                footer_frame,
                text=text,
                anchor="w",
                height=34,
                corner_radius=6,
                fg_color="#1E293B",
                hover_color="#334155",
                text_color="#E2E8F0",
                font=ctk.CTkFont(size=11),
                command=cmd,
            ).pack(fill="x", pady=3)

        # Área derecha principal
        self.main_area = ctk.CTkFrame(self, fg_color=COLOR_BG_MAIN, corner_radius=0)
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self._build_kpi_strip()

        self.views_container = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.views_container.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 12))
        self.views_container.grid_rowconfigure(0, weight=1)
        self.views_container.grid_columnconfigure(0, weight=1)

        self.tab_ops = ctk.CTkFrame(self.views_container, fg_color="transparent")
        self.tab_proforma = ctk.CTkFrame(self.views_container, fg_color="transparent")
        self.tab_oc = ctk.CTkFrame(self.views_container, fg_color="transparent")
        self.tab_tarifas = ctk.CTkFrame(self.views_container, fg_color="transparent")

        self.views_map = {
            "ops": self.tab_ops,
            "proforma": self.tab_proforma,
            "oc": self.tab_oc,
            "tarifas": self.tab_tarifas,
        }

        self._build_tab_operaciones()
        self._build_tab_proforma()
        self._build_tab_orden_compra()
        self._build_tab_tarifas_resumen()

    def _build_kpi_strip(self) -> None:
        kpi_frame = ctk.CTkFrame(self.main_area, fg_color="transparent")
        kpi_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(12, 8))
        for col_idx in range(4):
            kpi_frame.grid_columnconfigure(col_idx, weight=1)

        self.kpi_ops_val = self._create_kpi_card(
            kpi_frame, 0, "MANIOBRAS REGISTRADAS", "0", "Bitácora histórica activa", COLOR_PRIMARY
        )
        self.kpi_usd_val = self._create_kpi_card(
            kpi_frame, 1, "MONTO ACUMULADO (USD)", "$0.00", "Valorización total de servicios", COLOR_SUCCESS
        )
        self.kpi_pending_prof_val = self._create_kpi_card(
            kpi_frame, 2, "SIN PROFORMA ASIGNADA", "0", "Maniobras listas para facturar", COLOR_AMBER
        )
        self.kpi_pending_oc_val = self._create_kpi_card(
            kpi_frame, 3, "LANCHA EXTERNA (PEND. OC)", "0", "Servicios Buca Laurel por liquidar", COLOR_TEAL
        )

    def _create_kpi_card(
        self,
        parent: ctk.CTkFrame,
        col: int,
        title: str,
        initial_value: str,
        subtitle: str,
        accent_color: str,
    ) -> ctk.CTkLabel:
        card = ctk.CTkFrame(
            parent, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        card.grid(row=0, column=col, sticky="ew", padx=4)

        ctk.CTkFrame(card, height=4, corner_radius=2, fg_color=accent_color).pack(fill="x", padx=10, pady=(6, 4))

        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=10, weight="bold"), text_color=COLOR_TEXT_MUTED, anchor="w"
        ).pack(fill="x", padx=12)

        val_lbl = ctk.CTkLabel(
            card, text=initial_value, font=ctk.CTkFont(size=19, weight="bold"), text_color=COLOR_TEXT_MAIN, anchor="w"
        )
        val_lbl.pack(fill="x", padx=12, pady=(1, 1))

        ctk.CTkLabel(
            card, text=subtitle, font=ctk.CTkFont(size=10), text_color="#94A3B8", anchor="w"
        ).pack(fill="x", padx=12, pady=(0, 7))

        return val_lbl

    def _switch_view(self, view_key: str) -> None:
        for frame in self.views_map.values():
            frame.grid_forget()
        self.views_map[view_key].grid(row=0, column=0, sticky="nsew")

        for key, btn in self.nav_buttons.items():
            if key == view_key:
                btn.configure(fg_color=COLOR_PRIMARY, text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", text_color="#CBD5E1")

    # =========================================================================
    # SECCIÓN 1: CONTROL DE OPERACIONES (SIN FORMULARIO EN PÁGINA -> USA MODAL)
    # =========================================================================
    def _build_tab_operaciones(self) -> None:
        header_card = ctk.CTkFrame(
            self.tab_ops, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        header_card.pack(fill="x", side="top", pady=(0, 8))

        h_left = ctk.CTkFrame(header_card, fg_color="transparent")
        h_left.pack(side="left", padx=14, pady=10)
        ctk.CTkLabel(
            h_left,
            text="📋 Control de Operaciones Portuarias",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_NAVY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            h_left,
            text="Bitácora oficial de 18 columnas • Haz doble clic sobre una fila para editarla",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w")

        h_right = ctk.CTkFrame(header_card, fg_color="transparent")
        h_right.pack(side="right", padx=12, pady=10)

        ctk.CTkButton(
            h_right,
            text="➕  Agregar Maniobra",
            width=160,
            height=34,
            corner_radius=8,
            fg_color=COLOR_SUCCESS,
            hover_color=COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self._open_operacion_modal(),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="✏️  Editar",
            width=95,
            height=34,
            corner_radius=8,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._edit_selected_op,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="🗑️  Eliminar",
            width=100,
            height=34,
            corner_radius=8,
            fg_color=COLOR_DANGER,
            hover_color=COLOR_DANGER_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._delete_selected_op,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="📤  Exportar Excel",
            width=135,
            height=34,
            corner_radius=8,
            fg_color=COLOR_NAVY,
            hover_color=COLOR_NAVY_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._export_current_view,
        ).pack(side="left", padx=4)

        # Barra de Filtros dedicada
        filter_card = ctk.CTkFrame(
            self.tab_ops, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        filter_card.pack(fill="x", side="top", pady=(0, 8))

        f_inner = ctk.CTkFrame(filter_card, fg_color="transparent")
        f_inner.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(f_inner, text="🔍 Nave:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=0, padx=(0, 4), pady=2
        )
        self.flt_nave = ctk.CTkEntry(f_inner, width=155, height=30, placeholder_text="Buscar nave en vivo...")
        self.flt_nave.grid(row=0, column=1, padx=4, pady=2)
        self.flt_nave.bind("<KeyRelease>", lambda _e: self._load_operations_table())

        ctk.CTkLabel(f_inner, text="Cliente:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=2, padx=(6, 3), pady=2
        )
        self.flt_cliente = ctk.CTkComboBox(
            f_inner, width=120, height=30, values=["TODOS"], command=lambda _v: self._load_operations_table()
        )
        self.flt_cliente.set("TODOS")
        self.flt_cliente.grid(row=0, column=3, padx=3, pady=2)

        ctk.CTkLabel(f_inner, text="Lancha:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=4, padx=(6, 3), pady=2
        )
        self.flt_lancha = ctk.CTkComboBox(
            f_inner, width=130, height=30, values=["TODAS"], command=lambda _v: self._load_operations_table()
        )
        self.flt_lancha.set("TODAS")
        self.flt_lancha.grid(row=0, column=5, padx=3, pady=2)

        ctk.CTkLabel(f_inner, text="Estado:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=6, padx=(6, 3), pady=2
        )
        self.flt_estado = ctk.CTkComboBox(
            f_inner,
            width=110,
            height=30,
            values=["TODOS", *ESTADOS_OP],
            command=lambda _v: self._load_operations_table(),
        )
        self.flt_estado.set("TODOS")
        self.flt_estado.grid(row=0, column=7, padx=3, pady=2)

        ctk.CTkLabel(f_inner, text="Desde:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=8, padx=(6, 3), pady=2
        )
        self.flt_desde = ctk.CTkEntry(f_inner, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.flt_desde.grid(row=0, column=9, padx=3, pady=2)

        ctk.CTkLabel(f_inner, text="Hasta:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=10, padx=(4, 3), pady=2
        )
        self.flt_hasta = ctk.CTkEntry(f_inner, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.flt_hasta.grid(row=0, column=11, padx=3, pady=2)

        ctk.CTkButton(
            f_inner, text="Filtrar", width=74, height=30, fg_color=COLOR_PRIMARY, command=self._load_operations_table
        ).grid(row=0, column=12, padx=4, pady=2)

        ctk.CTkButton(
            f_inner,
            text="✖ Limpiar",
            width=78,
            height=30,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            command=self._clear_filters,
        ).grid(row=0, column=13, padx=3, pady=2)

        # Tarjeta de Tabla Espaciosa (18 columnas)
        table_card = ctk.CTkFrame(
            self.tab_ops, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        table_card.pack(fill="both", expand=True)

        info_strip = ctk.CTkFrame(table_card, fg_color=COLOR_CARD_ALT, corner_radius=6, height=32)
        info_strip.pack(fill="x", padx=8, pady=(8, 4))
        self.ops_count_lbl = ctk.CTkLabel(
            info_strip,
            text="Mostrando 0 maniobras",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_NAVY,
        )
        self.ops_count_lbl.pack(side="left", padx=10, pady=4)

        ctk.CTkLabel(
            info_strip,
            text="Colores: 🟢 Factura   🔵 Agencia   🟡 Pendiente",
            font=ctk.CTkFont(size=10),
            text_color=COLOR_TEXT_MUTED,
        ).pack(side="right", padx=10, pady=4)

        t_inner = ctk.CTkFrame(table_card, fg_color="transparent")
        t_inner.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        cols = (
            "id",
            "fecha",
            "hrs_inicio",
            "hrs_termino",
            "total_time",
            "nave",
            "cliente",
            "servicio",
            "terminal",
            "lancha",
            "valor_usd",
            "extra_usd",
            "total_usd",
            "observaciones",
            "estado",
            "proforma_smc",
            "oc_cte",
            "factura_smc",
            "lbh_agenciamiento",
        )
        self.ops_tree = ttk.Treeview(t_inner, columns=cols, show="headings", selectmode="browse")
        self._configure_tree_tags(self.ops_tree)

        headers_map = {
            "id": ("ID", 48),
            "fecha": ("FECHA", 90),
            "hrs_inicio": ("INICIO", 78),
            "hrs_termino": ("TÉRMINO", 80),
            "total_time": ("TOTAL TIME", 84),
            "nave": ("NAVE", 150),
            "cliente": ("CLIENTE", 95),
            "servicio": ("SERVICIO", 135),
            "terminal": ("TERMINAL", 84),
            "lancha": ("LANCHA", 112),
            "valor_usd": ("VALOR USD", 84),
            "extra_usd": ("EXTRA USD", 82),
            "total_usd": ("TOTAL USD", 88),
            "observaciones": ("OBSERVACIONES", 145),
            "estado": ("ESTADO", 88),
            "proforma_smc": ("PROFORMA SMC", 165),
            "oc_cte": ("OC CTE", 85),
            "factura_smc": ("FACTURA SMC", 95),
            "lbh_agenciamiento": ("LBH AGENC.", 98),
        }
        for col_id, (title, width) in headers_map.items():
            self.ops_tree.heading(col_id, text=title)
            self.ops_tree.column(col_id, width=width, minwidth=45)

        vsb = ttk.Scrollbar(t_inner, orient="vertical", command=self.ops_tree.yview)
        hsb = ttk.Scrollbar(t_inner, orient="horizontal", command=self.ops_tree.xview)
        self.ops_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.ops_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        t_inner.grid_rowconfigure(0, weight=1)
        t_inner.grid_columnconfigure(0, weight=1)

        self.ops_tree.bind("<<TreeviewSelect>>", self._on_op_select)
        self.ops_tree.bind("<Double-1>", lambda _e: self._edit_selected_op())

    def _on_op_select(self, _event: object) -> None:
        sel = self.ops_tree.selection()
        if not sel:
            self._selected_op_id = None
            return
        vals = self.ops_tree.item(sel[0], "values")
        self._selected_op_id = int(vals[0]) if vals else None

    def _open_operacion_modal(
        self, operacion: Optional[Operacion] = None, default_lancha: Optional[str] = None
    ) -> None:
        OperacionFormModal(
            parent=self,
            operacion=operacion,
            default_lancha=default_lancha,
            on_saved=self._refresh_all_views,
        )

    def _edit_selected_op(self) -> None:
        if self._selected_op_id is None:
            self._show_warning("Selección Requerida", "Haz clic en una maniobra de la tabla para editarla.")
            return
        op = self.db.get_operacion(self._selected_op_id)
        if not op:
            return
        self._open_operacion_modal(operacion=op)

    def _delete_selected_op(self) -> None:
        if self._selected_op_id is None:
            self._show_warning("Selección Requerida", "Selecciona primero la maniobra que deseas eliminar.")
            return
        if self._ask_confirm(
            "Confirmar Eliminación",
            f"¿Estás seguro de eliminar la maniobra ID #{self._selected_op_id}?\nEsta acción no se puede deshacer.",
            confirm_text="Sí, Eliminar",
            confirm_color=COLOR_DANGER,
        ):
            self.db.delete_operacion(self._selected_op_id)
            self._selected_op_id = None
            self._refresh_all_views()

    def _get_filtered_ops(self) -> list[Operacion]:
        cliente = self.flt_cliente.get()
        lancha = self.flt_lancha.get()
        estado = self.flt_estado.get()
        return self.db.list_operaciones(
            fecha_desde=self.flt_desde.get().strip() or None,
            fecha_hasta=self.flt_hasta.get().strip() or None,
            nave=self.flt_nave.get().strip() or None,
            cliente=None if cliente in ("", "TODOS") else cliente,
            lancha=None if lancha in ("", "TODAS") else lancha,
            estado=None if estado in ("", "TODOS") else estado,
        )

    def _load_operations_table(self) -> None:
        self.ops_tree.delete(*self.ops_tree.get_children())
        ops = self._get_filtered_ops()
        total_filtered_usd = 0.0
        for idx, op in enumerate(ops):
            total_filtered_usd += op.total_usd
            tag = op.estado if op.estado in ESTADOS_OP else ("EVEN" if idx % 2 == 0 else "ODD")
            self.ops_tree.insert(
                "",
                "end",
                tags=(tag,),
                values=(
                    op.id,
                    op.fecha,
                    op.hrs_inicio,
                    op.hrs_termino,
                    op.total_time,
                    op.nave,
                    op.cliente,
                    op.servicio,
                    op.terminal,
                    op.lancha,
                    f"${op.valor_usd:,.2f}",
                    f"${op.extra_usd:,.2f}",
                    f"${op.total_usd:,.2f}",
                    op.observaciones,
                    op.estado,
                    op.proforma_smc,
                    op.oc_cte,
                    op.factura_smc,
                    op.lbh_agenciamiento,
                ),
            )
        self.ops_count_lbl.configure(
            text=f"Mostrando {len(ops):,} maniobras  •  Total filtrado: ${total_filtered_usd:,.2f} USD"
        )

    def _clear_filters(self) -> None:
        self.flt_desde.delete(0, "end")
        self.flt_hasta.delete(0, "end")
        self.flt_nave.delete(0, "end")
        self.flt_cliente.set("TODOS")
        self.flt_lancha.set("TODAS")
        self.flt_estado.set("TODOS")
        self._load_operations_table()

    def _import_excel_dialog(self) -> None:
        default_xlsx = self.data_dir / "Control de Operaciones Iquique.xlsx"
        file_str = filedialog.askopenfilename(
            title="Seleccionar Planilla Control de Operaciones (.xlsx)",
            initialdir=str(self.data_dir),
            initialfile=default_xlsx.name if default_xlsx.exists() else "",
            filetypes=[("Archivos Excel", "*.xlsx")],
        )
        if not file_str:
            return
        try:
            ops = import_operations_from_excel(Path(file_str))
            replace = self._ask_confirm(
                "Modo de Importación",
                f"Se detectaron {len(ops)} maniobras válidas en la planilla.\n\n"
                "¿Deseas reemplazar los registros actuales en la base de datos?",
                confirm_text="Sí, Reemplazar",
                confirm_color=COLOR_PRIMARY,
            )
            count = self.db.bulk_insert_operaciones(ops, clear_existing=replace)
            self._refresh_all_views()
            self._show_success("Importación Exitosa", f"Se importaron {count} maniobras correctamente.")
        except Exception as exc:
            self._show_error("Error de Importación", str(exc))

    def _export_current_view(self) -> None:
        ops = self._get_filtered_ops()
        out_str = filedialog.asksaveasfilename(
            title="Guardar Bitácora en Excel",
            initialdir=str(self.export_dir),
            initialfile=f"Control_Operaciones_Export_{date.today().isoformat()}.xlsx",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx")],
        )
        if not out_str:
            return
        try:
            path = export_operations_to_excel(ops, Path(out_str))
            self._show_success(
                "Exportación Exitosa",
                f"Se exportaron {len(ops)} maniobras al archivo:\n{path}",
                extra_action_text="📂  Abrir Carpeta Exportados",
                extra_action_callback=self._open_export_folder,
            )
        except Exception as exc:
            self._show_error("Error al Exportar", str(exc))

    # =========================================================================
    # SECCIÓN 2: PROFORMAS DE SERVICIO (FILTROS + TABLA + MODAL DE EMISIÓN)
    # =========================================================================
    def _build_tab_proforma(self) -> None:
        header_card = ctk.CTkFrame(
            self.tab_proforma, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        header_card.pack(fill="x", side="top", pady=(0, 8))

        h_left = ctk.CTkFrame(header_card, fg_color="transparent")
        h_left.pack(side="left", padx=14, pady=10)
        ctk.CTkLabel(
            h_left,
            text="📄 Proformas de Servicio (Pre-Facturas a Clientes)",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_NAVY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            h_left,
            text="Filtra por agencia y nave, selecciona las maniobras y emite en Excel + PDF corporativo",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w")

        h_right = ctk.CTkFrame(header_card, fg_color="transparent")
        h_right.pack(side="right", padx=12, pady=10)

        ctk.CTkButton(
            h_right,
            text="☑️  Marcar / Desmarcar Todas",
            width=185,
            height=34,
            corner_radius=8,
            fg_color=COLOR_SLATE_BTN,
            hover_color=COLOR_SLATE_BTN_HOVER,
            font=ctk.CTkFont(size=12),
            command=self._select_all_proforma,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="🚀  Emitir Proforma...",
            width=185,
            height=34,
            corner_radius=8,
            fg_color=COLOR_SUCCESS,
            hover_color=COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_emit_proforma_modal,
        ).pack(side="left", padx=4)

        # Barra de Filtros de Proforma
        filter_card = ctk.CTkFrame(
            self.tab_proforma, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        filter_card.pack(fill="x", side="top", pady=(0, 8))

        f_bar = ctk.CTkFrame(filter_card, fg_color="transparent")
        f_bar.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(f_bar, text="Agencia:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=0, padx=(0, 4), pady=2
        )
        self.prof_cliente = ctk.CTkComboBox(
            f_bar, width=130, height=30, values=["LBH"], command=lambda _v: self._on_proforma_client_change()
        )
        self.prof_cliente.grid(row=0, column=1, padx=4, pady=2)

        ctk.CTkLabel(f_bar, text="Nave:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=2, padx=(6, 4), pady=2
        )
        self.prof_nave = ctk.CTkComboBox(
            f_bar, width=210, height=30, values=["TODAS"], command=lambda _v: self._search_proforma_ops()
        )
        self.prof_nave.grid(row=0, column=3, padx=4, pady=2)

        ctk.CTkLabel(f_bar, text="Estado:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=4, padx=(6, 4), pady=2
        )
        self.prof_estado_flt = ctk.CTkComboBox(
            f_bar,
            width=145,
            height=30,
            values=["Todas", "Solo sin Proforma", "Ya Proformadas"],
            command=lambda _v: self._search_proforma_ops(),
        )
        self.prof_estado_flt.set("Todas")
        self.prof_estado_flt.grid(row=0, column=5, padx=4, pady=2)

        ctk.CTkLabel(f_bar, text="Desde:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=6, padx=(6, 3), pady=2
        )
        self.prof_desde = ctk.CTkEntry(f_bar, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.prof_desde.grid(row=0, column=7, padx=3, pady=2)

        ctk.CTkLabel(f_bar, text="Hasta:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=8, padx=(4, 3), pady=2
        )
        self.prof_hasta = ctk.CTkEntry(f_bar, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.prof_hasta.grid(row=0, column=9, padx=3, pady=2)

        ctk.CTkButton(
            f_bar, text="🔍 Buscar", width=85, height=30, fg_color=COLOR_PRIMARY, command=self._search_proforma_ops
        ).grid(row=0, column=10, padx=4, pady=2)

        ctk.CTkButton(
            f_bar,
            text="✖ Limpiar",
            width=78,
            height=30,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            command=self._clear_proforma_filters,
        ).grid(row=0, column=11, padx=3, pady=2)

        # Barra inferior compacta de totales en vivo
        bottom_bar = ctk.CTkFrame(
            self.tab_proforma, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        bottom_bar.pack(fill="x", side="bottom", pady=(8, 0))

        self.prof_totals_lbl = ctk.CTkLabel(
            bottom_bar,
            text="Seleccionadas: 0   |   Subtotal: $0.00 USD   |   IVA (19%): $0.00 USD   |   TOTAL: $0.00 USD",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_NAVY,
        )
        self.prof_totals_lbl.pack(side="left", padx=16, pady=12)

        ctk.CTkButton(
            bottom_bar,
            text="🚀  Configurar y Emitir Proforma",
            width=235,
            height=36,
            corner_radius=8,
            fg_color=COLOR_NAVY,
            hover_color=COLOR_NAVY_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_emit_proforma_modal,
        ).pack(side="right", padx=14, pady=10)

        # Tabla central amplia
        mid_card = ctk.CTkFrame(
            self.tab_proforma, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        mid_card.pack(fill="both", expand=True)

        mid_header = ctk.CTkFrame(mid_card, fg_color=COLOR_CARD_ALT, corner_radius=6, height=32)
        mid_header.pack(fill="x", padx=8, pady=(8, 4))
        self.prof_step2_lbl = ctk.CTkLabel(
            mid_header,
            text="Haz clic sobre las maniobras para incluirlas [✓] o excluirlas [ ] de la Proforma",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_TEXT_MAIN,
        )
        self.prof_step2_lbl.pack(side="left", padx=10, pady=4)

        p_cols = ("sel", "id", "fecha", "horario", "tt", "nave", "servicio", "lancha", "total_usd", "proforma_smc")
        self.prof_tree = ttk.Treeview(mid_card, columns=p_cols, show="headings")
        self._configure_tree_tags(self.prof_tree)

        for col, title, w in [
            ("sel", "INCLUIR", 68),
            ("id", "ID", 48),
            ("fecha", "FECHA", 95),
            ("horario", "HORARIO (INICIO - TÉRMINO)", 170),
            ("tt", "TT", 78),
            ("nave", "NAVE ATENDIDA", 165),
            ("servicio", "TIPO SERVICIO", 165),
            ("lancha", "LANCHA", 120),
            ("total_usd", "TOTAL USD", 95),
            ("proforma_smc", "PROFORMA ASIGNADA", 185),
        ]:
            self.prof_tree.heading(col, text=title)
            self.prof_tree.column(col, width=w)

        vsb = ttk.Scrollbar(mid_card, orient="vertical", command=self.prof_tree.yview)
        self.prof_tree.configure(yscrollcommand=vsb.set)
        self.prof_tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        vsb.pack(side="right", fill="y", padx=(0, 8), pady=(0, 8))
        self.prof_tree.bind("<ButtonRelease-1>", self._toggle_proforma_row)

    def _on_proforma_client_change(self) -> None:
        codigo = self.prof_cliente.get().strip()
        ops = self.db.list_operaciones(cliente=codigo)
        naves = sorted({op.nave for op in ops if op.nave})
        values = ["TODAS", *naves] if naves else ["TODAS"]
        self.prof_nave.configure(values=values)
        if "SHUN XING 17" in naves:
            self.prof_nave.set("SHUN XING 17")
        elif naves:
            self.prof_nave.set(naves[0])
        else:
            self.prof_nave.set("TODAS")
        self._search_proforma_ops()

    def _clear_proforma_filters(self) -> None:
        self.prof_desde.delete(0, "end")
        self.prof_hasta.delete(0, "end")
        self.prof_estado_flt.set("Todas")
        self.prof_nave.set("TODAS")
        self._search_proforma_ops()

    def _search_proforma_ops(self) -> None:
        cliente = self.prof_cliente.get().strip()
        nave = self.prof_nave.get().strip()
        estado_mode = self.prof_estado_flt.get()
        ops = self.db.list_operaciones(
            fecha_desde=self.prof_desde.get().strip() or None,
            fecha_hasta=self.prof_hasta.get().strip() or None,
            cliente=cliente or None,
            nave=None if nave in ("", "TODAS") else nave,
            solo_sin_proforma=(estado_mode == "Solo sin Proforma"),
        )
        if estado_mode == "Ya Proformadas":
            ops = [op for op in ops if op.proforma_smc.strip()]

        self._proforma_ops_map = {op.id: op for op in ops if op.id is not None}
        unbilled = {op.id for op in ops if op.id is not None and not op.proforma_smc.strip()}
        self._proforma_selected_ids = unbilled if unbilled else set(self._proforma_ops_map.keys())
        self._render_proforma_tree()

    def _render_proforma_tree(self) -> None:
        self.prof_tree.delete(*self.prof_tree.get_children())
        for op_id, op in self._proforma_ops_map.items():
            is_sel = op_id in self._proforma_selected_ids
            mark = "[✓]" if is_sel else "[ ]"
            if op.proforma_smc.strip():
                tag = "BILLED_ROW"
            else:
                tag = "SELECTED_ROW" if is_sel else "EVEN"
            self.prof_tree.insert(
                "",
                "end",
                iid=str(op_id),
                tags=(tag,),
                values=(
                    mark,
                    op.id,
                    op.fecha,
                    f"{op.hrs_inicio} - {op.hrs_termino}",
                    op.total_time,
                    op.nave,
                    op.servicio,
                    op.lancha,
                    f"${op.total_usd:,.2f}",
                    op.proforma_smc or "Sin Proforma",
                ),
            )
        selected_ops = [self._proforma_ops_map[i] for i in self._proforma_selected_ids if i in self._proforma_ops_map]
        totals = calculate_proforma_totals([op.total_usd for op in selected_ops])
        self.prof_step2_lbl.configure(
            text=f"Mostrando {len(self._proforma_ops_map)} maniobras • {len(selected_ops)} seleccionada(s) para facturar"
        )
        self.prof_totals_lbl.configure(
            text=(
                f"Seleccionadas: {len(selected_ops)}   |   "
                f"Subtotal: ${totals['subtotal_usd']:,.2f} USD   |   "
                f"IVA (19%): ${totals['iva_usd']:,.2f} USD   |   "
                f"TOTAL: ${totals['total_usd']:,.2f} USD"
            )
        )

    def _toggle_proforma_row(self, event: object) -> None:
        row_id = self.prof_tree.identify_row(event.y)  # type: ignore[attr-defined]
        if not row_id:
            return
        op_id = int(row_id)
        if op_id in self._proforma_selected_ids:
            self._proforma_selected_ids.remove(op_id)
        else:
            self._proforma_selected_ids.add(op_id)
        self._render_proforma_tree()

    def _select_all_proforma(self) -> None:
        if len(self._proforma_selected_ids) == len(self._proforma_ops_map):
            self._proforma_selected_ids.clear()
        else:
            self._proforma_selected_ids = set(self._proforma_ops_map.keys())
        self._render_proforma_tree()

    def _open_emit_proforma_modal(self) -> None:
        if not self._proforma_selected_ids:
            self._show_warning("Sin Selección", "Marca al menos una maniobra [✓] en la tabla antes de emitir la Proforma.")
            return
        selected_ops = [self._proforma_ops_map[i] for i in sorted(self._proforma_selected_ids) if i in self._proforma_ops_map]
        cliente_cod = self.prof_cliente.get().strip() or selected_ops[0].cliente
        nave_sel = self.prof_nave.get().strip()
        nave = selected_ops[0].nave if nave_sel in ("", "TODAS") else nave_sel

        EmitirProformaModal(
            parent=self,
            cliente_codigo=cliente_cod,
            nave_nombre=nave,
            selected_ops=selected_ops,
            on_emitted=self._refresh_all_views,
        )

    # =========================================================================
    # SECCIÓN 3: ÓRDENES DE COMPRA (FILTROS + TABLA + MODAL DE EMISIÓN)
    # =========================================================================
    def _build_tab_orden_compra(self) -> None:
        header_card = ctk.CTkFrame(
            self.tab_oc, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        header_card.pack(fill="x", side="top", pady=(0, 8))

        h_left = ctk.CTkFrame(header_card, fg_color="transparent")
        h_left.pack(side="left", padx=14, pady=10)
        ctk.CTkLabel(
            h_left,
            text="🚤 Órdenes de Compra (Lanchas Subcontratadas)",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_TEAL,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            h_left,
            text="Liquida pagos a proveedores externos de lanchas (ej. BUCA LAUREL) en Excel y PDF",
            font=ctk.CTkFont(size=11),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w")

        h_right = ctk.CTkFrame(header_card, fg_color="transparent")
        h_right.pack(side="right", padx=12, pady=10)

        ctk.CTkButton(
            h_right,
            text="➕  Agregar Maniobra Externa",
            width=195,
            height=34,
            corner_radius=8,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self._open_operacion_modal(default_lancha=self.oc_lancha.get().strip() or "BUCA LAUREL"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="☑️  Marcar Todas",
            width=125,
            height=34,
            corner_radius=8,
            fg_color=COLOR_SLATE_BTN,
            hover_color=COLOR_SLATE_BTN_HOVER,
            font=ctk.CTkFont(size=12),
            command=self._select_all_oc,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            h_right,
            text="🚀  Emitir OC...",
            width=145,
            height=34,
            corner_radius=8,
            fg_color=COLOR_TEAL,
            hover_color=COLOR_TEAL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_emit_oc_modal,
        ).pack(side="left", padx=4)

        # Barra de Filtros de Órdenes de Compra
        filter_card = ctk.CTkFrame(
            self.tab_oc, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        filter_card.pack(fill="x", side="top", pady=(0, 8))

        f_bar = ctk.CTkFrame(filter_card, fg_color="transparent")
        f_bar.pack(fill="x", padx=12, pady=8)

        ctk.CTkLabel(
            f_bar, text="Lancha Externa:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).grid(row=0, column=0, padx=(0, 4), pady=2)
        self.oc_lancha = ctk.CTkComboBox(
            f_bar, width=155, height=30, values=["BUCA LAUREL"], command=lambda _v: self._search_oc_ops()
        )
        self.oc_lancha.grid(row=0, column=1, padx=4, pady=2)

        ctk.CTkLabel(
            f_bar, text="Mostrar:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).grid(row=0, column=2, padx=(6, 4), pady=2)
        self.oc_estado_flt = ctk.CTkComboBox(
            f_bar,
            width=185,
            height=30,
            values=["Pendientes de OC", "Todas (incl. liquidadas)"],
            command=lambda _v: self._search_oc_ops(),
        )
        self.oc_estado_flt.set("Pendientes de OC")
        self.oc_estado_flt.grid(row=0, column=3, padx=4, pady=2)

        ctk.CTkLabel(f_bar, text="Nave:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=4, padx=(6, 3), pady=2
        )
        self.oc_nave_flt = ctk.CTkEntry(f_bar, width=130, height=30, placeholder_text="Buscar nave...")
        self.oc_nave_flt.grid(row=0, column=5, padx=3, pady=2)
        self.oc_nave_flt.bind("<KeyRelease>", lambda _e: self._search_oc_ops())

        ctk.CTkLabel(f_bar, text="Desde:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=6, padx=(6, 3), pady=2
        )
        self.oc_desde = ctk.CTkEntry(f_bar, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.oc_desde.grid(row=0, column=7, padx=3, pady=2)

        ctk.CTkLabel(f_bar, text="Hasta:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED).grid(
            row=0, column=8, padx=(4, 3), pady=2
        )
        self.oc_hasta = ctk.CTkEntry(f_bar, width=92, height=30, placeholder_text="YYYY-MM-DD")
        self.oc_hasta.grid(row=0, column=9, padx=3, pady=2)

        ctk.CTkButton(
            f_bar, text="🔍 Buscar", width=85, height=30, fg_color=COLOR_PRIMARY, command=self._search_oc_ops
        ).grid(row=0, column=10, padx=4, pady=2)

        ctk.CTkButton(
            f_bar,
            text="✖ Limpiar",
            width=78,
            height=30,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            command=self._clear_oc_filters,
        ).grid(row=0, column=11, padx=3, pady=2)

        # Barra inferior compacta de totales en vivo
        bottom_bar = ctk.CTkFrame(
            self.tab_oc, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        bottom_bar.pack(fill="x", side="bottom", pady=(8, 0))

        self.oc_totals_lbl = ctk.CTkLabel(
            bottom_bar,
            text="Seleccionadas: 0   |   Subtotal OC: $0.00 USD   |   IVA (19%): $0.00 USD   |   TOTAL OC: $0.00 USD",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_NAVY,
        )
        self.oc_totals_lbl.pack(side="left", padx=16, pady=12)

        ctk.CTkButton(
            bottom_bar,
            text="🚀  Configurar y Emitir OC",
            width=225,
            height=36,
            corner_radius=8,
            fg_color=COLOR_TEAL,
            hover_color=COLOR_TEAL_HOVER,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_emit_oc_modal,
        ).pack(side="right", padx=14, pady=10)

        # Tabla central amplia
        mid_card = ctk.CTkFrame(
            self.tab_oc, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        mid_card.pack(fill="both", expand=True)

        mid_header = ctk.CTkFrame(mid_card, fg_color=COLOR_CARD_ALT, corner_radius=6, height=32)
        mid_header.pack(fill="x", padx=8, pady=(8, 4))
        self.oc_step2_lbl = ctk.CTkLabel(
            mid_header,
            text="Maniobras de lancha externa disponibles para Orden de Compra",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_TEXT_MAIN,
        )
        self.oc_step2_lbl.pack(side="left", padx=10, pady=4)

        o_cols = (
            "sel",
            "id",
            "fecha",
            "horario",
            "tt",
            "nave",
            "cliente",
            "servicio",
            "lancha",
            "total_usd",
            "oc_folio",
        )
        self.oc_tree = ttk.Treeview(mid_card, columns=o_cols, show="headings")
        self._configure_tree_tags(self.oc_tree)

        for col, title, w in [
            ("sel", "INCLUIR", 65),
            ("id", "ID", 45),
            ("fecha", "FECHA", 92),
            ("horario", "HORARIO", 150),
            ("tt", "TT", 75),
            ("nave", "NAVE ATENDIDA", 155),
            ("cliente", "AGENCIA", 105),
            ("servicio", "TIPO SERVICIO", 150),
            ("lancha", "LANCHA EXTERNA", 120),
            ("total_usd", "COSTO USD", 92),
            ("oc_folio", "ESTADO / FOLIO OC", 155),
        ]:
            self.oc_tree.heading(col, text=title)
            self.oc_tree.column(col, width=w)

        vsb = ttk.Scrollbar(mid_card, orient="vertical", command=self.oc_tree.yview)
        self.oc_tree.configure(yscrollcommand=vsb.set)
        self.oc_tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        vsb.pack(side="right", fill="y", padx=(0, 8), pady=(0, 8))
        self.oc_tree.bind("<ButtonRelease-1>", self._toggle_oc_row)

    def _clear_oc_filters(self) -> None:
        self.oc_desde.delete(0, "end")
        self.oc_hasta.delete(0, "end")
        self.oc_nave_flt.delete(0, "end")
        self.oc_estado_flt.set("Pendientes de OC")
        self._search_oc_ops()

    def _search_oc_ops(self) -> None:
        lancha = self.oc_lancha.get().strip()
        only_pending = self.oc_estado_flt.get() == "Pendientes de OC"
        ops = self.db.list_operaciones(
            fecha_desde=self.oc_desde.get().strip() or None,
            fecha_hasta=self.oc_hasta.get().strip() or None,
            nave=self.oc_nave_flt.get().strip() or None,
            lancha=lancha or None,
            solo_lancha_externa_pendiente_oc=only_pending,
        )
        self._oc_ops_map = {op.id: op for op in ops if op.id is not None}
        pending_ids = {op.id for op in ops if op.id is not None and not op.oc_proveedor_folio.strip()}
        self._oc_selected_ids = pending_ids if pending_ids else set(self._oc_ops_map.keys())
        self._render_oc_tree()

    def _render_oc_tree(self) -> None:
        self.oc_tree.delete(*self.oc_tree.get_children())
        for op_id, op in self._oc_ops_map.items():
            is_sel = op_id in self._oc_selected_ids
            mark = "[✓]" if is_sel else "[ ]"
            if op.oc_proveedor_folio.strip():
                tag = "PAID_OC_ROW"
            else:
                tag = "SELECTED_ROW" if is_sel else "EVEN"
            self.oc_tree.insert(
                "",
                "end",
                iid=str(op_id),
                tags=(tag,),
                values=(
                    mark,
                    op.id,
                    op.fecha,
                    f"{op.hrs_inicio} - {op.hrs_termino}",
                    op.total_time,
                    op.nave,
                    op.cliente,
                    op.servicio,
                    op.lancha,
                    f"${op.total_usd:,.2f}",
                    op.oc_proveedor_folio or "Pendiente",
                ),
            )
        selected_ops = [self._oc_ops_map[i] for i in self._oc_selected_ids if i in self._oc_ops_map]
        totals = calculate_proforma_totals([op.total_usd for op in selected_ops])
        if not self._oc_ops_map and self.oc_estado_flt.get() == "Pendientes de OC":
            self.oc_step2_lbl.configure(
                text="No hay maniobras pendientes de OC • Cambia 'Mostrar' a 'Todas' o agrega una maniobra externa"
            )
        else:
            self.oc_step2_lbl.configure(
                text=f"Mostrando {len(self._oc_ops_map)} maniobras • {len(selected_ops)} seleccionada(s) para liquidar"
            )
        self.oc_totals_lbl.configure(
            text=(
                f"Seleccionadas: {len(selected_ops)}   |   "
                f"Subtotal OC: ${totals['subtotal_usd']:,.2f} USD   |   "
                f"IVA (19%): ${totals['iva_usd']:,.2f} USD   |   "
                f"TOTAL OC: ${totals['total_usd']:,.2f} USD"
            )
        )

    def _toggle_oc_row(self, event: object) -> None:
        row_id = self.oc_tree.identify_row(event.y)  # type: ignore[attr-defined]
        if not row_id:
            return
        op_id = int(row_id)
        if op_id in self._oc_selected_ids:
            self._oc_selected_ids.remove(op_id)
        else:
            self._oc_selected_ids.add(op_id)
        self._render_oc_tree()

    def _select_all_oc(self) -> None:
        if len(self._oc_selected_ids) == len(self._oc_ops_map):
            self._oc_selected_ids.clear()
        else:
            self._oc_selected_ids = set(self._oc_ops_map.keys())
        self._render_oc_tree()

    def _open_emit_oc_modal(self) -> None:
        if not self._oc_selected_ids:
            self._show_warning("Sin Selección", "Marca al menos una maniobra [✓] de lancha externa para emitir la OC.")
            return
        selected_ops = [self._oc_ops_map[i] for i in sorted(self._oc_selected_ids) if i in self._oc_ops_map]
        EmitirOCModal(
            parent=self,
            lancha_nombre=self.oc_lancha.get().strip() or selected_ops[0].lancha,
            selected_ops=selected_ops,
            on_emitted=self._refresh_all_views,
        )

    # =========================================================================
    # SECCIÓN 4: TARIFARIOS (CON FILTRO POR CLIENTE + MODAL) Y DASHBOARD
    # =========================================================================
    def _build_tab_tarifas_resumen(self) -> None:
        self.tab_tarifas.grid_columnconfigure(0, weight=5)
        self.tab_tarifas.grid_columnconfigure(1, weight=6)
        self.tab_tarifas.grid_rowconfigure(0, weight=1)

        # Panel Izquierdo: Catálogo de Tarifarios con Filtro por Cliente y Modal
        left = ctk.CTkFrame(
            self.tab_tarifas, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        top_l = ctk.CTkFrame(left, fg_color="transparent")
        top_l.pack(fill="x", padx=12, pady=(12, 6))

        tl_title = ctk.CTkFrame(top_l, fg_color="transparent")
        tl_title.pack(side="left")
        ctk.CTkLabel(
            tl_title,
            text="💲 Catálogo de Tarifarios (USD)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLOR_NAVY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            tl_title,
            text="Doble clic sobre una tarifa para modificarla",
            font=ctk.CTkFont(size=10),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkButton(
            top_l,
            text="➕  Agregar Tarifa",
            width=135,
            height=32,
            corner_radius=8,
            fg_color=COLOR_SUCCESS,
            hover_color=COLOR_SUCCESS_HOVER,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._open_new_tariff_modal,
        ).pack(side="right", padx=(4, 0))

        # Barra de Filtros de Tarifarios (Por Cliente + Búsqueda de Servicio)
        t_filter = ctk.CTkFrame(left, fg_color=COLOR_CARD_ALT, corner_radius=8, border_width=1, border_color=COLOR_BORDER)
        t_filter.pack(fill="x", padx=10, pady=(2, 6))

        ctk.CTkLabel(
            t_filter, text="Cliente:", font=ctk.CTkFont(size=11, weight="bold"), text_color=COLOR_TEXT_MUTED
        ).pack(side="left", padx=(8, 4), pady=7)

        self.tar_flt_cliente = ctk.CTkComboBox(
            t_filter,
            width=125,
            height=28,
            values=["TODOS"],
            command=lambda _v: self._load_tariffs_table(),
        )
        self.tar_flt_cliente.set("TODOS")
        self.tar_flt_cliente.pack(side="left", padx=4, pady=7)

        self.tar_flt_servicio = ctk.CTkEntry(
            t_filter, width=155, height=28, placeholder_text="🔍 Filtrar servicio..."
        )
        self.tar_flt_servicio.pack(side="left", fill="x", expand=True, padx=4, pady=7)
        self.tar_flt_servicio.bind("<KeyRelease>", lambda _e: self._load_tariffs_table())

        ctk.CTkButton(
            t_filter,
            text="✖",
            width=30,
            height=28,
            fg_color="#E2E8F0",
            hover_color="#CBD5E1",
            text_color=COLOR_TEXT_MAIN,
            command=self._clear_tariff_filters,
        ).pack(side="right", padx=(2, 8), pady=7)

        self.tar_count_lbl = ctk.CTkLabel(
            left,
            text="Mostrando 0 tarifas",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        )
        self.tar_count_lbl.pack(fill="x", padx=14, pady=(0, 4))

        tar_tbl_frame = ctk.CTkFrame(left, fg_color="transparent")
        tar_tbl_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tar_tree = ttk.Treeview(tar_tbl_frame, columns=("cliente", "servicio", "valor_usd"), show="headings")
        self._configure_tree_tags(self.tar_tree)
        self.tar_tree.heading("cliente", text="AGENCIA CLIENTE")
        self.tar_tree.heading("servicio", text="TIPO DE SERVICIO")
        self.tar_tree.heading("valor_usd", text="TARIFA BASE USD")
        self.tar_tree.column("cliente", width=115)
        self.tar_tree.column("servicio", width=205)
        self.tar_tree.column("valor_usd", width=110, anchor="e")

        tar_vsb = ttk.Scrollbar(tar_tbl_frame, orient="vertical", command=self.tar_tree.yview)
        self.tar_tree.configure(yscrollcommand=tar_vsb.set)
        self.tar_tree.pack(side="left", fill="both", expand=True)
        tar_vsb.pack(side="right", fill="y")
        self.tar_tree.bind("<Double-1>", lambda _e: self._edit_selected_tariff())

        # Panel Derecho: Dashboard Gráfico de Barras + Reporte Ejecutivo
        right = ctk.CTkFrame(
            self.tab_tarifas, fg_color=COLOR_CARD, corner_radius=10, border_width=1, border_color=COLOR_BORDER
        )
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        top_r = ctk.CTkFrame(right, fg_color="transparent")
        top_r.pack(fill="x", padx=12, pady=(12, 6))

        tr_title = ctk.CTkFrame(top_r, fg_color="transparent")
        tr_title.pack(side="left")
        ctk.CTkLabel(
            tr_title,
            text="📊 Dashboard Comercial y Flota",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLOR_NAVY,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            tr_title,
            text="Participación de facturación USD por agencia, lancha y servicio",
            font=ctk.CTkFont(size=10),
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkButton(
            top_r,
            text="🔄 Actualizar",
            width=105,
            height=30,
            corner_radius=8,
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._load_summary_panel,
        ).pack(side="right")

        self.bars_container = ctk.CTkFrame(
            right, fg_color=COLOR_CARD_ALT, corner_radius=8, border_width=1, border_color=COLOR_BORDER
        )
        self.bars_container.pack(fill="x", padx=10, pady=(2, 6))

        self.summary_box = ctk.CTkTextbox(
            right,
            font=ctk.CTkFont(family=_mono_font_family(), size=11),
            fg_color=COLOR_CARD_ALT,
            border_width=1,
            border_color=COLOR_BORDER,
            corner_radius=8,
        )
        self.summary_box.pack(fill="both", expand=True, padx=10, pady=(2, 10))

    def _open_new_tariff_modal(self) -> None:
        current_filter = self.tar_flt_cliente.get().strip()
        initial_client = None if current_filter in ("", "TODOS") else current_filter
        TarifaFormModal(
            parent=self,
            cliente_inicial=initial_client,
            on_saved=self._refresh_all_views,
        )

    def _edit_selected_tariff(self) -> None:
        sel = self.tar_tree.selection()
        if not sel:
            return
        vals = self.tar_tree.item(sel[0], "values")
        if vals:
            TarifaFormModal(
                parent=self,
                cliente_inicial=str(vals[0]),
                servicio_inicial=str(vals[1]),
                valor_inicial=str(vals[2]).replace("$", "").replace(",", ""),
                on_saved=self._refresh_all_views,
            )

    def _clear_tariff_filters(self) -> None:
        self.tar_flt_cliente.set("TODOS")
        self.tar_flt_servicio.delete(0, "end")
        self._load_tariffs_table()

    def _load_tariffs_table(self) -> None:
        self.tar_tree.delete(*self.tar_tree.get_children())
        selected_client = self.tar_flt_cliente.get().strip()
        service_query = self.tar_flt_servicio.get().strip().upper()

        client_arg = None if selected_client in ("", "TODOS") else selected_client
        tariffs = self.db.list_tariffs(cliente_codigo=client_arg)
        if service_query:
            tariffs = [t for t in tariffs if service_query in t.servicio.upper()]

        for idx, t in enumerate(tariffs):
            tag = "EVEN" if idx % 2 == 0 else "ODD"
            self.tar_tree.insert("", "end", tags=(tag,), values=(t.codigo_agencia, t.servicio, f"${t.valor_usd:,.2f}"))

        scope = f"Cliente: {selected_client}" if client_arg else "Todos los clientes"
        self.tar_count_lbl.configure(text=f"Mostrando {len(tariffs)} tarifa(s) • {scope}")

    def _load_summary_panel(self) -> None:
        summary = self.db.get_operations_summary()

        for child in self.bars_container.winfo_children():
            child.destroy()

        total_ops = sum(int(r["cantidad"] or 0) for r in summary["por_cliente"])
        total_usd = sum(float(r["total_usd"] or 0.0) for r in summary["por_cliente"])

        for row in summary["por_cliente"][:5]:
            cname = str(row["cliente"])
            qty = int(row["cantidad"] or 0)
            usd = float(row["total_usd"] or 0.0)
            ratio = (usd / total_usd) if total_usd > 0 else 0.0

            b_row = ctk.CTkFrame(self.bars_container, fg_color="transparent")
            b_row.pack(fill="x", padx=10, pady=4)

            ctk.CTkLabel(
                b_row, text=f"{cname} ({qty})", width=125, anchor="w", font=ctk.CTkFont(size=11, weight="bold")
            ).pack(side="left")

            pbar = ctk.CTkProgressBar(b_row, height=10, progress_color=COLOR_PRIMARY)
            pbar.pack(side="left", fill="x", expand=True, padx=8)
            pbar.set(ratio)

            ctk.CTkLabel(
                b_row,
                text=f"${usd:,.0f} USD ({ratio * 100:.1f}%)",
                width=148,
                anchor="e",
                font=ctk.CTkFont(size=11),
            ).pack(side="right")

        lines: list[str] = []
        lines.append("=== RESUMEN POR CLIENTE / AGENCIA ===")
        lines.append(f"{'CLIENTE':<18} {'MANIOBRAS':>10} {'TOTAL USD':>16}")
        lines.append("-" * 46)
        for row in summary["por_cliente"]:
            qty = int(row["cantidad"] or 0)
            usd = float(row["total_usd"] or 0.0)
            lines.append(f"{str(row['cliente']):<18} {qty:>10d} ${usd:>14,.2f}")
        lines.append("-" * 46)
        lines.append(f"{'TOTAL GENERAL':<18} {total_ops:>10d} ${total_usd:>14,.2f}\n")

        lines.append("=== RESUMEN POR LANCHA (FLOTA PROPIA VS EXTERNA) ===")
        lines.append(f"{'LANCHA':<18} {'MANIOBRAS':>10} {'TOTAL USD':>16}")
        lines.append("-" * 46)
        for row in summary["por_lancha"]:
            lines.append(
                f"{str(row['lancha']):<18} {int(row['cantidad'] or 0):>10d} ${float(row['total_usd'] or 0.0):>14,.2f}"
            )
        lines.append("")

        lines.append("=== RESUMEN POR TIPO DE SERVICIO ===")
        lines.append(f"{'SERVICIO':<26} {'MANIOBRAS':>10} {'TOTAL USD':>14}")
        lines.append("-" * 52)
        for row in summary["por_servicio"]:
            lines.append(
                f"{str(row['servicio']):<26} {int(row['cantidad'] or 0):>10d} ${float(row['total_usd'] or 0.0):>12,.2f}"
            )

        self.summary_box.configure(state="normal")
        self.summary_box.delete("1.0", "end")
        self.summary_box.insert("1.0", "\n".join(lines))
        self.summary_box.configure(state="disabled")

    def _update_kpi_cards(self) -> None:
        all_ops = self.db.list_operaciones()
        total_ops = len(all_ops)
        total_usd = sum(o.total_usd for o in all_ops)
        sin_proforma = sum(1 for o in all_ops if not o.proforma_smc.strip() and o.estado != "INTERNO")
        pend_oc = len(self.db.list_operaciones(solo_lancha_externa_pendiente_oc=True))

        self.kpi_ops_val.configure(text=f"{total_ops:,}")
        self.kpi_usd_val.configure(text=f"${total_usd:,.2f}")
        self.kpi_pending_prof_val.configure(text=f"{sin_proforma:,}")
        self.kpi_pending_oc_val.configure(text=f"{pend_oc:,}")

    def _refresh_all_views(self) -> None:
        clientes = [c.codigo_agencia for c in self.db.list_clientes()]
        lanchas_all = [l.nombre for l in self.db.list_lanchas()]
        lanchas_ext = [l.nombre for l in self.db.list_lanchas(solo_externas=True)]

        self.flt_cliente.configure(values=["TODOS", *clientes])
        self.flt_lancha.configure(values=["TODAS", *lanchas_all])

        self.prof_cliente.configure(values=clientes)
        if clientes and self.prof_cliente.get() not in clientes:
            self.prof_cliente.set("LBH" if "LBH" in clientes else clientes[0])
        self._on_proforma_client_change()

        if lanchas_ext:
            self.oc_lancha.configure(values=lanchas_ext)
            if self.oc_lancha.get() not in lanchas_ext:
                self.oc_lancha.set(lanchas_ext[0])
        self._search_oc_ops()

        self.tar_flt_cliente.configure(values=["TODOS", *clientes])
        if self.tar_flt_cliente.get() not in ("TODOS", *clientes):
            self.tar_flt_cliente.set("TODOS")

        self._load_operations_table()
        self._load_tariffs_table()
        self._load_summary_panel()
        self._update_kpi_cards()


def main() -> None:
    """Punto de entrada de la interfaz gráfica."""
    app = SMCOperacionesApp()
    app.mainloop()


if __name__ == "__main__":
    main()

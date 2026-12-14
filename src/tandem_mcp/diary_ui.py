"""Spanish desktop diary. Run with python -m tandem_mcp.diary_ui on Windows."""

import os
import sqlite3
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk
from zoneinfo import ZoneInfo

from .dates import Invalid, timestamp
from .diary import MEAL_FIELDS, MEAL_LIMIT, Journal, make

ZONE = ZoneInfo("Europe/Madrid")
DAY = timedelta(days=1)
DATE = "%d/%m/%Y"
MODES = {
    "point": "Momento puntual",
    "interval": "Franja horaria",
    "day": "Día completo",
    "meal": "Comida con bolo",
}
TAGS = {
    "point": ("deporte", "fiebre", "excursion", "cole"),
    "interval": ("futbol", "deporte", "natacion", "parque", "educacion_fisica"),
    "day": ("enfermo", "fiebre", "resfriado", "vacaciones", "cole"),
    "meal": ("macarrones", "pizza", "arroz", "lentejas"),
}
SLOTS = [f"{hour:02}:{minute:02}" for hour in range(24) for minute in (0, 15, 30, 45)]


def local(value):
    return datetime.fromisoformat(value).astimezone(ZONE)


def day(value):
    return datetime.strptime(value.strip(), DATE).date()


def display_time(dt):
    return dt.strftime("%H:%M:%S" if dt.second else "%H:%M")


def present(at, data):
    start = local(at)
    mode = data.get("mode", "point")
    end = local(data["end_at"]) if data.get("end_at") else None
    if mode == "day":
        last = (end.date() - DAY).strftime(DATE) if end else "En curso"
        return start.strftime(DATE), last
    first = f"{start:{DATE}}  {display_time(start)}"
    last = "En curso" if data.get("open_ended") else "—"
    if end:
        last = f"{end:{DATE}}  {display_time(end)}"
    return first, last


def summary(at, data):
    start, end = present(at, data)
    label = MODES[data.get("mode", "point")]
    title = f"«{data['tag']}» · {label}\n{start}" + (
        f"  →  {end}" if end != "—" else ""
    )
    return "\n".join(
        [
            title,
            *(f"{name} · {data[k]}" for k, name in MEAL_FIELDS.items() if k in data),
        ]
    )


class DiaryForm:
    def __init__(self, root, path):
        self.journal = Journal(path)
        self.root = root
        self.original = None
        self.choices = []
        self.entries = {}
        root.title("TandemMCP · Diario y acontecimientos")
        root.minsize(650, 485)
        root.option_add("*Font", "{Segoe UI} 10")
        style = ttk.Style(root)
        style.configure(
            "Title.TLabel", font=("Segoe UI", 18, "bold"), foreground="#12695f"
        )
        style.configure("TNotebook.Tab", padding=(15, 7))
        style.configure("Treeview", rowheight=27)
        style.configure("TButton", padding=(8, 5))
        main = ttk.Frame(root, padding=16)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="Diario de acontecimientos", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            main,
            text="Historial activo   ·   Hora de Madrid   ·   Las etiquetas se comparten con el cliente MCP.",
        ).pack(anchor="w", pady=(0, 12))
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True)
        edit = ttk.Frame(self.tabs, padding=14)
        history = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(edit, text="Nueva anotación")
        self.tabs.add(history, text="Historial")
        self.edit_tab = edit
        self.history_tab = history
        self.status = tk.StringVar()
        ttk.Label(
            main, textvariable=self.status, wraplength=640, foreground="#12695f"
        ).pack(anchor="w", pady=(10, 0))

        self.mode = tk.StringVar()
        radios = ttk.Frame(edit)
        radios.pack(fill="x", pady=(0, 12))
        for mode, label in MODES.items():
            ttk.Radiobutton(
                radios, text=label, variable=self.mode, value=mode, command=self.switch
            ).pack(side="left", padx=(0, 11))
        self.tag = tk.StringVar()
        tagrow = ttk.Frame(edit)
        tagrow.pack(fill="x")
        ttk.Label(tagrow, text="Etiqueta", width=15).pack(side="left")
        self.tagbox = ttk.Combobox(tagrow, textvariable=self.tag, width=26)
        self.tagbox.pack(side="left")
        ttk.Label(tagrow, text="   Elige una o escribe la tuya").pack(side="left")
        self.start = tk.StringVar()
        self.end = tk.StringVar()
        self.begin = tk.StringVar()
        self.finish = tk.StringVar()
        self.ongoing = tk.BooleanVar()
        dates = ttk.Frame(edit)
        dates.pack(fill="x", pady=(10, 2))
        self.date_label = ttk.Label(dates, width=15)
        self.date_label.grid(row=0, column=0, sticky="w")
        self.last_label = ttk.Label(dates, text="Fin", width=15)
        self.last_label.grid(row=1, column=0, sticky="w")
        self.date_widgets = []
        self.clocks = []
        for i, (datevar, timevar) in enumerate(
            ((self.start, self.begin), (self.end, self.finish))
        ):
            entry = ttk.Entry(dates, textvariable=datevar, width=15)
            entry.grid(row=i, column=1, pady=5, sticky="w")
            clock = ttk.Combobox(
                dates, textvariable=timevar, width=10, values=SLOTS, height=8
            )
            clock.grid(row=i, column=2, padx=10)
            self.date_widgets.append(entry)
            self.clocks.append(clock)
        self.check = ttk.Checkbutton(
            dates, text="Sigue en curso", variable=self.ongoing, command=self.visibility
        )
        self.check.grid(row=1, column=3, sticky="w")
        self.mealrow = ttk.Frame(dates)
        self.mealrow.grid(row=2, column=0, columnspan=4, sticky="w", pady=4)
        self.combo = ttk.Combobox(self.mealrow, state="readonly", width=46)
        self.combo.pack(side="left")
        ttk.Button(self.mealrow, text="Cargar bolos", command=self.load).pack(
            side="left", padx=8
        )
        self.details = ttk.Frame(dates)
        self.details.grid(row=3, column=0, columnspan=4, sticky="ew")
        self.details.columnconfigure(1, weight=1)
        self.fields = {}
        for i, (key, label) in enumerate(MEAL_FIELDS.items()):
            ttk.Label(self.details, text=label, width=15).grid(
                row=i, column=0, sticky="w"
            )
            box = tk.Text(
                self.details,
                height=2,
                width=42,
                wrap="word",
                undo=True,
                font=("Segoe UI", 10),
                relief="solid",
                borderwidth=1,
                padx=4,
                pady=2,
                takefocus=True,
            )
            box.grid(row=i, column=1, sticky="ew", pady=3)
            box.bind("<Tab>", lambda e: self.next_field(e.widget))
            counter = ttk.Label(self.details, width=9, anchor="e")
            counter.grid(row=i, column=2)
            box.bind("<<Modified>>", lambda e, c=counter: self.count(e.widget, c))
            self.count(box, counter)
            self.fields[key] = box
        self.hint = tk.StringVar()
        ttk.Label(edit, textvariable=self.hint, wraplength=580).pack(anchor="w", pady=5)
        actions = ttk.Frame(edit)
        actions.pack(fill="x", side="bottom", pady=(8, 0))
        self.submit_button = tk.Button(
            actions,
            text="Revisar y guardar",
            command=self.submit,
            bg="#086a62",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=15,
            pady=6,
        )
        self.submit_button.pack(side="left")
        ttk.Button(actions, text="Cancelar y limpiar", command=self.reset).pack(
            side="left", padx=8
        )

        filters = ttk.Frame(history)
        filters.pack(fill="x", pady=(0, 8))
        ttk.Label(filters, text="Buscar en el diario").pack(side="left")
        self.search = tk.StringVar()
        ttk.Entry(filters, textvariable=self.search, width=22).pack(side="left", padx=8)
        self.only_open = tk.BooleanVar()
        ttk.Checkbutton(
            filters,
            text="Solo en curso",
            variable=self.only_open,
            command=self.populate,
        ).pack(side="left")
        ttk.Button(filters, text="Actualizar", command=self.refresh).pack(side="right")
        table = ttk.Frame(history)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            table,
            columns=("tag", "mode", "start", "end"),
            show="headings",
            height=7,
            selectmode="browse",
        )
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        for key, title, width in (
            ("tag", "Etiqueta", 135),
            ("mode", "Tipo", 136),
            ("start", "Inicio", 161),
            ("end", "Fin", 161),
        ):
            self.tree.heading(key, text=title, anchor="w")
            self.tree.column(key, width=width, minwidth=95, anchor="w")
        buttons = ttk.Frame(history)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="Editar", command=self.edit).pack(side="left")
        ttk.Button(
            buttons, text="Finalizar periodo…", command=lambda: self.edit(close=True)
        ).pack(side="left", padx=8)
        ttk.Button(buttons, text="Eliminar…", command=self.remove).pack(side="right")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.search.trace_add("write", lambda *args: self.populate())
        self.tabs.bind("<<NotebookTabChanged>>", self.tab_changed)
        self.start.trace_add("write", self.changed_date)
        self.last_start = ""
        self.reset()

    @staticmethod
    def next_field(widget):
        widget.tk_focusNext().focus_set()
        return "break"

    @staticmethod
    def count(box, counter):
        length = len(box.get("1.0", "end-1c"))
        counter.configure(
            text=f"{length}/{MEAL_LIMIT}",
            foreground="#aa2626" if length > MEAL_LIMIT else "#526361",
        )
        box.edit_modified(False)

    def detail_values(self):
        return {key: box.get("1.0", "end-1c") for key, box in self.fields.items()}

    def tab_changed(self, event):
        if self.tabs.select() == str(self.history_tab):
            self.refresh()
        else:
            self.status.set("")

    def changed_date(self, *args):
        if self.end.get() == self.last_start:
            self.end.set(self.start.get())
        self.last_start = self.start.get()
        self.choices = []
        self.combo.configure(values=[])
        self.combo.set("")

    def switch(self):
        self.ongoing.set(False)
        self.status.set("")
        self.visibility()
        if self.mode.get() == "meal":
            self.load()

    def visibility(self):
        mode = self.mode.get()
        period = mode in ("day", "interval")
        self.tagbox.configure(values=TAGS[mode])
        self.date_label.configure(text="Inicio" if period else "Fecha")
        self.last_label.configure(text="Último día" if mode == "day" else "Fin")
        for widget, visible in [
            (self.clocks[0], mode in ("point", "interval")),
            (self.last_label, period),
            (self.date_widgets[1], period),
            (self.check, period),
            (self.clocks[1], mode == "interval"),
            (self.mealrow, mode == "meal"),
            (self.details, mode == "meal"),
        ]:
            if visible:
                widget.grid()
            else:
                widget.grid_remove()
        for widget in (self.date_widgets[1], self.clocks[1]):
            widget.configure(state="disabled" if self.ongoing.get() else "normal")
        self.hint.set(
            {
                "day": "Incluye el último día completo. Marca «Sigue en curso» si todavía no sabes cuándo terminará.",
                "point": "Fecha en DD/MM/AAAA. Selecciona la hora o escríbela en formato HH:MM.",
                "interval": "Elige horas de la lista o escribe HH:MM. Si termina después de medianoche, cambia la fecha de fin.",
                "meal": "Elige el bolo con hidratos. Platos y observaciones son opcionales y se comparten con el cliente MCP.",
            }[mode]
        )

    def reset(self):
        now = datetime.now(ZONE)
        self.original = None
        self.tabs.tab(self.edit_tab, text="Nueva anotación")
        self.submit_button.configure(text="Revisar y guardar")
        self.mode.set("point")
        self.start.set(now.strftime(DATE))
        self.end.set(self.start.get())
        self.begin.set(now.strftime("%H:%M"))
        self.finish.set(now.strftime("%H:%M"))
        self.tag.set("")
        for box in self.fields.values():
            box.delete("1.0", "end")
            box.edit_reset()
        self.switch()
        self.tagbox.focus_set()

    def load(self):
        self.choices = []
        self.combo.set("")
        self.combo.configure(values=[])
        try:
            d = day(self.start.get())
            a, b = (timestamp(f"{x}T00:00", ZONE) for x in (d, d + DAY))
            self.choices = self.journal.meals(a, b)
            self.combo.configure(
                values=[
                    f"{local(at):%H:%M:%S %Z}   ·   {data['carb_grams']:g} g   ·   {data['completion_status'] or 'sin estado'}"
                    for at, data in self.choices
                ]
            )
            self.status.set(
                "Elige el bolo de esa comida."
                if self.choices
                else "No hay bolos con hidratos importados para esa fecha."
            )
        except (OSError, ValueError, sqlite3.Error, OverflowError):
            self.status.set("Revisa la fecha y el historial de la bomba.")

    def value(self):
        mode = self.mode.get()
        start = day(self.start.get())
        tag = self.tag.get().strip().lower()
        opened = self.ongoing.get() and mode in ("day", "interval")
        if mode == "meal":
            i = self.combo.current()
            if i < 0:
                raise Invalid("Selecciona un bolo de comida.")
            return make(
                tag or "comida", mode, self.choices[i][0], details=self.detail_values()
            )
        if any(self.detail_values().values()):
            raise Invalid(
                "Vuelve a Comida con bolo para guardar o vaciar los detalles."
            )
        last = (
            day(self.end.get()) if not opened and mode in ("day", "interval") else None
        )
        if mode == "day":
            return make(tag, mode, str(start), str(last) if last else "", opened=opened)

        def as_time(d, clock, original):
            if original:
                dt = local(original)
                if dt.date() == d and clock == display_time(dt):
                    return original
            return f"{d}T{clock.strip()}"

        first = as_time(
            start, self.begin.get(), self.original.at if self.original else None
        )
        end = (
            as_time(
                last,
                self.finish.get(),
                self.original.data.get("end_at") if self.original else None,
            )
            if last
            else ""
        )
        return make(tag, mode, first, end, opened=opened)

    def confirm(self, text):
        if len(text) > 350 or text.count("\n") > 10:
            from tkinter.scrolledtext import ScrolledText

            dialog = tk.Toplevel(self.root)
            dialog.title("Confirmar en el diario")
            dialog.transient(self.root)
            preview = ScrolledText(
                dialog, width=60, height=16, wrap="word", font=("Segoe UI", 10)
            )
            preview.pack(fill="both", expand=True, padx=12, pady=12)
            preview.insert("1.0", text)
            preview.configure(state="disabled")
            accepted = tk.BooleanVar(dialog, False)

            def accept():
                accepted.set(True)
                dialog.destroy()

            ttk.Button(dialog, text="Cancelar", command=dialog.destroy).pack(
                side="left", padx=12, pady=8
            )
            ttk.Button(dialog, text="Confirmar", command=accept).pack(
                side="right", padx=12, pady=8
            )
            dialog.bind("<Escape>", lambda e: dialog.destroy())
            dialog.grab_set()
            dialog.wait_window()
            return accepted.get()
        return messagebox.askyesno(
            "Confirmar en el diario", text, parent=self.root, default="no"
        )

    def submit(self):
        try:
            event = self.value()
            old = self.original
            message = (
                ("Guardar cambios" if old else "Añadir al diario")
                + "\n\n"
                + summary(event.at, event.data)
            )
            if not self.confirm(message):
                return
            saved = self.journal.save(event, old)
            if not saved:
                self.status.set("La anotación ya existe. No se ha duplicado.")
                return
            self.reset()
            self.status.set(
                ("Cambios guardados" if old else "Anotación guardada")
                + " · "
                + event.data["tag"]
            )
        except Invalid as exc:
            self.status.set(str(exc))
        except (ValueError, OverflowError):
            self.status.set("Revisa las fechas (DD/MM/AAAA) y las horas (HH:MM).")
        except (OSError, sqlite3.Error):
            self.status.set("No se pudo guardar. Comprueba el acceso al historial.")

    def refresh(self):
        try:
            self.entries = {str(e.id): e for e in self.journal.entries()}
            self.populate()
        except (Invalid, OSError, sqlite3.Error):
            self.entries.clear()
            self.populate()
            self.status.set("No se pudo leer el historial. Vuelve a abrir el diario.")

    def populate(self):
        self.tree.delete(*self.tree.get_children())
        term = self.search.get().strip().casefold()
        for key, e in self.entries.items():
            data = e.data
            if (
                not any(
                    term in data.get(k, "").casefold() for k in ("tag", *MEAL_FIELDS)
                )
                or self.only_open.get()
                and not data.get("open_ended")
            ):
                continue
            self.tree.insert(
                "",
                "end",
                iid=key,
                values=(
                    data["tag"],
                    MODES[data.get("mode", "point")],
                    *present(e.at, data),
                ),
            )
        self.status.set(f"Anotaciones visibles · {len(self.tree.get_children())}")

    def selected(self):
        items = self.tree.selection()
        if not items:
            self.status.set("Selecciona una anotación de la lista.")
            return None
        return self.entries[items[0]]

    def edit(self, close=False):
        entry = self.selected()
        if not entry:
            return
        data = entry.data
        if close and not data.get("open_ended"):
            self.status.set("Selecciona un periodo que siga en curso.")
            return
        if data.get("tz", ZONE.key) != ZONE.key:
            self.status.set(
                "Este día se importó con otra zona horaria. No se modificará desde Madrid."
            )
            return
        if (self.tag.get() or any(self.detail_values().values())) and not self.confirm(
            "¿Descartar los cambios pendientes del formulario?"
        ):
            return
        self.reset()
        self.original = entry
        mode = data.get("mode", "point")
        first = local(entry.at)
        end = local(data["end_at"]) if data.get("end_at") else datetime.now(ZONE)
        if mode == "day" and data.get("end_at"):
            end -= DAY
        self.mode.set(mode)
        self.start.set(first.strftime(DATE))
        self.begin.set(display_time(first))
        self.end.set(end.strftime(DATE))
        self.finish.set(display_time(end))
        self.tag.set(data["tag"])
        self.ongoing.set(bool(data.get("open_ended")) and not close)
        self.visibility()
        if mode == "meal":
            for key, box in self.fields.items():
                box.insert("1.0", data.get(key, ""))
                box.edit_reset()
            self.load()
            for i, (at, _) in enumerate(self.choices):
                if at == entry.at:
                    self.combo.current(i)
                    break
        self.tabs.tab(self.edit_tab, text="Editar anotación")
        self.submit_button.configure(text="Revisar cambios")
        self.tabs.select(self.edit_tab)

    def remove(self):
        entry = self.selected()
        if not entry or not self.confirm(
            "¿Eliminar esta anotación del diario? No se puede deshacer.\n\n"
            + summary(entry.at, entry.data)
        ):
            return
        try:
            self.journal.delete(entry)
            if self.original == entry:
                self.reset()
            self.refresh()
            self.status.set("Anotación eliminada.")
        except Invalid as exc:
            self.status.set(str(exc))
        except (OSError, sqlite3.Error):
            self.status.set("No se pudo eliminar la anotación.")


def main():
    root = tk.Tk()
    root.withdraw()
    try:
        DiaryForm(
            root, Path(os.environ["LOCALAPPDATA"]) / "TandemMCP" / "history.sqlite3"
        )
    except (OSError, sqlite3.Error, Invalid):
        messagebox.showerror(
            "Diario",
            "No se encuentra el historial. Importa una exportación de Tandem antes de abrir el diario.",
        )
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()

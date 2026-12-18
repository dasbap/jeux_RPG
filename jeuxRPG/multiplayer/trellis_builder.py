import os
import queue
import subprocess
import sys
import tempfile
import threading
from contextlib import suppress
from pathlib import Path

from .trellis_adapter import (
    ProviderState,
    TrellisAdapter,
    TrellisConfig,
    TrellisInterrupted,
    TrellisStatus,
    is_valid_glb,
)


def save_glb(destination, data):
    target = Path(destination)
    if target.suffix.lower() != ".glb":
        raise ValueError("Le fichier de destination doit porter l'extension .glb.")
    if not is_valid_glb(data):
        raise ValueError("Le résultat n'est pas un fichier GLB valide.")
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{target.stem}-", suffix=".tmp", dir=target.parent
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        with suppress(OSError):
            os.unlink(temporary)
        raise
    return target


class TrellisBuilderTab:
    def __init__(self, controller, notebook):
        self.controller = controller
        self.frame = self.controller.ttk.Frame(notebook, padding=18)
        notebook.add(self.frame, text="Génération TRELLIS.2")
        self.page = str(self.frame)
        self.events = queue.Queue()
        self.cancel_event = None
        self.worker = None
        self.monitor_done = None
        self.result = None
        self.preview_path = None
        self.closed = False
        self.config = TrellisConfig.from_environment()
        self.adapter = TrellisAdapter(self.config)
        self.image_path = self.controller.tk.StringVar(value="")
        self.url = self.controller.tk.StringVar(value=self.config.base_url or "")
        self.state_text = self.controller.tk.StringVar(value="En attente")
        self.detail_text = self.controller.tk.StringVar(
            value="Le fournisseur local n'est pas démarré par le Builder."
        )
        self.progress_text = self.controller.tk.StringVar(
            value="Progression non disponible"
        )
        self.progress_value = self.controller.tk.DoubleVar(value=0)
        self._build()
        self._schedule_poll()

    def _build(self):
        ttk = self.controller.ttk
        ttk.Label(
            self.frame, text="Génération 3D locale", font=("TkDefaultFont", 16, "bold")
        ).pack(anchor="w")
        ttk.Label(
            self.frame,
            text=(
                "Envoyez une image à une installation TRELLIS.2 déjà démarrée sur "
                "cet appareil. Le Builder ne l'installe ni ne la lance."
            ),
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(5, 16))
        provider = ttk.LabelFrame(self.frame, text="Serveur local", padding=10)
        provider.pack(fill="x", pady=(0, 12))
        ttk.Label(provider, text="URL HTTP locale").grid(row=0, column=0, sticky="w")
        ttk.Entry(provider, textvariable=self.url, width=38).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        self.check_button = ttk.Button(
            provider, text="Vérifier la disponibilité", command=self.check_server
        )
        self.check_button.grid(row=0, column=2, padx=(4, 0))
        provider.columnconfigure(1, weight=1)
        source = ttk.LabelFrame(self.frame, text="Image source", padding=10)
        source.pack(fill="x", pady=(0, 12))
        ttk.Entry(source, textvariable=self.image_path).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(source, text="Choisir une image…", command=self.choose_image).pack(
            side="left", padx=(8, 0)
        )
        ttk.Label(source, text="PNG, JPEG, WEBP ou BMP · 25 Mio maximum").pack(
            anchor="w", pady=(8, 0)
        )
        status = ttk.LabelFrame(self.frame, text="Génération", padding=10)
        status.pack(fill="x", pady=(0, 12))
        ttk.Label(
            status, textvariable=self.state_text, font=("TkDefaultFont", 11, "bold")
        ).pack(anchor="w")
        ttk.Label(
            status, textvariable=self.detail_text, wraplength=760, justify="left"
        ).pack(anchor="w", pady=(4, 8))
        self.progress = ttk.Progressbar(
            status, maximum=100, variable=self.progress_value, mode="determinate"
        )
        self.progress.pack(fill="x")
        ttk.Label(status, textvariable=self.progress_text).pack(anchor="w", pady=(4, 0))
        actions = ttk.Frame(self.frame)
        actions.pack(fill="x", pady=(4, 8))
        self.generate_button = ttk.Button(
            actions, text="Générer le modèle 3D", command=self.generate
        )
        self.generate_button.pack(side="left")
        self.cancel_button = ttk.Button(
            actions, text="Annuler la génération", command=self.cancel, state="disabled"
        )
        self.cancel_button.pack(side="left", padx=8)
        self.preview_button = ttk.Button(
            actions, text="Prévisualiser le GLB", command=self.preview, state="disabled"
        )
        self.preview_button.pack(side="left")
        self.save_button = ttk.Button(
            actions, text="Enregistrer le GLB…", command=self.save, state="disabled"
        )
        self.save_button.pack(side="left", padx=8)
        ttk.Label(
            self.frame,
            text=(
                "Le résultat reste en mémoire tant que vous ne choisissez pas "
                "« Enregistrer le GLB ». La prévisualisation ouvre une copie temporaire "
                "dans l'application GLB associée à votre système."
            ),
            wraplength=760,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

    def _configure_adapter(self):
        url = self.url.get().strip()
        config = TrellisConfig(
            base_url=url or None,
            timeout=self.config.timeout,
            generation_timeout=self.config.generation_timeout,
            poll_interval=self.config.poll_interval,
        )
        if config != self.config:
            self.adapter.close()
            self.config = config
            self.adapter = TrellisAdapter(config)

    def choose_image(self):
        from tkinter import filedialog

        selected = filedialog.askopenfilename(
            parent=self.frame.winfo_toplevel(),
            title="Choisir l'image source",
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp *.bmp"),
                ("Tous les fichiers", "*.*"),
            ],
        )
        if selected:
            self.image_path.set(selected)

    def _set_state(self, state, detail="", progress=None, busy=False):
        self.state_text.set(state)
        self.detail_text.set(detail)
        if progress is None:
            self.progress_value.set(0)
            self.progress_text.set("Progression non fournie par le fournisseur")
        else:
            self.progress_value.set(max(0, min(100, float(progress))))
            self.progress_text.set(f"{self.progress_value.get():.0f} %")
        self.generate_button.configure(state="disabled" if busy else "normal")
        self.check_button.configure(state="disabled" if busy else "normal")
        self.cancel_button.configure(
            state="normal" if state == "Traitement" else "disabled"
        )
        available = self.result is not None
        self.preview_button.configure(state="normal" if available else "disabled")
        self.save_button.configure(state="normal" if available else "disabled")

    def _schedule_poll(self):
        if not self.closed:
            self.frame.after(100, self._drain_events)

    def _drain_events(self):
        if self.closed:
            return
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "availability":
                status = value
                if status.state == ProviderState.READY:
                    self._set_state(
                        "En attente",
                        "Serveur TRELLIS.2 disponible"
                        + (f" · {status.detail}" if status.detail else ""),
                        status.progress,
                        busy=status.busy,
                    )
                elif status.state == ProviderState.ABSENT:
                    self._set_state("En attente", status.detail)
                else:
                    self._set_state("Erreur", status.detail)
            elif kind == "progress":
                status = value
                if status.progress is not None:
                    self.progress_value.set(float(status.progress))
                    self.progress_text.set(f"{float(status.progress):.0f} %")
                if status.detail:
                    self.detail_text.set(status.detail)
            elif kind == "result":
                self.result = value
                self._set_state("Résultat", "Modèle GLB reçu et validé.", 100)
            elif kind == "cancelled":
                self.result = None
                self._set_state("Annulation", value, busy=False)
            elif kind == "error":
                self.result = None
                self._set_state("Erreur", value)
            elif kind == "check_done":
                self.check_button.configure(state="normal")
        self._schedule_poll()

    def check_server(self):
        try:
            self._configure_adapter()
        except ValueError as error:
            self._set_state("Erreur", str(error))
            return
        self.check_button.configure(state="disabled")
        self._set_state("Vérification", "Vérification du serveur local…", busy=True)

        def probe():
            try:
                self.events.put(("availability", self.adapter.status()))
            finally:
                self.events.put(("check_done", None))

        threading.Thread(target=probe, daemon=True).start()

    def generate(self):
        source = Path(self.image_path.get()).expanduser()
        if not source.is_file():
            self._set_state("Erreur", "Choisissez une image source existante.")
            return
        if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            self._set_state("Erreur", "Format d'image non pris en charge.")
            return
        try:
            if source.stat().st_size > 25 * 1024 * 1024:
                raise ValueError("L'image dépasse la limite de 25 Mio.")
            self._configure_adapter()
        except (OSError, ValueError) as error:
            self._set_state("Erreur", str(error))
            return
        if not self.config.base_url:
            self._set_state(
                "Erreur",
                "Configurez RPG_TRELLIS_URL ou saisissez l'URL du serveur local.",
            )
            return
        self.result = None
        self.cancel_event = threading.Event()
        self.monitor_done = threading.Event()
        self._set_state("Traitement", "Envoi de l'image au serveur local…", busy=True)

        def monitor():
            while not self.monitor_done.wait(1):
                try:
                    self.events.put(("progress", self.adapter.status()))
                except Exception as error:
                    self.events.put(
                        ("progress", TrellisStatus(ProviderState.ERROR, str(error)))
                    )

        def run():
            threading.Thread(target=monitor, daemon=True).start()
            try:
                result = self.adapter.generate(
                    source, source.name, cancel_event=self.cancel_event
                )
                self.events.put(("result", result))
            except TrellisInterrupted as error:
                self.events.put(("cancelled", str(error) or "Génération annulée."))
            except Exception as error:
                self.events.put(("error", str(error)))
            finally:
                self.monitor_done.set()

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def cancel(self):
        if self.cancel_event is None or self.cancel_event.is_set():
            return
        self.cancel_event.set()
        self._set_state(
            "Annulation", "Demande d'interruption envoyée au serveur…", busy=True
        )
        threading.Thread(target=self.adapter.interrupt, daemon=True).start()

    def preview(self):
        if self.result is None:
            return
        try:
            descriptor, path = tempfile.mkstemp(
                prefix="jeux-rpg-trellis-", suffix=".glb"
            )
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(self.result.data)
            self.preview_path = Path(path)
            if sys.platform == "win32":
                os.startfile(str(self.preview_path))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(self.preview_path)])
            else:
                subprocess.Popen(
                    ["xdg-open", str(self.preview_path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except (OSError, AttributeError) as error:
            self.controller.messagebox.showerror(
                "Prévisualisation GLB",
                f"Aucune application locale n'a pu ouvrir le GLB : {error}",
                parent=self.frame.winfo_toplevel(),
            )

    def save(self):
        if self.result is None:
            return
        from tkinter import filedialog

        destination = filedialog.asksaveasfilename(
            parent=self.frame.winfo_toplevel(),
            title="Enregistrer le modèle GLB",
            defaultextension=".glb",
            initialfile=self.result.filename or "model.glb",
            filetypes=[("Modèle glTF binaire", "*.glb")],
        )
        if not destination:
            return
        try:
            saved = save_glb(destination, self.result.data)
        except (OSError, ValueError) as error:
            self.controller.messagebox.showerror(
                "Enregistrement GLB", str(error), parent=self.frame.winfo_toplevel()
            )
            return
        self._set_state("Résultat", f"Modèle enregistré : {saved}", 100)

    def close(self):
        self.closed = True
        if self.cancel_event is not None:
            self.cancel_event.set()
        self.adapter.close()
        if self.preview_path is not None:
            with suppress(OSError):
                self.preview_path.unlink(missing_ok=True)

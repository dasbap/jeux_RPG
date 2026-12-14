# ruff: noqa: I001
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import wave


REPOSITORY_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
AUDIO_ROOT = os.path.join(REPOSITORY_ROOT, "projects", "audio", "foley")


def load_audio_catalog(root=AUDIO_ROOT):
    root = os.path.realpath(root)
    catalog_path = os.path.join(root, "catalog.json")
    sources_path = os.path.join(root, "sources.json")
    recipes_path = os.path.join(root, "recipes.json")
    with open(catalog_path, encoding="utf-8") as stream:
        catalog = json.load(stream)
    with open(sources_path, encoding="utf-8") as stream:
        sources = json.load(stream)
    with open(recipes_path, encoding="utf-8") as stream:
        recipes = json.load(stream)
    assets = catalog.get("assets")
    if (
        not isinstance(assets, dict)
        or not isinstance(sources, dict)
        or not isinstance(recipes, dict)
    ):
        raise ValueError(
            "Catalogue audio invalide : assets, sources et recettes doivent être des objets."
        )
    for identifier, asset in assets.items():
        if (
            not isinstance(identifier, str)
            or not isinstance(asset, dict)
            or not isinstance(asset.get("file"), str)
        ):
            raise ValueError(f"Entrée audio invalide : {identifier}")
        resolve_audio_path(root, asset["file"])
    return catalog, sources, recipes


def resolve_audio_path(root, relative_path):
    root = os.path.realpath(root)
    path = os.path.realpath(os.path.join(root, relative_path))
    if os.path.commonpath((root, path)) != root:
        raise ValueError("Le chemin audio sort du dossier de la bibliothèque.")
    return path


def validate_wav(path):
    path = os.fspath(path)
    if os.path.splitext(path)[1].lower() != ".wav":
        raise ValueError("Seuls les fichiers WAV sont actuellement pris en charge.")
    try:
        with wave.open(str(path), "rb") as audio:
            if (
                audio.getnframes() <= 0
                or audio.getframerate() <= 0
                or audio.getnchannels() not in (1, 2)
            ):
                raise ValueError(
                    "Le WAV doit contenir des données mono ou stéréo valides."
                )
            return {
                "channels": audio.getnchannels(),
                "sample_rate": audio.getframerate(),
                "duration": audio.getnframes() / audio.getframerate(),
                "frames": audio.getnframes(),
            }
    except (wave.Error, EOFError) as error:
        raise ValueError(f"Fichier WAV illisible : {error}") from error


def audio_identifier(filename):
    value = os.path.splitext(os.path.basename(filename))[0].lower()
    value = re.sub(r"[^a-z0-9]+", "_", value).strip("_")
    return value[:56] or "audio"


def build_audio_layer(source, gain=1.0, speed=1.0, offset=0.0):
    gain, speed, offset = float(gain), float(speed), float(offset)
    if not 0 <= gain <= 2:
        raise ValueError("Le gain doit être compris entre 0 et 2.")
    if not 0.25 <= speed <= 3:
        raise ValueError("La vitesse doit être comprise entre 0,25 et 3.")
    if not 0 <= offset <= 10:
        raise ValueError("Le décalage doit être compris entre 0 et 10 secondes.")
    if not isinstance(source, str) or not source:
        raise ValueError("Identifiant de source audio invalide.")
    return {"source": source, "gain": gain, "speed": speed, "offset": offset}


def write_json(path, value):
    path = os.fspath(path)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, path)


def write_audio_indexes(root, catalog, sources):
    paths = (os.path.join(root, "catalog.json"), os.path.join(root, "sources.json"))
    previous = {}
    for path in paths:
        if os.path.exists(path):
            with open(path, "rb") as stream:
                previous[path] = stream.read()
        else:
            previous[path] = None
    try:
        write_json(paths[0], catalog)
        write_json(paths[1], sources)
    except OSError:
        for path, previous_content in previous.items():
            if previous_content is None:
                if os.path.exists(path):
                    os.remove(path)
            else:
                with open(path, "wb") as stream:
                    stream.write(previous_content)
        raise


class ControllerAudioMixin:
    def create_audio_tab(self, notebook):
        page = self.ttk.Frame(notebook, padding=12)
        notebook.add(page, text="Audio / Foley")
        page.columnconfigure(0, weight=3)
        page.columnconfigure(1, weight=2)
        page.rowconfigure(1, weight=1)
        self.audio_root = AUDIO_ROOT
        self.audio_catalog = {}
        self.audio_sources = {}
        self.audio_recipes = {}
        self.audio_process = None
        self.audio_selected = None
        self.audio_search = self.tk.StringVar()
        self.audio_category = self.tk.StringVar(value="Toutes")
        self.audio_status = self.tk.StringVar(value="")
        self.audio_recipe = self.tk.StringVar()
        self.audio_recipe_new = self.tk.StringVar()
        self.audio_gain = self.tk.StringVar(value="1.0")
        self.audio_speed = self.tk.StringVar(value="1.0")
        self.audio_offset = self.tk.StringVar(value="0.0")
        self.ttk.Label(
            page,
            text="Bibliothèque de fichiers audio — prévisualisez les WAV et construisez les recettes utilisées par le jeu.",
            wraplength=1000,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        browser = self.ttk.LabelFrame(page, text="Fichiers audio", padding=8)
        browser.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        browser.columnconfigure(0, weight=1)
        browser.rowconfigure(2, weight=1)
        filters = self.ttk.Frame(browser)
        filters.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.ttk.Entry(filters, textvariable=self.audio_search).pack(
            side="left", fill="x", expand=True
        )
        self.audio_category_combo = self.ttk.Combobox(
            filters,
            textvariable=self.audio_category,
            values=["Toutes"],
            state="readonly",
            width=16,
        )
        self.audio_category_combo.pack(side="left", padx=(8, 0))
        self.audio_search.trace_add("write", lambda *_: self.refresh_audio_list())
        self.audio_category.trace_add("write", lambda *_: self.refresh_audio_list())
        columns = ("category", "duration", "license")
        self.audio_table = self.ttk.Treeview(
            browser, columns=columns, show="tree headings", selectmode="browse"
        )
        self.audio_table.heading("#0", text="Identifiant / fichier")
        self.audio_table.heading("category", text="Catégorie")
        self.audio_table.heading("duration", text="Durée")
        self.audio_table.heading("license", text="Licence")
        self.audio_table.column("#0", width=240, minwidth=140)
        self.audio_table.column("category", width=100, stretch=False)
        self.audio_table.column("duration", width=75, stretch=False)
        self.audio_table.column("license", width=100, stretch=False)
        self.audio_table.grid(row=2, column=0, sticky="nsew")
        scroll = self.ttk.Scrollbar(
            browser, orient="vertical", command=self.audio_table.yview
        )
        scroll.grid(row=2, column=1, sticky="ns")
        self.audio_table.configure(yscrollcommand=scroll.set)
        self.audio_table.bind("<<TreeviewSelect>>", self.select_audio)
        self.audio_table.bind("<Double-1>", lambda event: self.preview_audio())
        controls = self.ttk.Frame(browser)
        controls.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        self.ttk.Button(
            controls, text="Importer un WAV…", command=self.import_audio
        ).pack(side="left")
        self.ttk.Button(controls, text="Écouter", command=self.preview_audio).pack(
            side="left", padx=5
        )
        self.ttk.Button(controls, text="Arrêter", command=self.stop_audio).pack(
            side="left"
        )
        self.ttk.Button(
            controls, text="Métadonnées…", command=self.edit_audio_metadata
        ).pack(side="right")
        details = self.ttk.LabelFrame(page, text="Détails et recettes", padding=10)
        details.grid(row=1, column=1, sticky="nsew")
        details.columnconfigure(0, weight=1)
        details.rowconfigure(1, weight=1)
        self.audio_details = self.tk.Text(
            details, height=10, wrap="word", state="disabled"
        )
        self.audio_details.grid(row=0, column=0, sticky="ew")
        recipe_box = self.ttk.LabelFrame(
            details, text="Ajouter à une composition", padding=8
        )
        recipe_box.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        recipe_box.columnconfigure(0, weight=1)
        self.ttk.Label(recipe_box, text="Recette existante").grid(
            row=0, column=0, sticky="w"
        )
        self.audio_recipe_combo = self.ttk.Combobox(
            recipe_box, textvariable=self.audio_recipe, state="readonly"
        )
        self.audio_recipe_combo.grid(row=1, column=0, sticky="ew", pady=(3, 8))
        self.ttk.Label(recipe_box, text="Ou créer une recette").grid(
            row=2, column=0, sticky="w"
        )
        self.ttk.Entry(recipe_box, textvariable=self.audio_recipe_new).grid(
            row=3, column=0, sticky="ew", pady=(3, 8)
        )
        layer_controls = self.ttk.Frame(recipe_box)
        layer_controls.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        for label, variable, low, high, increment in (
            ("Gain", self.audio_gain, 0, 2, 0.05),
            ("Vitesse", self.audio_speed, 0.25, 3, 0.05),
            ("Décalage (s)", self.audio_offset, 0, 10, 0.05),
        ):
            group = self.ttk.Frame(layer_controls)
            group.pack(side="left", fill="x", expand=True, padx=(0, 5))
            self.ttk.Label(group, text=label).pack(anchor="w")
            self.ttk.Spinbox(
                group,
                textvariable=variable,
                from_=low,
                to=high,
                increment=increment,
                width=8,
            ).pack(fill="x")
        self.ttk.Button(
            recipe_box,
            text="Ajouter le son sélectionné",
            command=self.add_audio_to_recipe,
        ).grid(row=5, column=0, sticky="ew")
        self.ttk.Label(
            recipe_box,
            text="Chaque ajout crée une couche indépendante. Les filtres et découpes avancés restent modifiables dans recipes.json.",
            wraplength=320,
            justify="left",
        ).grid(row=6, column=0, sticky="w", pady=(8, 0))
        self.ttk.Label(page, textvariable=self.audio_status, wraplength=1000).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        self.reload_audio_library()
        return page

    def reload_audio_library(self):
        try:
            self.audio_catalog, self.audio_sources, self.audio_recipes = (
                load_audio_catalog(self.audio_root)
            )
            self.audio_recipe_combo.configure(values=sorted(self.audio_recipes))
            categories = sorted(
                {
                    asset.get("category", "—")
                    for asset in self.audio_catalog["assets"].values()
                }
            )
            self.audio_category_combo.configure(values=["Toutes", *categories])
            if self.audio_category.get() not in ("Toutes", *categories):
                self.audio_category.set("Toutes")
            self.refresh_audio_list()
            self.audio_status.set(
                f"{len(self.audio_catalog['assets'])} fichier(s) référencé(s) · {len(self.audio_recipes)} recette(s) · {self.audio_root}"
            )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.audio_status.set(f"Bibliothèque audio indisponible : {error}")

    def refresh_audio_list(self):
        if not hasattr(self, "audio_table") or not self.audio_catalog:
            return
        query = self.audio_search.get().strip().lower()
        category = self.audio_category.get()
        self.audio_table.delete(*self.audio_table.get_children())
        for identifier, asset in sorted(self.audio_catalog["assets"].items()):
            file_path = resolve_audio_path(self.audio_root, asset["file"])
            tags = " ".join(asset.get("tags", []))
            haystack = (
                f"{identifier} {asset['file']} {asset.get('author', '')} {tags}".lower()
            )
            if query and query not in haystack:
                continue
            if category != "Toutes" and asset.get("category") != category:
                continue
            try:
                duration = validate_wav(file_path)["duration"]
                duration_label = f"{duration:.2f} s"
            except (OSError, ValueError):
                duration_label = "Manquant / invalide"
            self.audio_table.insert(
                "",
                "end",
                iid=identifier,
                text=f"{identifier} · {os.path.basename(asset['file'])}",
                values=(
                    asset.get("category", "—"),
                    duration_label,
                    asset.get("license", "—"),
                ),
            )

    def select_audio(self, event=None):
        selected = self.audio_table.selection()
        if not selected:
            return
        identifier = selected[0]
        self.audio_selected = identifier
        asset = self.audio_catalog["assets"][identifier]
        source = self.audio_sources.get(identifier, {})
        path = resolve_audio_path(self.audio_root, asset["file"])
        try:
            info = validate_wav(path)
            file_info = (
                f"{info['duration']:.2f} s · {info['sample_rate']} Hz · "
                f"{info['channels']} canal/canaux"
            )
        except (OSError, ValueError) as error:
            file_info = f"Fichier indisponible : {error}"
        text = "\n".join(
            (
                f"Identifiant : {identifier}",
                f"Fichier : {asset['file']}",
                f"Catégorie : {asset.get('category', '—')}",
                f"Tags : {', '.join(asset.get('tags', [])) or '—'}",
                f"Auteur : {source.get('author', asset.get('author', '—'))}",
                f"Licence : {source.get('license', asset.get('license', '—'))}",
                f"Source : {source.get('page', asset.get('source', '—'))}",
                f"Audio : {file_info}",
            )
        )
        self.audio_details.configure(state="normal")
        self.audio_details.delete("1.0", "end")
        self.audio_details.insert("1.0", text)
        self.audio_details.configure(state="disabled")

    def preview_audio(self):
        if not self.audio_selected:
            return
        asset = self.audio_catalog["assets"][self.audio_selected]
        path = resolve_audio_path(self.audio_root, asset["file"])
        try:
            validate_wav(path)
            self.stop_audio()
            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(
                    str(path), winsound.SND_FILENAME | winsound.SND_ASYNC
                )
            else:
                player = (
                    shutil.which("afplay")
                    if sys.platform == "darwin"
                    else shutil.which("paplay") or shutil.which("aplay")
                )
                if not player:
                    raise RuntimeError(
                        "Installez paplay ou aplay pour prévisualiser les WAV."
                    )
                self.audio_process = subprocess.Popen(
                    [player, str(path)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            self.audio_status.set(f"Lecture : {self.audio_selected}")
        except (OSError, RuntimeError, ValueError) as error:
            self.messagebox.showerror("Aperçu audio", str(error), parent=self.root)

    def stop_audio(self):
        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(None, winsound.SND_PURGE)
            except RuntimeError:
                pass
        process = getattr(self, "audio_process", None)
        if process is not None and process.poll() is None:
            process.terminate()
            self.audio_process = None

    def import_audio(self):
        from tkinter import filedialog

        source_path = filedialog.askopenfilename(
            parent=self.root,
            title="Importer un fichier WAV",
            filetypes=[("Audio WAV", "*.wav"), ("Tous les fichiers", "*.*")],
        )
        if not source_path:
            return
        try:
            info = validate_wav(source_path)
            suggested = audio_identifier(source_path)
            identifier = self.simpledialog.askstring(
                "Identifiant audio",
                "Identifiant stable",
                initialvalue=suggested,
                parent=self.root,
            )
            if not identifier:
                return
            identifier = audio_identifier(identifier)
            if identifier in self.audio_catalog["assets"]:
                raise ValueError(f"L'identifiant {identifier} existe déjà.")
            category = self.simpledialog.askstring(
                "Catégorie audio",
                "Catégorie (combat, creatures, ambience, interactions, interface, movement, magic, foley, etc.)",
                initialvalue="imported",
                parent=self.root,
            )
            if not category:
                return
            author = (
                self.simpledialog.askstring(
                    "Provenance",
                    "Auteur ou origine (laisser vide si inconnu)",
                    initialvalue="",
                    parent=self.root,
                )
                or "À renseigner"
            )
            source_url = (
                self.simpledialog.askstring(
                    "Provenance",
                    "URL de la source (laisser vide si inconnue)",
                    initialvalue="",
                    parent=self.root,
                )
                or ""
            )
            target_relative = os.path.join(
                "recordings", "imported", category, f"{identifier}.wav"
            )
            target = resolve_audio_path(self.audio_root, target_relative)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target):
                raise ValueError(f"Le fichier cible existe déjà : {target_relative}")
            shutil.copy2(source_path, target)
            with open(target, "rb") as stream:
                digest = hashlib.sha256(stream.read()).hexdigest()
            target_relative = target_relative.replace(os.sep, "/")
            asset = {
                "file": target_relative,
                "category": category,
                "tags": [],
                "author": author,
                "license": "UNVERIFIED",
                "source": source_url,
            }
            source = {
                "file": target_relative,
                "author": author,
                "page": source_url,
                "license": "UNVERIFIED",
                "sha256": digest,
                "category": category,
            }
            self.audio_catalog["assets"][identifier] = asset
            self.audio_sources[identifier] = source
            try:
                write_audio_indexes(
                    self.audio_root, self.audio_catalog, self.audio_sources
                )
            except OSError:
                if os.path.exists(target):
                    os.remove(target)
                self.reload_audio_library()
                raise
            self.reload_audio_library()
            self.audio_table.selection_set(identifier)
            self.audio_table.see(identifier)
            self.select_audio()
            self.audio_status.set(
                f"Importé : {identifier} · {info['duration']:.2f} s. Licence à vérifier avant composition/export."
            )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.messagebox.showerror("Import audio", str(error), parent=self.root)

    def edit_audio_metadata(self):
        if not self.audio_selected:
            return
        identifier = self.audio_selected
        asset = self.audio_catalog["assets"][identifier]
        source = self.audio_sources.setdefault(identifier, {})
        author = self.simpledialog.askstring(
            "Métadonnées audio",
            "Auteur",
            initialvalue=source.get("author", asset.get("author", "")),
            parent=self.root,
        )
        if author is None:
            return
        license_name = self.simpledialog.askstring(
            "Métadonnées audio",
            "Licence exacte (ex. CC0-1.0)",
            initialvalue=source.get("license", asset.get("license", "UNVERIFIED")),
            parent=self.root,
        )
        if license_name is None:
            return
        page = self.simpledialog.askstring(
            "Métadonnées audio",
            "URL de provenance",
            initialvalue=source.get("page", asset.get("source", "")),
            parent=self.root,
        )
        if page is None:
            return
        source.update(
            author=author,
            license=license_name,
            page=page,
            file=asset["file"],
            category=asset.get("category", "imported"),
        )
        asset.update(author=author, license=license_name, source=page)
        path = resolve_audio_path(self.audio_root, asset["file"])
        with open(path, "rb") as stream:
            source["sha256"] = hashlib.sha256(stream.read()).hexdigest()
        try:
            write_audio_indexes(self.audio_root, self.audio_catalog, self.audio_sources)
            self.reload_audio_library()
            self.audio_table.selection_set(identifier)
            self.select_audio()
        except (OSError, ValueError) as error:
            self.reload_audio_library()
            self.messagebox.showerror("Métadonnées audio", str(error), parent=self.root)

    def add_audio_to_recipe(self):
        if not self.audio_selected:
            return
        identifier = self.audio_selected
        recipe_name = (
            self.audio_recipe_new.get().strip() or self.audio_recipe.get().strip()
        )
        if not recipe_name:
            self.messagebox.showerror(
                "Recette audio",
                "Choisissez une recette ou saisissez un nouvel identifiant.",
                parent=self.root,
            )
            return
        recipe_name = audio_identifier(recipe_name)
        recipe = self.audio_recipes.get(recipe_name)
        if recipe is None:
            recipe = []
            self.audio_recipes[recipe_name] = recipe
        if not isinstance(recipe, list):
            self.messagebox.showerror(
                "Recette audio",
                "La recette sélectionnée n'est pas une liste de couches.",
                parent=self.root,
            )
            return
        try:
            layer = build_audio_layer(
                identifier,
                self.audio_gain.get(),
                self.audio_speed.get(),
                self.audio_offset.get(),
            )
        except ValueError as error:
            self.messagebox.showerror("Recette audio", str(error), parent=self.root)
            return
        recipe.append(layer)
        try:
            write_json(
                os.path.join(self.audio_root, "recipes.json"), self.audio_recipes
            )
            self.audio_recipe_new.set("")
            self.reload_audio_library()
            self.audio_recipe.set(recipe_name)
            self.audio_status.set(f"{identifier} ajouté à la recette {recipe_name}.")
        except OSError as error:
            recipe.pop()
            self.messagebox.showerror("Recette audio", str(error), parent=self.root)

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import faction_relations, fields, locality_economy, tactics
from .map_assets import load, save
from .map_building import MOBS, linked_sector, map_level, sync_overlap, zone_of

SITE_JSON_FIELDS = (
    "merchant_economy",
    "npc_wealth",
    "reward_sponsorships",
    "rp_profile",
)


def _passage_metadata(result, previous, destination, fast_destination):
    passage_type = result.get("passage_type") or previous.get("type")
    if passage_type in (None, "physical") and (fast_destination or not destination):
        passage_type = "special" if fast_destination else "boundary"
    passage_type = passage_type or "physical"
    if passage_type not in (
        "physical",
        "door",
        "stairs",
        "tunnel",
        "boundary",
        "special",
    ):
        raise ValueError("Type de passage inconnu.")
    access_state = result.get("access_state") or previous.get("access", {}).get(
        "state", "open"
    )
    access_event_id = result.get("access_event_id", "").strip()
    if access_state not in ("open", "blocked", "locked", "destroyed", "event"):
        raise ValueError("État d’accès inconnu.")
    if access_state == "event" and not access_event_id:
        raise ValueError("Un identifiant d’événement est requis.")
    access = {"state": access_state} if access_state != "open" else {}
    if access_state == "event":
        access["event_id"] = access_event_id
    return passage_type, access


def _build_reverse_gate(maps, source_id, source, destination, point, entry, gate):
    target = maps[destination]
    occupied = [
        entry,
        *target.get("spawns", []),
        *[item["position"] for item in target["exits"] + target.get("sites", [])],
    ]
    reverse_point = tactics.free_position(target, entry, occupied)
    return_entry = tactics.free_position(
        source, point, [point, *[item["position"] for item in source["exits"]]]
    )
    if (
        tactics.distance(reverse_point, entry) > 1.5
        or tactics.distance(return_entry, point) > 1.5
    ):
        raise ValueError(
            "Il faut une case libre voisine des deux passages pour créer le retour."
        )
    reverse_gate = {
        "name": "Retour vers " + source["name"],
        "position": reverse_point,
        "destination": source_id,
        "entry": return_entry,
        "world_exit": gate["world_exit"],
        "type": gate["type"],
    }
    if gate.get("access"):
        reverse_gate["access"] = deepcopy(gate["access"])
    return reverse_gate


def respawn_preview(window, entries, profiles, row):
    preview = tk.StringVar()
    ttk.Label(window, textvariable=preview, wraplength=500).grid(
        row=row, column=0, columnspan=3, padx=8, pady=6
    )

    def refresh_respawn(event=None):
        if event is not None and event.widget is entries["respawn_profile"]:
            entries["respawn_seconds"].delete(0, "end")
        try:
            seconds = (
                float(entries["respawn_seconds"].get())
                if entries["respawn_seconds"].get().strip()
                else profiles[entries["respawn_profile"].get()]["seconds"]
            )
            count = int(entries["count"].get())
            preview.set(
                f"Cycle : {seconds:g} s réelles. Une créature toutes les {seconds / count:g} s (maximum {count})."
                if seconds
                else "Réapparition désactivée."
            )
        except (ValueError, KeyError, ZeroDivisionError):
            preview.set("Choisissez un profil et un effectif valides.")

    entries["respawn_profile"].bind("<<ComboboxSelected>>", refresh_respawn)
    for name in ("respawn_seconds", "count"):
        entries[name].bind("<KeyRelease>", refresh_respawn)
    refresh_respawn()


def spawner_choice(window, key, value, profiles, row):
    options = (
        list(profiles)
        if key == "respawn_profile"
        else ["Espèce (par défaut)", "Hostile", "Neutre"]
    )
    entry = ttk.Combobox(window, values=options, state="readonly", width=48)
    entry.set("Hostile" if value is True else "Neutre" if value is False else value)
    entry.grid(row=row, column=1, padx=8, pady=5, sticky="w")
    return entry


class MapEditor:
    def __init__(self, root, path=None):
        self.root = root
        from .editor_ui import InlineMessages

        self._messages = InlineMessages(root)
        self.maps = deepcopy(fields.MAPS)
        self.path = (
            Path(path)
            if path
            else Path.cwd() / "maps" / "world.json"
            if (Path.cwd() / "maps" / "world.json").exists()
            else None
        )
        if self.path and self.path.exists():
            self.maps = load(self.path)
            if self.path.is_dir():
                self.path = None
        self.saved = deepcopy(self.maps)
        from .content import DATA, load_content

        directory = (
            Path(path)
            if path and Path(path).is_dir()
            else Path(path).parent
            if path
            else None
        )
        self.catalog_content = (
            load_content(directory / "content.json")
            if directory and (directory / "content.json").is_file()
            else DATA
        )
        self.history = []
        self.size = 24
        self.tool = tk.StringVar(value="Déplacer")
        self.selected = tk.StringVar(value=next(iter(self.maps)))
        self.status = tk.StringVar()
        self.search = tk.StringVar()
        self.zone_filter = tk.StringVar()
        self.min_level = tk.StringVar()
        self.max_level = tk.StringVar()
        self.brush = tk.StringVar(value="1")
        self.bridge_rotation = tk.StringVar(value="0")
        self.asset_choice = tk.StringVar()
        self.asset_scale = tk.StringVar(value="0.5")
        self.asset_rotation = tk.StringVar(value="0")
        self.asset_elevation = tk.StringVar(value="0")
        self.asset_solid = tk.BooleanVar(value=True)
        self.layers = {
            name: tk.BooleanVar(value=True)
            for name in ("Décor", "Spawns", "PNJ", "Passages")
        }
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.title("RPG — Éditeur de cartes")
        root.geometry("1200x800")
        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        for label, command in (
            ("Ouvrir", self.open),
            ("Enregistrer", self.save),
            ("Annuler", self.undo),
            ("Propriétés carte", self.properties),
        ):
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=2)
        ttk.Button(bar, text="Assistant IA", command=self.open_ai_assistant).pack(
            side="left", padx=4
        )
        self.displayed_map = tk.StringVar()
        self.choice = ttk.Combobox(
            bar, textvariable=self.displayed_map, state="readonly", width=32
        )
        self.choice.pack(side="left", padx=10)
        self.refresh_choice()
        self.choice.bind("<<ComboboxSelected>>", self.select_map)
        ttk.Button(bar, text="−", command=lambda: self.zoom(-4)).pack(side="left")
        ttk.Button(bar, text="+", command=lambda: self.zoom(4)).pack(side="left")
        from .editor_ui import fold

        options = fold(root, "Recherche et filtres")
        ttk.Label(options, text="Rechercher").pack(side="left")
        ttk.Entry(options, textvariable=self.search, width=22).pack(side="left", padx=4)
        ttk.Label(options, text="Zone").pack(side="left")
        self.zone_choice = ttk.Combobox(
            options,
            textvariable=self.zone_filter,
            values=[
                "",
                *sorted(self.maps.get("clearing", {}).get("logical_zones", {})),
            ],
            width=16,
        )
        self.zone_choice.pack(side="left", padx=4)
        ttk.Label(options, text="Niv. min / max").pack(side="left")
        ttk.Entry(options, textvariable=self.min_level, width=3).pack(side="left")
        ttk.Entry(options, textvariable=self.max_level, width=3).pack(side="left")
        self.min_level.trace_add("write", lambda *args: self.refresh_choice())
        self.max_level.trace_add("write", lambda *args: self.refresh_choice())
        self.search.trace_add("write", lambda *args: self.refresh_choice())
        self.zone_filter.trace_add("write", lambda *args: self.refresh_choice())
        layers = fold(root, "Calques visibles")
        for name, variable in self.layers.items():
            ttk.Checkbutton(
                layers, text=name, variable=variable, command=self.draw
            ).pack(side="left")
        from .editor_ui import fold

        advanced = fold(root, "Cartes, monde et validation")
        for index, (label, command) in enumerate(
            (
                ("Nouvelle carte", self.new),
                ("Générer une carte", self.generate),
                ("Enregistrer sous", lambda: self.save(True)),
                ("Aperçu navigateur", self.preview),
                ("Assemblage des cartes", self.assembly),
                ("Créer un secteur relié", self.create_linked),
                ("Dupliquer", self.duplicate),
                ("Supprimer carte", self.delete),
                ("Valider", self.validate),
                ("TP par clics", self.portal_by_click),
                ("Zones / carte générale", self.edit_layout),
                ("Trajets / rues", self.edit_world),
                ("Synchroniser les raccords", self.synchronize),
            )
        ):
            ttk.Button(advanced, text=label, command=command).grid(
                row=index // 5, column=index % 5, padx=3, pady=2, sticky="w"
            )
        body = ttk.Frame(root)
        body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(body, width=230)
        sidebar.pack(side="left", fill="y")
        tool_canvas = tk.Canvas(sidebar, width=210, highlightthickness=0)
        tool_scroll = ttk.Scrollbar(
            sidebar, orient="vertical", command=tool_canvas.yview
        )
        tool_canvas.configure(yscrollcommand=tool_scroll.set)
        tool_scroll.pack(side="right", fill="y")
        tool_canvas.pack(side="left", fill="both", expand=True)
        tools = ttk.Frame(tool_canvas, padding=8)
        tool_canvas.create_window((0, 0), window=tools, anchor="nw", width=210)
        tools.bind(
            "<Configure>",
            lambda e: tool_canvas.configure(scrollregion=tool_canvas.bbox("all")),
        )
        from .editor_ui import fold

        for label in ("Déplacer", "Inspecter", "Effacer"):
            ttk.Radiobutton(tools, text=label, variable=self.tool, value=label).pack(
                anchor="w"
            )
        decoration = fold(tools, "Décoration")
        groups = [
            (decoration, "Végétaux", ("Arbre", "Fleurs", "Herbe")),
            (decoration, "Minéraux", ("Rocher", "Cristal")),
            (
                decoration,
                "Constructions",
                ("Maison", "Camp", "Torche", "Rempart X", "Mur M"),
            ),
            (decoration, "Port et littoral", ("Barque à voile", "Phare")),
            (
                tools,
                "Terrain et eau",
                ("Sol", "Chemin", "Eau", "Pont", "Rotation pont"),
            ),
            (tools, "PNJ et créatures", ("PNJ", "Spawn", "Patrouille")),
            (tools, "Passages", ("Téléportation",)),
        ]
        for parent, title, labels in groups:
            group = fold(parent, title)
            for label in labels:
                ttk.Radiobutton(
                    group,
                    text="Spawner" if label == "Spawn" else label,
                    variable=self.tool,
                    value=label,
                ).pack(anchor="w", pady=2)
        assets = fold(tools, "Modèles 3D importés", True)
        ttk.Radiobutton(
            assets, text="Placer un modèle 3D", variable=self.tool, value="Modèle 3D"
        ).pack(anchor="w")
        ttk.Radiobutton(
            assets,
            text="Tourner un modèle de 90°",
            variable=self.tool,
            value="Rotation modèle 3D",
        ).pack(anchor="w", pady=4)
        ttk.Label(
            assets, text="Choisir un modèle du pack compilé.", wraplength=180
        ).pack(anchor="w", pady=4)
        self.asset_selector = ttk.Combobox(
            assets, textvariable=self.asset_choice, state="readonly", width=20
        )
        self.asset_selector.pack(fill="x")
        ttk.Button(
            assets, text="Actualiser le catalogue", command=self.refresh_assets
        ).pack(fill="x", pady=4)
        self.refresh_assets()
        self.tool_options = fold(tools, "Réglages de l’outil", True)
        self.asset_controls = ttk.Frame(self.tool_options)
        for label, variable in (
            ("Échelle (0,1 à 4)", self.asset_scale),
            ("Rotation (degrés)", self.asset_rotation),
            ("Hauteur (cases)", self.asset_elevation),
        ):
            ttk.Label(self.asset_controls, text=label).pack(anchor="w")
            ttk.Entry(self.asset_controls, textvariable=variable).pack(fill="x")
        ttk.Checkbutton(
            self.asset_controls, text="Emprise bloquante", variable=self.asset_solid
        ).pack(anchor="w")
        self.brush_controls = ttk.Frame(self.tool_options)
        ttk.Label(self.brush_controls, text="Pinceau").pack(side="left")
        ttk.Combobox(
            self.brush_controls,
            textvariable=self.brush,
            values=["1", "3", "5"],
            width=3,
            state="readonly",
        ).pack(side="left")
        self.bridge_controls = ttk.Frame(self.tool_options)
        ttk.Label(self.bridge_controls, text="Rotation °").pack(side="left")
        ttk.Combobox(
            self.bridge_controls,
            textvariable=self.bridge_rotation,
            values=["0", "90", "180", "270"],
            width=4,
            state="readonly",
        ).pack(side="left")
        self.patrol_button = ttk.Button(
            self.tool_options, text="Terminer la patrouille", command=self.end_patrol
        )
        self.tool.trace_add("write", lambda *args: self.update_patrol_button())
        self.tool.trace_add("write", lambda *args: self.update_tool_options())
        self.update_tool_options()
        viewport = ttk.Frame(body)
        viewport.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(viewport, background="#15201b")
        horizontal = ttk.Scrollbar(
            viewport, orient="horizontal", command=self.canvas.xview
        )
        vertical = ttk.Scrollbar(viewport, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(
            xscrollcommand=horizontal.set, yscrollcommand=vertical.set
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        viewport.rowconfigure(0, weight=1)
        viewport.columnconfigure(0, weight=1)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.bind(
            "<MouseWheel>", lambda e: self.zoom(4 if e.delta > 0 else -4, e)
        )
        self.canvas.bind("<Button-4>", lambda e: self.zoom(4, e))
        self.canvas.bind("<Button-5>", lambda e: self.zoom(-4, e))
        self.canvas.bind("<ButtonRelease-1>", self.drop_object)
        root.bind("<Control-z>", lambda event: self.undo())
        root.bind("<Control-s>", lambda event: self.save())
        root.bind("<Escape>", lambda event: self.tool.set("Déplacer"))
        ttk.Label(root, textvariable=self.status, padding=6).pack(fill="x")
        self.draw()

    @property
    def messages(self):
        return self._messages if hasattr(self, "_messages") else globals()["messagebox"]

    def open_ai_assistant(self):
        from .builder_ai import BuilderAIAssistant

        existing = getattr(self, "ai_assistant", None)
        if existing is not None and existing.window.winfo_exists():
            existing.window.lift()
            return
        self.ai_assistant = BuilderAIAssistant(self)

    def refresh_assets(self):
        from .decoration_catalog import catalog

        self.asset_labels = {f"{name} [{key}]": key for key, name in catalog().items()}
        self.asset_selector.configure(values=list(self.asset_labels))
        if self.asset_choice.get() not in self.asset_labels:
            self.asset_choice.set(next(iter(self.asset_labels), ""))

    def asset_at(self, point):
        from .decoration_catalog import PREFIX, asset_offsets, validate_asset

        item = {
            "position": point,
            "kind": PREFIX + self.asset_labels[self.asset_choice.get()],
            "scale": float(self.asset_scale.get().replace(",", ".")),
            "rotation": float(self.asset_rotation.get().replace(",", ".")),
            "elevation": float(self.asset_elevation.get().replace(",", ".")),
            "solid": self.asset_solid.get(),
        }
        validate_asset(item)
        item["footprint"] = asset_offsets(item)
        return item

    def update_tool_options(self):
        painting = self.tool.get() in (
            "Sol",
            "Arbre",
            "Rocher",
            "Maison",
            "Eau",
            "Pont",
            "Chemin",
            "Fleurs",
            "Herbe",
            "Cristal",
            "Torche",
            "Camp",
            "Rempart X",
            "Mur M",
            "Barque à voile",
            "Phare",
            "Effacer",
        )
        if hasattr(self, "asset_controls"):
            if self.tool.get() == "Modèle 3D":
                self.asset_controls.pack(fill="x")
            else:
                self.asset_controls.pack_forget()
        for widget, visible in (
            (self.brush_controls, painting),
            (self.bridge_controls, self.tool.get() in ("Pont", "Rotation pont")),
        ):
            widget.pack(fill="x") if visible else widget.pack_forget()

    def edit_layout(self):
        from .map_layout_editor import LayoutEditor

        LayoutEditor(self)

    def refresh_choice(self):
        query = self.search.get().casefold() if hasattr(self, "search") else ""
        zone = self.zone_filter.get() if hasattr(self, "zone_filter") else ""
        minimum = self.min_level.get() if hasattr(self, "min_level") else ""
        maximum = self.max_level.get() if hasattr(self, "max_level") else ""
        low = int(minimum) if minimum.isdigit() else 1
        high = int(maximum) if maximum.isdigit() else 100
        labels = {
            f"{value['name']} [{key}] · niv. {map_level(self.maps, key)}": key
            for key, value in self.maps.items()
            if query in (value["name"] + " " + key).casefold()
            and (not zone or zone_of(self.maps, key) == zone)
            and low <= map_level(self.maps, key) <= high
        }
        if hasattr(self, "zone_choice"):
            self.zone_choice.configure(
                values=[
                    "",
                    *sorted(self.maps.get("clearing", {}).get("logical_zones", {})),
                ]
            )
        self.map_labels = labels
        self.choice.configure(values=list(labels))
        if hasattr(self, "displayed_map"):
            self.displayed_map.set(
                next(
                    (
                        label
                        for label, key in labels.items()
                        if key == self.selected.get()
                    ),
                    "",
                )
            )

    def select_map(self, event=None):
        if self.displayed_map.get() not in self.map_labels:
            return
        self.selected.set(self.map_labels[self.displayed_map.get()])
        self.update_patrol_button()
        self.draw()

    def visible_layer(self, name):
        return not hasattr(self, "layers") or self.layers[name].get()

    def update_patrol_button(self):
        if (
            self.tool.get() == "Patrouille"
            and getattr(self, "patrol_spawn", None)
            and self.patrol_spawn[0] == self.selected.get()
        ):
            self.patrol_button.pack(fill="x", pady=4)
        else:
            self.patrol_button.pack_forget()

    def end_patrol(self):
        self.patrol_spawn = None
        self.update_patrol_button()
        self.status.set(
            "Patrouille terminée. Recliquer un spawner avec l’outil Patrouille pour éditer son trajet."
        )

    def show_map(self, key):
        self.selected.set(key)
        self.refresh_choice()
        self.draw()

    def duplicate(self):
        values = self.form("Dupliquer", {"map_id": ""})
        key = values["map_id"].strip() if values else None
        if not key or key in self.maps:
            return
        self.remember()
        source = self.selected.get()
        data = deepcopy(self.maps[source])
        data.update(id="field_" + key, name=data["name"] + " · copie")
        data.pop("world_origin", None)
        data.pop("overlap_columns", None)
        data["zone_id"] = zone_of(self.maps, source)
        self.maps[key] = data
        self.show_map(key)

    def delete(self):
        key = self.selected.get()
        if key in {
            "clearing",
            "rosee",
            "lisiere",
            "hunt",
            "forest",
            "cave_1",
            "cave_2",
            "cave_3",
            "brume",
        }:
            self.messages.showerror(
                "Suppression", "Cette carte est nécessaire au tutoriel."
            )
            return

        if any(
            key in (r["from"], r["to"], r.get("combat_map"))
            for r in self.maps["clearing"].get("travel_routes", [])
        ):
            self.messages.showerror(
                "Suppression", "Retirez d’abord les trajets utilisant cette carte."
            )
            return
        if any(
            item.get("destination") == key or item.get("fast_destination") == key
            for value in self.maps.values()
            for item in value["exits"]
        ) or any(
            other != key
            and (
                zone_of(self.maps, other) == key
                or any(
                    value.get(field) == key
                    for field in ("zone_id", "world_zone", "fast_travel_origin")
                )
            )
            for other, value in self.maps.items()
        ):
            self.messages.showerror(
                "Suppression",
                "Retirez d’abord les passages et rattachements vers cette carte.",
            )
            return
        self.remember()
        del self.maps[key]
        self.selected.set(next(iter(self.maps)))
        self.refresh_choice()
        self.draw()

    def validate(self):
        from .map_assets import validate

        try:
            validate(self.maps)
            from .map_playability import validate as playable

            playable(self.maps)
            self.messages.showinfo(
                "Validation", "Cartes, niveaux, spawners et chemins valides."
            )
        except ValueError as exc:
            self.messages.showerror("Validation", str(exc))

    def synchronize(self):
        self.remember()
        count = sync_overlap(self.maps, self.selected.get())
        self.draw()
        self.messages.showinfo(
            "Raccords",
            f"{count} carte(s) voisine(s) synchronisée(s). Les entités et passages sont conservés. Validez avant d’enregistrer.",
        )

    def close(self):
        if self.maps != self.saved and not self.messages.askyesno(
            "Modifications non enregistrées", "Fermer sans enregistrer ?"
        ):
            return
        self.root.destroy()

    def remember(self):
        self.history.append(deepcopy(self.maps))
        self.history = self.history[-30:]

    def undo(self):
        if self.history:
            self.maps = self.history.pop()
            if self.selected.get() not in self.maps:
                self.selected.set(next(iter(self.maps)))
            self.refresh_choice()
            self.draw()

    def coordinates(self, event):
        return [
            int(self.canvas.canvasx(event.x) // self.size),
            int(self.canvas.canvasy(event.y) // self.size),
        ]

    def hover(self, event):
        x, y = self.coordinates(event)
        self.status.set(
            f"{self.selected.get()} · case {x}, {y} · {self.tool.get()} · {self.path or 'non enregistré'}"
        )

    def zoom(self, delta, event=None):
        from .map_viewport import zoom_canvas

        previous = self.size
        self.size = max(12, min(64, self.size + delta))
        zoom_canvas(
            self.canvas,
            previous,
            self.size,
            self.draw,
            event.x if event else None,
            event.y if event else None,
        )

    def draw(self):
        self.canvas.delete("all")
        data = self.maps[self.selected.get()]
        size = self.size
        self.canvas.configure(
            scrollregion=(0, 0, data["width"] * size, data["height"] * size)
        )
        colors = {
            "water": "#348aba",
            "bridges": "#b99864",
            "paths": "#aa9b77",
            "cover": "#354a35",
        }
        base = "#3e434d" if data.get("biome") == "cave" else "#597244"
        terrain = {field: {tuple(p) for p in data.get(field, [])} for field in colors}
        for y in range(data["height"]):
            for x in range(data["width"]):
                color = base
                for field, value in colors.items():
                    if (x, y) in terrain[field]:
                        color = value
                self.canvas.create_rectangle(
                    x * size,
                    y * size,
                    (x + 1) * size,
                    (y + 1) * size,
                    fill=color,
                    outline="#52634f",
                )
        icons = {
            "tree": "♣",
            "rock": "◆",
            "house": "⌂",
            "flowers": "✿",
            "grass": "⁙",
            "crystal": "✦",
            "camp": "▲",
            "barricade": "X",
            "wall": "M",
            "boat": "⚓",
            "lighthouse": "◉",
            "torch": "♨",
        }
        from .decoration_catalog import PREFIX, footprint

        for decoration in (
            data.get("decorations", []) if self.visible_layer("Décor") else []
        ):
            if decoration["kind"].startswith(PREFIX):
                for x, y in footprint(decoration):
                    self.canvas.create_rectangle(
                        x * size,
                        y * size,
                        (x + 1) * size,
                        (y + 1) * size,
                        outline="#ffd47a",
                        width=2,
                    )
            self.label(
                decoration["position"], icons.get(decoration["kind"], "3D"), "#e4dfb8"
            )
        for position in data.get("spawns", []) if self.visible_layer("Spawns") else []:
            config = next(
                (c for c in data.get("spawners", []) if c["position"] == position), {}
            )
            self.label(
                position,
                {"goblin": "G", "orc": "O", "dragon_whelp": "D"}.get(
                    config.get("mob_id", "goblin"), "S"
                ),
                "#ff7777",
            )
            for index, waypoint in enumerate(config.get("patrol", [])):
                self.label(waypoint, str(index + 1), "#ffa552")
        for bridge in data.get("bridges", []):
            rotation = next(
                (
                    item["rotation"]
                    for item in data.get("bridge_rotations", [])
                    if item["position"] == bridge
                ),
                0,
            )
            self.label(bridge, "↔" if rotation % 180 else "↕", "#f5dfad")
        for exit in data.get("exits", []) if self.visible_layer("Passages") else []:
            self.label(exit["position"], "↗", "#80e9ff")
        for site in data.get("sites", []) if self.visible_layer("PNJ") else []:
            self.label(site["position"], "P" if site.get("owner") else "N", "#ffe080")

    def label(self, point, text, color):
        self.canvas.create_text(
            (point[0] + 0.5) * self.size,
            (point[1] + 0.5) * self.size,
            text=text,
            fill=color,
            font=("Arial", max(10, self.size // 2), "bold"),
        )

    def drag(self, event):
        if self.tool.get() == "Déplacer":
            if not getattr(self, "moving_object", None):
                self.canvas.scan_dragto(event.x, event.y, gain=1)
                return
            point = self.coordinates(event)
            self.canvas.delete("move-preview")
            self.canvas.create_oval(
                point[0] * self.size,
                point[1] * self.size,
                (point[0] + 1) * self.size,
                (point[1] + 1) * self.size,
                outline="#ffe080",
                width=3,
                tags="move-preview",
            )
            return
        if self.tool.get() not in (
            "Téléportation",
            "PNJ",
            "Inspecter",
            "Spawn gobelin",
            "Spawn",
            "Patrouille",
            "Rotation pont",
            "Rotation modèle 3D",
            "Modèle 3D",
        ):
            self.click(event, record=False)

    def _erase_model(self, data, point, record):
        from .decoration_catalog import PREFIX, footprint, remove_asset

        if getattr(self, "erased_model", False):
            return True
        model = next(
            (
                item
                for item in data.get("decorations", [])
                if item["kind"].startswith(PREFIX) and point in footprint(item)
            ),
            None,
        )
        if model is not None:
            if record:
                self.remember()
            remove_asset(data, model)
            self.erased_model = True
            self.draw()
            self.status.set("Modèle 3D entier effacé. Ctrl+Z pour annuler.")
            return
        return False

    def click(self, event, record=True):
        point = self.coordinates(event)
        data = self.maps[self.selected.get()]
        if not 0 <= point[0] < data["width"] or not 0 <= point[1] < data["height"]:
            return
        tool = self.tool.get()
        if record:
            self.erased_model = False
        if tool == "Effacer" and self._erase_model(data, point, record):
            return
        if tool == "Rotation modèle 3D":
            from .decoration_catalog import rotate_asset

            try:
                updated = rotate_asset(data, point)
            except (ValueError, KeyError, OSError) as exc:
                self.status.set(f"Rotation refusée : {exc}")
                return
            self.remember()
            self.maps[self.selected.get()] = updated
            self.draw()
            self.status.set("Modèle tourné de 90°. Ctrl+Z pour annuler.")
            return
        if tool == "Rotation pont":
            from .map_preview import rotate_bridge

            try:
                updated = rotate_bridge(data, point)
                self.remember()
                self.maps[self.selected.get()] = updated
                self.draw()
            except ValueError as exc:
                self.messages.showerror("Pont", str(exc))
            return
        if tool == "Déplacer":
            self.moving_object = None
            self.pan_origin = None
            self.canvas.scan_mark(event.x, event.y)
            return self._move_selection(point, data)
        if (
            hasattr(self, "brush")
            and int(self.brush.get()) > 1
            and tool
            not in (
                "Inspecter",
                "Modèle 3D",
                "PNJ",
                "Téléportation",
                "Spawn",
                "Spawn gobelin",
                "Patrouille",
            )
            and not getattr(self, "painting", False)
        ):
            if record:
                self.remember()
            self.painting = True
            try:
                from types import SimpleNamespace

                for dy in range(int(self.brush.get())):
                    for dx in range(int(self.brush.get())):
                        if getattr(self, "erased_model", False):
                            break
                        self.click(
                            SimpleNamespace(
                                x=event.x + dx * self.size, y=event.y + dy * self.size
                            ),
                            record=False,
                        )
            finally:
                self.painting = False
            self.draw()
            return
        if tool == "Patrouille":
            return self._edit_patrol(point, data)
        if tool == "Inspecter":
            objects = [
                item
                for field in ("sites", "exits", "decorations", "spawners")
                for item in data.get(field, [])
                if item["position"] == point
            ]
            self.messages.showinfo("Case", str(objects or point))
            return
        if record:
            self.remember()
        if not self._paint_cell(point, data, tool):
            return
        if not getattr(self, "painting", False):
            self.draw()

    def _move_selection(self, point, data):
        from .map_objects import objects_at

        objects = objects_at(data, point)
        if not objects:
            self.pan_origin = (self.canvas.canvasx(0), self.canvas.canvasy(0))
            self.status.set(
                "Aucun objet ici. Choisissez un PNJ, TP, spawner, décor ou point de patrouille."
            )
            return
        chosen = next(
            (item for item in objects if item[1] == "decorations"), objects[0]
        )
        self.move_origin = point[:]
        self.moving_object = (self.selected.get(), chosen[1], chosen[2], chosen[3])
        self.status.set("Glissez puis relâchez sur la case destination.")
        return

    def _edit_patrol(self, point, data):
        active = getattr(self, "patrol_spawn", None)
        config = next(
            (item for item in data.get("spawners", []) if item["position"] == point),
            None,
        )
        if config is not None:
            self.patrol_spawn = (self.selected.get(), point[:])
            if hasattr(self, "patrol_button"):
                self.update_patrol_button()
            if self.messages.askyesno("Patrouille", "Remplacer les points actuels ?"):
                self.remember()
                config["patrol"] = []
            self.draw()
            return
        if not active or active[0] != self.selected.get():
            self.messages.showinfo(
                "Patrouille", "Sélectionnez d’abord un spawner avec cet outil."
            )
            return
        config = next(
            (
                item
                for item in data.get("spawners", [])
                if item["position"] == active[1]
            ),
            None,
        )
        if (
            config is None
            or not tactics.walkable(data, point)
            or len(config.get("patrol", [])) >= 32
        ):
            self.messages.showerror(
                "Patrouille", "Point praticable requis ; 32 points maximum."
            )
            return
        previous = (
            config.get("patrol", [])[-1] if config.get("patrol") else config["position"]
        )
        if tactics.path(data, previous, point) is None:
            self.messages.showerror(
                "Patrouille", "Point inaccessible depuis le point précédent."
            )
            return
        self.remember()
        config.setdefault("patrol", []).append(point)
        self.draw()
        return

    def _paint_asset(self, point, data, tool):
        from .decoration_catalog import PREFIX, add_asset, footprint, remove_asset

        if tool == "Modèle 3D":
            try:
                add_asset(data, self.asset_at(point))
            except (ValueError, KeyError, OSError) as exc:
                self.status.set(str(exc))
                return False
            self.tool.set("Déplacer")
            return True
        custom = next(
            (
                item
                for item in data.get("decorations", [])
                if item["kind"].startswith(PREFIX) and point in footprint(item)
            ),
            None,
        )
        if custom:
            if tool != "Effacer":
                self.status.set("Cette case appartient à un modèle 3D.")
                return False
            remove_asset(data, custom)
            return True
        return None

    def _paint_cell(self, point, data, tool):
        handled = self._paint_asset(point, data, tool)
        if handled is not None:
            return handled
        if tool in ("Téléportation", "PNJ"):
            if not self._edit_portal_or_site(point, data, tool):
                return
        elif tool in ("Spawn", "Spawn gobelin"):
            if not tactics.walkable(data, point):
                self.messages.showerror("Spawn", "Choisissez une case praticable.")
                return
            existing = next(
                (
                    item
                    for item in data.get("spawners", [])
                    if item["position"] == point
                ),
                {},
            )
            values = {
                "mob_id": "goblin",
                "level": "",
                "count": 1,
                "respawn_profile": "default",
                "respawn_seconds": "",
                "battlecry": "",
                "name": "",
                "hostile": "Espèce (par défaut)",
                **{key: value for key, value in existing.items() if key != "patrol"},
            }
            result = self.form("Spawner", values)
            if result is None:
                return
            try:
                result.update(
                    position=point,
                    count=int(result["count"]),
                    level=int(result["level"]) if result.get("level") else None,
                )
                result["respawn_seconds"] = (
                    float(result["respawn_seconds"])
                    if str(result.get("respawn_seconds", "")).strip()
                    else None
                )
                from .spawn_cycles import validate_spawner

                validate_spawner(result)
                from .mob_picker import spawner_hostility

                behavior = spawner_hostility(
                    result.get("hostile", "Espèce (par défaut)")
                )
                if behavior is None:
                    result.pop("hostile", None)
                else:
                    result["hostile"] = behavior
                if existing.get("patrol"):
                    result["patrol"] = deepcopy(existing["patrol"])
                if (
                    result["mob_id"] not in MOBS
                    or not 1 <= result["count"] <= 5
                    or result["level"] is not None
                    and not 1 <= result["level"] <= 100
                ):
                    raise ValueError()
            except ValueError:
                self.messages.showerror(
                    "Spawn",
                    "Espèce valide, groupe 1–5, niveau 1–100 ou vide pour hériter.",
                )
                return
            if point not in data.get("spawns", []):
                data.setdefault("spawns", []).append(point)
            data["spawners"] = [
                item for item in data.get("spawners", []) if item["position"] != point
            ] + [result]
        else:
            for field in ("cover", "water", "bridges", "blocked", "paths"):
                data[field] = [p for p in data.get(field, []) if p != point]
            data["decorations"] = [
                item
                for item in data.get("decorations", [])
                if item["position"] != point
            ]
            data["bridge_rotations"] = [
                item
                for item in data.get("bridge_rotations", [])
                if item["position"] != point
            ]
            if tool == "Effacer":
                for field in ("sites", "exits"):
                    data[field] = [
                        item
                        for item in data.get(field, [])
                        if item["position"] != point
                    ]
                data["spawns"] = [p for p in data.get("spawns", []) if p != point]
                data["spawners"] = [
                    item
                    for item in data.get("spawners", [])
                    if item["position"] != point
                ]
            elif tool == "Eau":
                data["water"].append(point)
                data["blocked"].append(point)
            elif tool == "Pont":
                data["water"].append(point)
                data["bridges"].append(point)
                data.setdefault("bridge_rotations", []).append(
                    {
                        "position": point[:],
                        "rotation": int(self.bridge_rotation.get())
                        if hasattr(self, "bridge_rotation")
                        else 0,
                    }
                )
            elif tool == "Chemin":
                data["paths"].append(point)
            elif tool != "Sol":
                kinds = {
                    "Arbre": "tree",
                    "Rocher": "rock",
                    "Maison": "house",
                    "Fleurs": "flowers",
                    "Herbe": "grass",
                    "Cristal": "crystal",
                    "Camp": "camp",
                    "Rempart X": "barricade",
                    "Barque à voile": "boat",
                    "Phare": "lighthouse",
                    "Torche": "torch",
                    "Mur M": "wall",
                }
                data["decorations"].append({"position": point, "kind": kinds[tool]})
                if tool in ("Arbre", "Rocher", "Maison", "Rempart X", "Mur M", "Phare"):
                    data["cover"].append(point)
        return True

    def _edit_portal_or_site(self, point, data, tool):
        field = "exits" if tool == "Téléportation" else "sites"
        existing = next(
            (item for item in data.get(field, []) if item["position"] == point),
            None,
        )
        from .passage_contract import passage_type

        values = (
            {
                "name": "Passage",
                "destination": None,
                "entry": [1, 1],
                "fast_destination": "",
                "world_exit": False,
                **(existing or {}),
                "passage_type": (
                    passage_type(existing, data) if existing else "physical"
                ),
                "access_state": (existing or {}).get("access", {}).get("state", "open"),
                "access_event_id": (existing or {})
                .get("access", {})
                .get("event_id", ""),
                "bidirectional": False,
                "pick_points": True,
            }
            if field == "exits"
            else {
                "id": "pnj_" + str(point[0]) + "_" + str(point[1]),
                "name": "PNJ",
                "dialogue": "Bonjour !",
                "owner": "",
                "merchant": False,
                "municipal_service": "",
                "bank": False,
                "lore_seller": False,
                "inn": False,
                "interaction": "talk",
                **(existing or {}),
            }
        )
        if field == "sites":
            for key in SITE_JSON_FIELDS:
                account = values.pop(key, None)
                values[key] = (
                    json.dumps(account, ensure_ascii=False)
                    if account is not None
                    else ""
                )
        result = self.form(tool, values)
        if result is None:
            return
        if field == "sites":
            try:
                self._validate_site_edit(result, data, field, point)
            except ValueError as exc:
                self.messages.showerror("PNJ", str(exc))
                return
        result["position"] = point
        if field == "exits" and result.get("pick_points"):
            self.graphical_portal(point, result)
            return
        if field == "exits":
            try:
                self.set_gate(point, result)
            except ValueError as exc:
                self.messages.showerror("Téléportation", str(exc))
                return
        else:
            result["owner"] = result.get("owner") or None
            data[field] = [
                item for item in data.get(field, []) if item["position"] != point
            ] + [result]
        return True

    def _validate_site_edit(self, result, data, field, point):
        from .map_assets import validate

        for key in SITE_JSON_FIELDS:
            raw = result.pop(key, "").strip()
            if raw:
                result[key] = json.loads(raw)
        candidate = deepcopy(self.maps)
        candidate[self.selected.get()][field] = [
            item for item in data.get(field, []) if item["position"] != point
        ] + [{**result, "position": point, "owner": result.get("owner") or None}]
        validate(candidate)

    def set_gate(self, point, result):
        source = self.maps[self.selected.get()]
        previous = next(
            (item for item in source["exits"] if item["position"] == point), {}
        )
        destination = result.get("destination") or None
        if not tactics.walkable(source, point):
            raise ValueError("Le passage doit être sur une case praticable.")
        if destination is not None and destination not in self.maps:
            raise ValueError("Choisissez une carte destination existante.")
        if not result.get("name", "").strip():
            raise ValueError("Le passage doit avoir un nom.")
        entry = None
        if destination:
            try:
                entry = [int(n.strip()) for n in result.get("entry", "").split(",")]
            except (ValueError, AttributeError) as error:
                raise ValueError("Arrivée : deux coordonnées entières x,y.") from error
            if not tactics.walkable(self.maps[destination], entry):
                raise ValueError("La case d’arrivée est hors carte ou sur un obstacle.")
            if entry in [gate["position"] for gate in self.maps[destination]["exits"]]:
                raise ValueError(
                    "L’arrivée doit être à côté d’un passage, pour éviter une boucle de téléportation."
                )
        fast_destination = result.get("fast_destination") or None
        if fast_destination and fast_destination not in self.maps:
            raise ValueError(
                "La provenance du chemin rapide doit être une carte existante."
            )
        reverse = result.get("bidirectional", False) in (True, "True", "1")
        if reverse and (not destination or destination == self.selected.get()):
            raise ValueError(
                "Le retour automatique nécessite une autre carte destination."
            )
        passage_type, access = _passage_metadata(
            result, previous, destination, fast_destination
        )
        gate = {
            "name": result["name"].strip(),
            "position": point[:],
            "destination": destination,
            "entry": entry,
            "type": passage_type,
        }
        if access:
            gate["access"] = access
        if "travel_minutes" in result:
            gate["travel_minutes"] = float(result["travel_minutes"])
        gate["world_exit"] = result.get("world_exit", False) in (True, "True", "1")
        if previous.get("id"):
            gate["id"] = previous["id"]
        if previous.get("link_id"):
            gate["link_id"] = previous["link_id"]
        if fast_destination and not destination:
            gate["fast_destination"] = fast_destination
        reverse_gate = (
            _build_reverse_gate(
                self.maps,
                self.selected.get(),
                source,
                destination,
                point,
                entry,
                gate,
            )
            if reverse
            else None
        )
        from .passage_contract import validate_exit

        validate_exit(self.maps, self.selected.get(), gate)
        if reverse_gate:
            validate_exit(self.maps, destination, reverse_gate)
        source["exits"] = [
            item for item in source["exits"] if item["position"] != point
        ] + [gate]
        if reverse_gate:
            self.maps[destination]["exits"].append(reverse_gate)

    def form(self, title, values):
        from .editor_ui import EditorPanel

        panel = EditorPanel(self.root, title)
        window = panel.content
        entries = {}
        for row, (key, value) in enumerate(values.items()):
            if key in ("position", "link_id"):
                continue
            labels = {
                "remove_reverse": "Supprimer aussi le sens inverse",
                "link_mode": "Type : passage immédiat / trajet à pied / rapide sur carte générale",
                "route_id": "Identifiant du chemin",
                "from_zone": "Zone de départ",
                "from_map": "Carte de départ",
                "to_map": "Carte d’arrivée",
                "from_entry": "Porte de départ x,y",
                "to_entry": "Porte d’arrivée x,y",
                "combat_map": "Carte de combat en voyage (vide = automatique)",
                "to_zone": "Zone d’arrivée",
                "distance_km": "Distance (km)",
                "travel_minutes": "Durée à pied (minutes en jeu, prioritaire si modifiée)",
                "world_exit": "Sortir vers la carte globale (destination à choisir)",
                "street_id": "Identifiant de rue",
                "buildings": "Bâtiments dans l’ordre (IDs séparés par virgules)",
                "square": "Identifiant de la place",
                "cell_metres": "Distance par case (mètres)",
                "pick_points": "Choisir les arrivées et le retour sur les cartes",
                "object_choice": "Objet",
                "anchor": "Carte de référence",
                "gap": "Espacement en cases (0 = collé, négatif = chevauchement)",
                "source_map": "Carte à absorber",
                "position_text": "Case du passage sur la sélection x,y",
                "map_id": "Identifiant du nouveau secteur",
                "direction": "Direction du raccord",
                "overlap": "Chevauchement (cases)",
                "name": "Nom affiché",
                "width": "Largeur (cases)",
                "seed": "Graine (texte ou nombre)",
                "density": "Densité du décor (0 à 60 %)",
                "height": "Hauteur (cases)",
                "biome": "Ambiance",
                "map_kind": "Type de carte",
                "faction_relations": "Relations dirigées : faction source → cible → relation (JSON)",
                "local_economy": "Production par tick et marchandises locales (JSON)",
                "destination": "Carte destination (vide = sortie complète)",
                "entry": "Case d’arrivée x,y",
                "fast_destination": "Provenance du chemin rapide",
                "bidirectional": "Créer aussi le passage de retour",
                "id": "Identifiant PNJ",
                "dialogue": "Dialogue",
                "owner": "Joueur lié (leader ou ID, vide = fixe)",
                "merchant": "Marchand",
                "merchant_economy": "Budget et stock JSON (vide = commerce historique)",
                "npc_wealth": "Monnaie et possessions du PNJ (JSON)",
                "rp_profile": "Profil RP, rôle et affiliation (JSON)",
                "reward_sponsorships": "Quêtes financées : ID et montant en bronze (JSON)",
                "bank": "Banque : dépôts et retraits",
                "lore_seller": "Guilde : consultation des relevés de créatures",
                "municipal_service": "Service municipal : administration ou warehouse (entrepôt)",
                "passage_type": "Sous-type du passage (physique, porte, escalier, tunnel, bord, spécial)",
                "access_state": "Accès (ouvert, bloqué, verrouillé, détruit, événement)",
                "access_event_id": "Identifiant de l’événement requis",
                "inn": "Auberge : chambres et point de réapparition",
                "zone_id": "Zone de rattachement (ID)",
                "level": "Niveau local (vide = héritage)",
                "dungeon_id": "Donjon (ID, vide = aucun)",
                "dungeon_room": "Numéro de salle",
                "dungeon_final": "Salle finale",
                "dungeon_lock": "Verrouiller la salle suivante tant que des ennemis vivent",
                "mob_id": "Espèce",
                "hostile": "Comportement de ce spawner",
                "battlecry": "Réplique au début du combat (facultatif)",
                "interaction": "Interaction : talk = parler / inspect = examiner",
                "respawn_profile": "Profil rapide de réapparition",
                "respawn_seconds": "Cycle en secondes réelles (vide = profil, 0 = jamais) / effectif",
                "count": "Nombre de créatures (1–5)",
            }
            ttk.Label(window, text=labels.get(key, key)).grid(
                row=row, column=0, padx=8, pady=5
            )
            if key == "mob_id":
                from . import content
                from .mob_picker import MobPicker

                picker = MobPicker(
                    window, MOBS, getattr(self, "catalog_content", content.DATA), value
                )
                picker.frame.grid(row=row, column=1, sticky="nsew", padx=8, pady=5)
                entries[key] = picker
                continue
            if key in ("respawn_profile", "hostile"):
                from . import content
                from .spawn_cycles import PRESETS

                profiles = (
                    getattr(self, "catalog_content", content.DATA)["gameplay"].get(
                        "respawn_profiles", {}
                    )
                    or PRESETS
                )
                entry = spawner_choice(window, key, value, profiles, row)
                entries[key] = entry
                continue
            if key in (
                "bidirectional",
                "pick_points",
                "remove_reverse",
                "dungeon_final",
                "dungeon_lock",
                "merchant",
                "bank",
                "lore_seller",
            ):
                variable = tk.BooleanVar(value=bool(value))
                ttk.Checkbutton(window, variable=variable).grid(
                    row=row, column=1, sticky="w", padx=8
                )
                entries[key] = variable
                continue
            choices = (
                ["physical", "door", "stairs", "tunnel", "boundary", "special"]
                if key == "passage_type"
                else ["open", "blocked", "locked", "destroyed", "event"]
                if key == "access_state"
                else ["", "administration", "warehouse"]
                if key == "municipal_service"
                else ["exploration", "combat"]
                if key == "map_kind"
                else []
                if key in ("from_entry", "to_entry")
                else ["passage", "trajet", "rapide"]
                if key == "link_mode"
                else list(self.object_choices)
                if key == "object_choice"
                else ["est", "ouest", "nord", "sud"]
                if key == "direction"
                else sorted(self.maps.get("clearing", {}).get("logical_zones", {}))
                if key in ("from_zone", "to_zone")
                else [
                    "",
                    *self.maps,
                    *self.maps.get("clearing", {}).get("logical_zones", {}),
                ]
                if key == "zone_id"
                else ["", *self.maps]
                if key
                in (
                    "destination",
                    "from_map",
                    "to_map",
                    "combat_map",
                    "fast_destination",
                    "anchor",
                    "source_map",
                    "from_zone",
                    "to_zone",
                )
                else ["forest", "village", "cave"]
                if key == "biome"
                else list(MOBS)
                if key == "mob_id"
                else None
            )
            entry = (
                ttk.Combobox(window, values=choices, width=48)
                if choices is not None
                else ttk.Entry(window, width=50)
            )
            entry.insert(
                0,
                ",".join(map(str, value))
                if isinstance(value, list)
                else str(value)
                if value is not None
                else "",
            )
            entry.grid(row=row, column=1, padx=8, pady=5)
            entries[key] = entry
        if "respawn_profile" in entries:
            respawn_preview(window, entries, profiles, len(values))
        created_doors = {}
        for endpoint in ("from", "to"):
            map_key, entry_key = endpoint + "_map", endpoint + "_entry"
            if map_key in entries and entry_key in entries:

                def update_doors(event=None, map_key=map_key, entry_key=entry_key):
                    created_doors.pop(entry_key, None)
                    data = self.maps.get(entries[map_key].get(), {})
                    doors = [
                        ",".join(map(str, gate["position"]))
                        for gate in data.get("exits", [])
                        if not gate.get("destination")
                    ]
                    entries[entry_key].configure(values=doors)
                    if event is not None or not entries[entry_key].get():
                        entries[entry_key].delete(0, "end")
                        if doors:
                            entries[entry_key].insert(0, doors[0])

                entries[map_key].bind("<<ComboboxSelected>>", update_doors)
                update_doors()

                def choose_door(map_key=map_key, entry_key=entry_key):
                    from .map_objects import pick_cell
                    from .map_world_editor import add_travel_door

                    map_id = entries[map_key].get()
                    if map_id not in self.maps:
                        self.messages.showerror(
                            "Porte", "Choisissez d’abord une carte existante."
                        )
                        return
                    chosen = pick_cell(
                        self, "Créer une porte · cliquez une case sur la carte", map_id
                    )
                    if not chosen:
                        return
                    try:
                        add_travel_door(deepcopy(self.maps), map_id, chosen[1])
                    except ValueError as exc:
                        self.messages.showerror("Porte", str(exc))
                        return
                    coordinates = ",".join(map(str, chosen[1]))
                    entries[entry_key].delete(0, "end")
                    entries[entry_key].insert(0, coordinates)
                    created_doors[entry_key] = (map_id, coordinates)

                row = list(values).index(entry_key)
                ttk.Button(
                    window, text="Créer / choisir sur la carte", command=choose_door
                ).grid(row=row, column=2, padx=8, pady=5)
        result = []

        def accept():
            answer = {key: entry.get() for key, entry in entries.items()}
            if "mob_id" in answer and answer["mob_id"] not in MOBS:
                self.messages.showerror(
                    "Spawner",
                    "Sélectionnez une espèce ; élargissez les filtres si la liste est vide.",
                )
                return
            for endpoint in ("from", "to"):
                entry_key, map_key = endpoint + "_entry", endpoint + "_map"
                if entry_key in created_doors:
                    answer[endpoint + "_create_door"] = created_doors[entry_key] == (
                        answer[map_key],
                        answer[entry_key],
                    )
            result.append(answer)
            panel.destroy()

        ttk.Button(window, text="Valider", command=accept).grid(
            row=len(values) + ("respawn_profile" in entries), column=0
        )
        ttk.Button(window, text="Annuler", command=panel.destroy).grid(
            row=len(values) + ("respawn_profile" in entries), column=1
        )
        self.root.wait_window(panel)
        return result[0] if result else None

    def generate(self):
        from .map_assets import validate
        from .map_generator import generate_map

        values = self.form(
            "Générer une nouvelle carte · graine identique = même terrain",
            {
                "map_id": "",
                "name": "Nouvelle région",
                "width": 30,
                "height": 20,
                "biome": "forest",
                "seed": "1",
                "density": 25,
                "zone_id": zone_of(self.maps, self.selected.get()),
            },
        )
        if values is None:
            return
        try:
            key = values["map_id"].strip()
            if key in self.maps:
                raise ValueError(
                    "Cet identifiant existe déjà. Choisissez un nouvel identifiant."
                )
            definition = generate_map(
                key,
                values["name"],
                int(values["width"]),
                int(values["height"]),
                values["biome"],
                values["seed"],
                int(values["density"]),
            )
            definition["zone_id"] = values.get("zone_id") or key
            updated = {**self.maps, key: definition}
            validate(updated)
        except (ValueError, TypeError) as exc:
            self.messages.showerror("Génération", str(exc))
            return
        self.remember()
        self.maps = updated
        self.show_map(key)
        self.status.set(
            "Carte générée. Éditez-la, reliez un passage puis enregistrez. Ctrl+Z pour annuler."
        )
        return key

    def new(self):
        values = self.form(
            "Nouvelle carte",
            {"map_id": "", "zone_id": zone_of(self.maps, self.selected.get())},
        )
        key = values["map_id"].strip() if values else None
        if not key or key in self.maps:
            return
        self.remember()
        self.maps[key] = fields.terrain(
            key, key, 30, 20, [], [fields.gate(0, 10, None, None, "Chemins rapides")]
        )
        self.maps[key].update(
            biome="forest",
            decorations=[],
            water=[],
            bridges=[],
            blocked=[],
            paths=[],
            zone_id=values.get("zone_id") or key,
            zone_level=1,
            spawners=[],
        )
        self.show_map(key)
        self.properties()
        return key

    def drop_object(self, event):
        self.erased_model = False
        selected = getattr(self, "moving_object", None)
        self.moving_object = None
        self.canvas.delete("move-preview")
        if not selected:
            return
        target = self.coordinates(event)
        origin = getattr(self, "move_origin", target)
        if target == origin:
            return
        from .map_objects import move_object

        try:
            map_id, field, index, waypoint = selected
            if field == "decorations":
                anchor = self.maps[map_id][field][index]["position"]
                target = [anchor[i] + target[i] - origin[i] for i in range(2)]
            updated = move_object(self.maps, *selected, target)
            self.remember()
            self.maps = updated
            self.draw()
            self.status.set("Objet déplacé. Ctrl+Z pour annuler.")
        except (ValueError, IndexError) as exc:
            self.status.set(f"Déplacement refusé : {exc}")

    def portal_by_click(self):
        from .map_objects import pick_cell

        source = pick_cell(self, "TP · cliquez la case de départ")
        if not source:
            return
        self.selected.set(source[0])
        self.refresh_choice()
        self.draw()
        result = self.form(
            "TP",
            {
                "name": "Passage",
                "destination": "",
                "bidirectional": True,
                "fast_destination": "",
            },
        )
        if result:
            self.graphical_portal(source[1], result)

    def graphical_portal(self, point, result):
        from .map_objects import pick_cell, place_portal

        destination = result.get("destination") or None
        entry, reverse, returning = None, None, None
        if destination and destination not in self.maps:
            self.messages.showerror("TP", "Carte destination inconnue.")
            return
        if destination:
            chosen = pick_cell(
                self, "TP · cliquez l’arrivée sur la destination", destination
            )
            if not chosen:
                return
            entry = chosen[1]
            if result.get("bidirectional") in (True, "True", "1"):
                chosen = pick_cell(
                    self, "Retour · cliquez la case de départ", destination
                )
                if not chosen:
                    return
                reverse = chosen[1]
                chosen = pick_cell(
                    self,
                    "Retour · cliquez l’arrivée sur la carte source",
                    self.selected.get(),
                )
                if not chosen:
                    return
                returning = chosen[1]
        try:
            updated = place_portal(
                self.maps,
                self.selected.get(),
                point,
                destination,
                entry,
                result["name"],
                reverse,
                returning,
                result.get("fast_destination"),
            )
            for map_id, position in [(self.selected.get(), point)] + (
                [(destination, reverse)] if reverse else []
            ):
                gate = next(
                    gate
                    for gate in updated[map_id]["exits"]
                    if gate["position"] == position
                )
                gate["world_exit"] = result.get("world_exit", False) in (
                    True,
                    "True",
                    "1",
                )
                if "travel_minutes" in result:
                    gate["travel_minutes"] = float(result["travel_minutes"])
            from .map_assets import validate

            validate(updated)
            self.remember()
            self.maps = updated
            self.draw()
        except (ValueError, KeyError) as exc:
            self.messages.showerror("TP", str(exc))

    def edit_world(self):
        from .map_world_editor import WorldEditor

        WorldEditor(self)

    def preview(self):
        from .map_preview import open_preview

        path = open_preview(self.maps, self.selected.get())
        self.status.set(f"Aperçu ouvert dans le navigateur : {path}")

    def assembly(self):
        from .map_assembly import AssemblyWindow

        AssemblyWindow(self)

    def create_linked(self):
        result = self.form(
            "Créer un secteur relié", {"map_id": "", "direction": "est", "overlap": 4}
        )
        if not result:
            return
        try:
            maps = linked_sector(
                self.maps,
                self.selected.get(),
                result["map_id"].strip(),
                result["direction"],
                int(result["overlap"]),
            )
            self.remember()
            self.maps = maps
            self.selected.set(result["map_id"].strip())
            self.refresh_choice()
            self.draw()
            self.status.set(
                "Secteur créé : raccord copié et passages aller-retour ajoutés. Peignez le reste puis enregistrez."
            )
        except (ValueError, KeyError) as exc:
            self.messages.showerror("Secteur relié", str(exc))

    def _map_property_values(self, map_id, data):
        values = {
            key: data.get(key, "forest") for key in ("name", "width", "height", "biome")
        }
        dungeon = data.get("dungeon") or {}
        values.update(
            zone_id=data.get("zone_id", data.get("world_zone", map_id)),
            level=data.get("level", ""),
            map_kind=data.get("map_kind", "exploration"),
            dungeon_id=dungeon.get("id", ""),
            dungeon_room=dungeon.get("room", 1),
            dungeon_final=dungeon.get("final", False),
            dungeon_lock=dungeon.get("lock_until_clear", True),
        )
        if map_id == "clearing":
            values["faction_relations"] = self._map_policy_text(
                data, "faction_relations"
            )
        if data.get("biome") in locality_economy.LOCALITY_BIOMES:
            values["local_economy"] = self._map_policy_text(data, "local_economy")
        return values

    @staticmethod
    def _map_policy_text(data, key):
        return json.dumps(data[key], ensure_ascii=False) if key in data else ""

    @staticmethod
    def _apply_map_policies(definition, policies):
        for key, text in policies.items():
            text = text.strip()
            if text:
                definition[key] = json.loads(text)
                if definition[key] is None:
                    raise ValueError(
                        "Politique de carte invalide. Videz le champ pour la supprimer."
                    )
            else:
                definition.pop(key, None)
        faction_relations.validate(definition.get("faction_relations", {}))
        locality_economy.validate(definition)

    def properties(self):
        map_id = self.selected.get()
        data = self.maps[map_id]
        values = self._map_property_values(map_id, data)
        result = self.form("Carte", values)
        if not result:
            return

        policies = {
            key: result.pop(key)
            for key in ("faction_relations", "local_economy")
            if key in values and key in result
        }
        try:
            self._update_map_properties(map_id, data, result, policies)
        except ValueError as exc:
            self.messages.showerror("Carte", str(exc))

    def _update_map_properties(self, map_id, data, result, policies):
        result.update(width=int(result["width"]), height=int(result["height"]))
        if not all(4 <= result[key] <= 128 for key in ("width", "height")):
            raise ValueError("Les dimensions doivent être comprises entre 4 et 128.")
        result["name"] = result["name"].strip()
        if not result["name"]:
            raise ValueError("Le nom de la carte est obligatoire.")
        result["zone_id"] = result.get("zone_id") or map_id
        result["level"] = int(result["level"]) if result.get("level") else None
        if result["level"] is not None and not 1 <= result["level"] <= 100:
            raise ValueError("Le niveau doit être compris entre 1 et 100.")

        dungeon_id = result.pop("dungeon_id", "").strip()
        dungeon = {
            "id": dungeon_id,
            "room": int(result.pop("dungeon_room", 1)),
            "final": bool(result.pop("dungeon_final", False)),
            "lock_until_clear": bool(result.pop("dungeon_lock", True)),
        }
        candidate = {**data, **result}
        if dungeon_id:
            candidate["dungeon"] = dungeon
        else:
            candidate.pop("dungeon", None)
        zone_of({**self.maps, map_id: candidate}, map_id)
        self._apply_map_policies(candidate, policies)
        self.remember()
        self.maps[map_id] = candidate
        self.refresh_choice()
        self.draw()

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("Cartes JSON", "*.json")])
        if path:
            try:
                maps = load(path)
                self.remember()
                self.maps, self.path = maps, Path(path)
                self.saved = deepcopy(maps)
                self.selected.set(next(iter(maps)))
                self.refresh_choice()
                self.draw()
            except (ValueError, OSError) as exc:
                self.messages.showerror("Ouverture", str(exc))

    def save(self, choose=False):
        from .map_playability import validate as playable

        try:
            from .map_assets import validate

            playable(validate(self.maps))
        except ValueError as exc:
            self.messages.showerror("Carte non jouable", str(exc))
            return
        if getattr(self, "on_save", None):
            return self.on_save(choose)
        path = self.path
        if choose or not path:
            value = filedialog.asksaveasfilename(
                defaultextension=".json",
                initialfile="maps.json",
                filetypes=[("Cartes JSON", "*.json")],
            )
            if not value:
                return
            path = Path(value)
        try:
            save(path, self.maps)
            self.path = path
            self.saved = deepcopy(self.maps)
            self.status.set(
                f"Enregistré : {path}. Redémarrez le serveur avec RPG_MAPS_FILE."
            )
        except (ValueError, OSError) as exc:
            self.messages.showerror("Enregistrement", str(exc))


def main():
    global tk, ttk, filedialog, messagebox, simpledialog
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, simpledialog, ttk
    except ImportError as exc:
        raise SystemExit(
            "Tkinter est requis pour l’éditeur. Installez Python avec Tcl/Tk sous Windows ou python3-tk sous Linux."
        ) from exc
    parser = argparse.ArgumentParser(
        description="Éditeur graphique externe des cartes RPG"
    )
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()
    root = tk.Tk()
    MapEditor(root, args.file)
    root.mainloop()


if __name__ == "__main__":
    main()

from .controller_gameplay import FIXED, SECTIONS

GROUPS = (
    (
        "Monde et exploration",
        ("maps", "world", "coach_stations", "coach_routes", "respawn_profiles"),
    ),
    (
        "Histoire et personnages",
        ("npcs", "narrative", "quests", "story", "achievements", "endgame"),
    ),
    (
        "Créatures et combat",
        (
            "mobs",
            "encounter_chain",
            "classes",
            "skills",
            "skill_models",
            "summon_control",
            "xp_classes",
        ),
    ),
    (
        "Économie et équipement",
        ("economy", "materials", "recipes", "equipment_sets", "slots", "rare_costs"),
    ),
    ("Religion", ("deities", "churches", "worship_sites")),
    (
        "Configuration et apparence",
        ("rules", "interface", "sprites", "audio", "trellis"),
    ),
)

DESCRIPTIONS = {
    "maps": "Créer et organiser les cartes. Ouvrir le Builder pour peindre le terrain et placer les décors, PNJ et passages.",
    "world": "Configurer les paramètres généraux du monde. Les trajets physiques se modifient dans le Builder.",
    "coach_stations": "Définir les arrêts où les joueurs peuvent prendre ou quitter une diligence.",
    "coach_routes": "Configurer les destinations, durées et conditions des lignes de diligence.",
    "respawn_profiles": "Définir les délais de réapparition réutilisables par les spawners.",
    "npcs": "Gérer les personnages non joueurs, leurs services et leurs emplacements.",
    "narrative": "Écrire les conversations, les réponses proposées au joueur et les indices de l’histoire.",
    "quests": "Définir les objectifs, conditions et récompenses des quêtes.",
    "story": "Modifier les textes du tutoriel et les messages narratifs associés.",
    "achievements": "Définir les défis et les titres obtenus par le joueur.",
    "endgame": "Configurer les contrats et objectifs de progression avancée.",
    "mobs": "Créer des créatures, régler leurs caractéristiques, leur comportement et leur butin.",
    "encounter_chain": "Configurer les groupes de rencontres et leurs enchaînements.",
    "classes": "Définir les modèles de personnages et leur progression.",
    "skills": "Modifier les compétences simples et leurs paramètres.",
    "skill_models": "Configurer les modèles techniques de compétences et leurs effets.",
    "summon_control": "Définir les paramètres de contrôle des invocations.",
    "xp_classes": "Régler les catégories de récompenses en expérience.",
    "economy": "Consulter et régler les prix et les paramètres économiques.",
    "materials": "Définir les ressources utilisées dans les échanges et la fabrication.",
    "recipes": "Créer les recettes de forge et leurs coûts de fabrication.",
    "equipment_sets": "Configurer les ensembles de pièces d’équipement.",
    "slots": "Définir les emplacements et les types d’équipement.",
    "rare_costs": "Configurer les coûts des améliorations rares.",
    "deities": "Définir les divinités et leurs propriétés.",
    "churches": "Configurer les églises et leurs liens religieux.",
    "worship_sites": "Définir les lieux où le joueur peut pratiquer son culte.",
    "rules": "Régler l’endurance, les déplacements, les combats, le temps et les autres systèmes du jeu.",
    "interface": "Personnaliser les menus et l’affichage du jeu.",
    "sprites": "Créer et associer les apparences et animations des entités.",
    "audio": "Parcourir les fichiers WAV, les écouter, importer des sons et les ajouter aux recettes de bruitages.",
    "trellis": "Générer un modèle 3D avec un serveur TRELLIS.2 local déjà démarré, puis prévisualiser ou enregistrer le GLB.",
}


class Workspace:
    def __init__(self, controller):
        self.controller = controller
        self.tk = controller.tk
        self.ttk = controller.ttk
        self.root = controller.root
        self.root.title("Jeux RPG — Atelier de création")
        self.root.geometry("1280x820")
        self.root.minsize(1000, 620)
        self.root.protocol("WM_DELETE_WINDOW", controller.close)
        self.style = self.ttk.Style(self.root)
        self.configure_styles()
        self.status_text = self.tk.StringVar(value="")
        self.selection_text = {}
        self.action_buttons = {}
        self.shell = self.ttk.Frame(self.root, padding=12)
        self.shell.pack(fill="both", expand=True)
        header = self.ttk.Frame(self.shell)
        header.pack(fill="x", pady=(0, 12))
        title = self.ttk.Frame(header)
        title.pack(side="left", fill="x", expand=True)
        self.ttk.Label(
            title, text="Atelier de création", style="Workspace.Title.TLabel"
        ).pack(anchor="w")
        self.ttk.Label(
            title,
            text="Créez le monde, les personnages et les règles de votre RPG.",
            style="Workspace.Help.TLabel",
        ).pack(anchor="w")
        self.ttk.Button(
            header,
            text="Enregistrer",
            style="Workspace.Primary.TButton",
            command=controller.save,
        ).pack(side="right", padx=(8, 0))
        self.ttk.Button(
            header, text="Vérifier le projet", command=controller.validate
        ).pack(side="right")
        body = self.ttk.Frame(self.shell)
        body.pack(fill="both", expand=True)
        sidebar = self.ttk.Frame(body, padding=(0, 0, 12, 0))
        sidebar.pack(side="left", fill="y")
        self.ttk.Label(sidebar, text="CATALOGUES", style="Workspace.Help.TLabel").pack(
            anchor="w", pady=(0, 8)
        )
        nav_frame = self.ttk.Frame(sidebar)
        nav_frame.pack(fill="both", expand=True)
        self.navigation = self.ttk.Treeview(
            nav_frame,
            show="tree",
            selectmode="browse",
            height=20,
            style="Workspace.Nav.Treeview",
        )
        self.navigation.column("#0", width=240, minwidth=200, stretch=True)
        scroll = self.ttk.Scrollbar(
            nav_frame, orient="vertical", command=self.navigation.yview
        )
        self.navigation.configure(yscrollcommand=scroll.set)
        self.navigation.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.ttk.Button(
            sidebar, text="Ouvrir le Builder de cartes", command=controller.builder
        ).pack(fill="x", pady=(10, 4))
        self.ttk.Button(sidebar, text="Outils avancés…", command=self.advanced).pack(
            fill="x"
        )
        self.notebook = self.ttk.Notebook(body, style="Workspace.TNotebook")
        self.notebook.pack(side="left", fill="both", expand=True)
        footer = self.ttk.Frame(self.shell)
        footer.pack(fill="x", pady=(10, 0))
        self.ttk.Label(
            footer, textvariable=self.status_text, style="Workspace.Help.TLabel"
        ).pack(side="right")
        self.footer = footer

    def configure_styles(self):
        self.style.layout("Workspace.TNotebook.Tab", [])
        self.style.configure("Workspace.TNotebook", tabmargins=0, borderwidth=0)
        self.style.configure(
            "Workspace.Title.TLabel", font=("TkDefaultFont", 20, "bold")
        )
        self.style.configure(
            "Workspace.Heading.TLabel", font=("TkDefaultFont", 15, "bold")
        )
        self.style.configure("Workspace.Help.TLabel", foreground="#626e79")
        self.style.configure("Workspace.Primary.TButton", padding=(12, 7))
        self.style.configure("Workspace.Nav.Treeview", rowheight=27)
        self.style.configure("Treeview", rowheight=26)

    def finish(self, pages):
        self.pages = pages
        for group, sections in GROUPS:
            parent = self.navigation.insert("", "end", text=group, open=True)
            for section in sections:
                title = self.notebook.tab(pages[section], "text")
                self.navigation.insert(parent, "end", iid=section, text=title)
        self.navigation.bind("<<TreeviewSelect>>", self.navigate)
        self.navigation.selection_set("maps")
        self.notebook.select(pages["maps"])
        self.ttk.Label(
            self.footer, textvariable=self.controller.status, wraplength=680
        ).pack(side="left", fill="x", expand=True)
        self.refresh_status()

    def navigate(self, event=None):
        selection = self.navigation.selection()
        if selection and selection[0] in self.pages:
            self.notebook.select(self.pages[selection[0]])

    def catalog_header(self, page, section, title):
        self.ttk.Label(page, text=title, style="Workspace.Heading.TLabel").pack(
            anchor="w"
        )
        self.ttk.Label(
            page, text=DESCRIPTIONS[section], wraplength=650, justify="left"
        ).pack(anchor="w", fill="x", pady=(4, 14))

    def catalog_actions(self, page, section, table):
        c = self.controller
        row = self.ttk.Frame(page)
        row.pack(fill="x", pady=(10, 0))
        selection = self.tk.StringVar(value="Sélectionnez un élément pour le modifier.")
        self.selection_text[section] = selection
        self.ttk.Label(
            page, textvariable=selection, wraplength=650, justify="left"
        ).pack(anchor="w", fill="x", pady=6)
        buttons = []

        def button(label, callback, needs_selection=True):
            control = self.ttk.Button(row, text=label, command=callback)
            control.pack(side="left", padx=(0, 6))
            if needs_selection:
                buttons.append(control)

        button("Modifier", lambda: c.edit(section))
        if section not in {"world", *FIXED}:
            button("Ajouter", lambda: c.edit(section, True), False)
        button("Aperçu et références", lambda: c.inspect(section))
        if section == "maps":
            button("Éditer la carte", c.builder)
        menu = self.tk.Menu(row, tearoff=False)
        if (
            section not in ("world", "maps", "npcs", "economy", "narrative")
            and section not in FIXED
        ):
            menu.add_command(
                label="Dupliquer l’élément", command=lambda: c.duplicate(section)
            )
        if section not in ("world", "economy", "narrative") and section not in dict(
            SECTIONS
        ):
            menu.add_command(
                label="Renommer l’identifiant", command=lambda: c.rename(section)
            )
        if section == "mobs":
            menu.add_command(label="Créer une sous-espèce", command=c.subspecies)
        if section not in {"world", *FIXED}:
            if menu.index("end") is not None:
                menu.add_separator()
            menu.add_command(
                label="Supprimer l’élément", command=lambda: c.delete(section)
            )
        if menu.index("end") is not None:
            more = self.ttk.Menubutton(row, text="Autres actions", menu=menu)
            more.pack(side="right")
            buttons.append(more)
        self.action_buttons[section] = buttons
        table.bind(
            "<<TreeviewSelect>>", lambda event: self.update_selection(section), add="+"
        )
        self.update_selection(section)

    def update_selection(self, section):
        table = self.controller.tables[section]
        selected = table.selection()
        for button in self.action_buttons[section]:
            button.configure(state="normal" if selected else "disabled")
        if selected:
            name, details = table.item(selected[0], "values")
            self.selection_text[section].set(f"{name} · {selected[0]}\n{details}")
        else:
            self.selection_text[section].set(
                "Sélectionnez un élément. Double-cliquez pour le modifier."
            )

    def refresh_status(self):
        c = self.controller
        self.status_text.set(
            "Modifications non enregistrées"
            if c.project.state() != c.project.snapshot
            else "Projet enregistré"
        )
        for section in self.action_buttons:
            self.update_selection(section)

    def advanced(self):
        c = self.controller
        panel = self.tk.Toplevel(self.root)
        panel.title("Outils avancés")
        panel.transient(self.root)
        body = self.ttk.Frame(panel, padding=18)
        body.pack(fill="both", expand=True)
        for label, description, callback in (
            ("Annuler", "Revenir à la modification précédente.", c.undo),
            ("Rétablir", "Réappliquer la dernière modification annulée.", c.redo),
            (
                "Projet complet (JSON)",
                "Éditer directement les données techniques. Réservé aux utilisateurs avancés.",
                c.edit_project_document,
            ),
        ):
            self.ttk.Label(body, text=description, wraplength=400).pack(
                anchor="w", pady=(8, 3)
            )
            self.ttk.Button(body, text=label, command=callback).pack(fill="x")
        self.ttk.Button(body, text="Fermer", command=panel.destroy).pack(
            fill="x", pady=(16, 0)
        )

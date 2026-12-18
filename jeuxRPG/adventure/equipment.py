"""Modèles et opérations d'inventaire pour l'équipement d'aventure."""

from enum import Enum, StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationInfo,
    model_validator,
)

from .catalog import Catalog, Positive, Quantity, default_catalog


class Family(StrEnum):
    """Familles de créatures utilisées pour identifier les matériaux."""

    GOBLIN = "Goblin"
    ORC = "Orc"
    DRAGON = "DragonWhelp"
    PHYSICAL = "PhysicalResistantMob"
    MAGIC = "MagicResistantMob"
    SACRED = "SacredResistantMob"


class Slot(StrEnum):
    """Emplacements d'équipement pris en charge."""

    HELMET = "helmet"
    CHEST = "chest"
    BOOTS = "boots"


def value(identifier):
    """Retourne la valeur d'une énumération ou conserve l'identifiant fourni."""
    return identifier.value if isinstance(identifier, Enum) else identifier


def parse_recipe(recipe_id: str, catalog: Catalog | None = None):
    """Construit l'équipement correspondant à un identifiant de recette.

    Args:
        recipe_id: Identifiant de recette au format attendu par le catalogue.
        catalog: Catalogue à utiliser ; le catalogue par défaut est utilisé
            lorsqu'aucun catalogue n'est fourni.

    Raises:
        ValueError: Si la recette est inconnue ou ne peut pas être résolue.
    """
    catalog = catalog or default_catalog()
    try:
        key, tier = catalog.recipe(recipe_id)
        return Gear.from_definition(key, tier, catalog)
    except (ValueError, AttributeError) as error:
        raise ValueError("Recette inconnue. Utilisez la commande recettes.") from error


def material_id(family, tier: int, kind: str) -> str:
    """Construit l'identifiant stable d'un matériau de famille et de rang donnés."""
    return f"{value(family)}:{tier}:{kind}"


def material_name(identifier: str, catalog: Catalog | None = None) -> str:
    """Retourne le nom lisible d'un matériau, accompagné de son rang.

    Raises:
        ValueError: Si l'identifiant ne correspond à aucun matériau du catalogue.
    """
    catalog = catalog or default_catalog()
    key, tier = catalog.material(identifier)
    return f"{catalog.materials[key].name} (rang {tier})"


class Gear(BaseModel):
    """Équipement immuable résolu à partir d'une définition du catalogue."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    family: str
    tier: Positive
    slot: str
    _catalog: Catalog = PrivateAttr(default_factory=default_catalog)

    @model_validator(mode="after")
    def validate_definition(self, info: ValidationInfo):
        """Associe le catalogue de validation et vérifie la définition."""
        self._catalog = (info.context or {}).get("catalog", self._catalog)
        if self.definition_id not in self._catalog.equipment:
            raise ValueError("Équipement absent du catalogue")
        return self

    @classmethod
    def from_definition(cls, identifier, tier, catalog):
        """Crée un équipement depuis une clé de définition et un rang.

        Raises:
            KeyError: Si la définition est absente du catalogue.
            ValueError: Si les données du nouvel équipement ne sont pas valides.
        """
        definition = catalog.equipment[identifier]
        return cls.model_validate(
            {"family": definition.family, "slot": definition.slot, "tier": tier},
            context={"catalog": catalog},
        )

    @property
    def definition_id(self):
        """Identifiant de la définition indépendante du rang."""
        return f"{self.family}:{self.slot}"

    @property
    def recipe_id(self):
        """Identifiant de recette correspondant à cet équipement."""
        return f"{self.family}:{self.tier}:{self.slot}"

    @property
    def required_level(self):
        """Niveau minimal requis, calculé selon le rang et les règles du catalogue."""
        return (
            self._catalog.equipment[self.definition_id].minimum_level
            + (self.tier - 1) * self._catalog.rules.levels_per_tier
        )

    @property
    def name(self):
        """Nom affiché de l'équipement avec son rang."""
        return f"{self._catalog.equipment[self.definition_id].name} (rang {self.tier})"

    @property
    def bonuses(self):
        """Bonus de caractéristiques fournis par l'équipement."""
        return {
            stat: amount * self.tier
            for stat, amount in self._catalog.equipment[
                self.definition_id
            ].bonuses.items()
        }

    @property
    def ingredients(self):
        """Quantités de matériaux nécessaires à la fabrication de l'objet."""
        recipe = self._catalog.recipes[self.definition_id]
        return {
            self._catalog.ranked_material(key, self.tier): amount
            for key, amount in recipe.ingredients.items()
        }


class Inventory(BaseModel):
    """État validé des matériaux, objets possédés et équipements portés."""

    model_config = ConfigDict(extra="forbid")
    materials: dict[str, Quantity] = Field(default_factory=dict)
    items: dict[str, Gear] = Field(default_factory=dict)
    equipped: dict[str, str] = Field(default_factory=dict)
    next_id: Positive = 1
    _catalog: Catalog = PrivateAttr(default_factory=default_catalog)

    @classmethod
    def for_catalog(cls, catalog):
        """Crée un inventaire vide associé au catalogue fourni."""
        return cls.model_validate({}, context={"catalog": catalog})

    @model_validator(mode="after")
    def validate_inventory(self, info: ValidationInfo):
        """Valide les matériaux, identifiants d'objets et emplacements équipés."""
        self._catalog = (info.context or {}).get("catalog", self._catalog)
        for identifier in self.materials:
            self._catalog.material(identifier)
        for identifier, gear in self.items.items():
            if (
                not identifier.startswith("item-")
                or not identifier[5:].isdecimal()
                or int(identifier[5:]) >= self.next_id
            ):
                raise ValueError("Identifiant d'objet invalide")
            if gear.definition_id not in self._catalog.equipment:
                raise ValueError("Équipement absent du catalogue")
            gear._catalog = self._catalog
        for slot, identifier in self.equipped.items():
            if identifier not in self.items or self.items[identifier].slot != slot:
                raise ValueError("Équipement incompatible ou absent")
        return self

    def add_materials(self, materials):
        """Ajoute les matériaux fournis après validation de chaque entrée.

        Raises:
            ValueError: Si un matériau est inconnu ou si une quantité est négative
                ou n'est pas un entier strict. Toutes les entrées sont validées
                avant toute mutation de l'inventaire.
        """
        for identifier, amount in materials.items():
            self._catalog.material(identifier)
            if type(amount) is not int or amount < 0:
                raise ValueError("Quantité de butin invalide")
        for identifier, amount in materials.items():
            self.materials[identifier] = self.materials.get(identifier, 0) + amount

    def add_loot(self, family, tier: int, hide: int, trophy: int):
        """Convertit les quantités de butin d'une créature en matériaux d'inventaire."""
        self.add_materials(
            {
                material_id(family, tier, "hide"): hide,
                material_id(family, tier, "trophy"): trophy,
            }
        )

    def recipes(self):
        """Liste les recettes révélées par les matériaux déjà découverts."""
        discovered = {
            self._catalog.material(identifier) for identifier in self.materials
        }
        recipes = set()
        for _key, recipe in self._catalog.recipes.items():
            gear = self._catalog.equipment[recipe.equipment]
            for material, tier in discovered:
                if material in recipe.ingredients:
                    recipes.add(f"{gear.family}:{tier}:{gear.slot}")
        return sorted(recipes)

    def craft(self, recipe_id: str):
        """Fabrique un objet, consomme les ingrédients et avance le prochain ID.

        Returns:
            Identifiant attribué au nouvel objet ajouté à l'inventaire.

        Raises:
            ValueError: Si la recette est inconnue ou si les matériaux manquent.
        """
        gear = parse_recipe(recipe_id, self._catalog)
        if any(
            self.materials.get(key, 0) < amount
            for key, amount in gear.ingredients.items()
        ):
            raise ValueError("Matériaux insuffisants")
        identifier = f"item-{self.next_id:06d}"
        for key, amount in gear.ingredients.items():
            self.materials[key] -= amount
        self.items[identifier] = gear
        self.next_id += 1
        return identifier

    def equip(self, identifier: str):
        """Équipe un objet possédé et remplace l'objet déjà porté dans ce slot.

        Raises:
            ValueError: Si l'identifiant n'est pas présent dans l'inventaire.
        """
        if identifier not in self.items:
            raise ValueError("Objet absent de l'inventaire")
        self.equipped[self.items[identifier].slot] = identifier

    def unequip(self, slot):
        """Libère un emplacement connu ; un slot valide déjà vide reste inchangé.

        Raises:
            ValueError: Si le slot n'existe pas dans le catalogue.
        """
        slot = value(slot)
        if slot not in self._catalog.slots:
            raise ValueError("Emplacement inconnu")
        self.equipped.pop(slot, None)

    def bonuses(self):
        """Calcule les bonus des objets portés et des ensembles complets de même rang."""
        result = {}
        gears = [self.items[identifier] for identifier in self.equipped.values()]
        for gear in gears:
            for stat, amount in gear.bonuses.items():
                result[stat] = result.get(stat, 0) + amount
        by_definition = {gear.definition_id: gear for gear in gears}
        for definition in self._catalog.sets.values():
            if all(identifier in by_definition for identifier in definition.equipment):
                tiers = {
                    by_definition[identifier].tier
                    for identifier in definition.equipment
                }
                if len(tiers) == 1:
                    for stat, amount in definition.bonuses.items():
                        result[stat] = result.get(stat, 0) + amount * next(iter(tiers))
        return result

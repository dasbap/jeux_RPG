import json
import logging
import os
from pathlib import Path

from .factory.Character_factory import Character_factory
from .factory.factory import Factory
from .object_creation import ObjectCreation
from .save.safe_io import atomic_json, contained, valid_id

logger = logging.getLogger(__name__)


class GameController:
    """Coordonne les factories historiques et les sauvegardes locales."""

    allinstance = []

    def __init__(self):
        """Initialise les factories, la mémoire et enregistre le contrôleur."""
        self.id = len(GameController.allinstance) + 1
        self.factory = Factory()
        self.save_path = ""
        self.memory: dict[str, object | list] = {"creation": [], "last creation": None}

        self.__init_factory()
        GameController.allinstance.append(self)

    def __init_factory(self):
        self.add_factory(Character_factory())

    def set_save_path(self, path: str) -> bool:
        """Définit le répertoire utilisé pour les sauvegardes JSON."""
        self.save_path = path
        return True

    def create_save(self, id, **data) -> bool:
        """Écrit une sauvegarde JSON et met à jour l'historique en mémoire.

        Returns:
            False si le répertoire n'est pas configuré ou si l'écriture échoue ;
            True après une écriture réussie.

        Raises:
            ValueError: Si l'identifiant est invalide ou si le chemin cible sort
                du répertoire de sauvegarde.
        """
        if not self.save_path:
            return False
        filename = contained(
            self.save_path, Path(self.save_path) / f"id_{valid_id(str(id))}.json"
        )
        save = {"id": id, "data": data}
        try:
            atomic_json(filename, save)
            self.memory["creation"].append(save)
            self.memory["last creation"] = save
            return True
        except Exception as e:
            logger.exception(f"Erreur sauvegarde : {e}")
            return False

    def load_save(self, id) -> dict | None:
        """Charge une sauvegarde JSON depuis le répertoire configuré.

        Returns:
            Le document décodé, ou None si le répertoire n'est pas configuré,
            si le fichier est absent ou si sa lecture/décodification échoue.

        Raises:
            ValueError: Si l'identifiant est invalide ou si le chemin cible sort
                du répertoire de sauvegarde.
        """
        if not self.save_path:
            return None
        filename = contained(
            self.save_path, Path(self.save_path) / f"id_{valid_id(str(id))}.json"
        )
        if not os.path.isfile(filename):
            return None
        try:
            with open(filename, encoding="utf-8") as f:
                save = json.load(f)
            return save
        except Exception as e:
            logger.exception(f"Erreur lecture sauvegarde : {e}")
            return None

    def del_save(self, id) -> bool:
        """Supprime une sauvegarde et met à jour l'historique en mémoire.

        Returns:
            False si le répertoire n'est pas configuré, si le fichier est absent
            ou si sa suppression échoue ; True après suppression.

        Raises:
            ValueError: Si l'identifiant est invalide ou si le chemin cible sort
                du répertoire de sauvegarde.
        """
        if not self.save_path:
            return False
        filename = contained(
            self.save_path, Path(self.save_path) / f"id_{valid_id(str(id))}.json"
        )
        if os.path.isfile(filename):
            try:
                os.remove(filename)
                self.memory["creation"] = [
                    s for s in self.memory["creation"] if s["id"] != id
                ]
                if (
                    self.memory["last creation"]
                    and self.memory["last creation"]["id"] == id
                ):
                    self.memory["last creation"] = None
                return True
            except Exception as e:
                logger.exception(f"Erreur suppression sauvegarde : {e}")
                return False
        else:
            return False

    def add_factory(self, factory: ObjectCreation):
        """Enregistre une factory ; une seconde factory de même classe est ignorée."""
        self.factory.add(factory)

    def get_factory(self, type: ObjectCreation):
        """Retourne la factory du type demandé, ou None si elle est absente."""
        return self.factory.get(type)

    def clear_memory(self):
        """Réinitialise l'historique des objets créés en mémoire."""
        self.memory = {"creation": [], "last creation": None}

    def set_factory_target(self, type: ObjectCreation, new_target: object):
        """Configure la classe cible de la factory sélectionnée.

        Raises:
            AttributeError: Si aucune factory ne correspond au type demandé.
        """
        self.factory.get(type).set_object_target(new_target)

    def update_factory_target(self, type: ObjectCreation, new_target: object):
        """Remplace la classe cible et retourne le résultat du setter.

        Returns:
            Résultat booléen du setter de la factory.

        Raises:
            ValueError: Si aucune factory ne correspond au type demandé.
        """
        factory = self.factory.get(type)
        if factory is None:
            raise ValueError("Factory not found for given type")
        return factory.set_object_target(new_target)

    def update_factory_attribute(self, type: ObjectCreation, attribute: dict):
        """Fusionne les attributs fournis avec ceux déjà configurés sur la factory.

        La factory spécialisée peut valider les clés et valeurs. La méthode ne
        retourne pas le résultat de cette validation.
        """
        self.factory.get(type).update_attribute_required(**attribute)

    def set_factory_attribute(self, type: ObjectCreation, attribute: dict):
        """Remplace les attributs communs de la factory sélectionnée.

        La factory spécialisée peut refuser les clés ou valeurs et lever une
        exception ; son résultat éventuel n'est pas propagé par cette méthode.
        """
        self.factory.get(type).set_attribute_required(**attribute)

    def factory_create(self, type: ObjectCreation | str, **arg) -> object:
        """Crée un objet via une factory et mémorise le résultat obtenu.

        Si *type* est une chaîne, elle est résolue par nom de classe. Les
        arguments supplémentaires remplacent les attributs communs de la
        factory avant l'appel au constructeur ; la configuration reste donc
        modifiée pour les créations suivantes. Le résultat, y compris None,
        est ajouté à l'historique en mémoire.

        Raises:
            ValueError: Si le nom fourni ne correspond à aucune factory.
            AttributeError: Si une factory demandée par instance est absente.
        """
        if isinstance(type, str):
            type = self.factory.get_by_name(type)
        if type is None:
            raise ValueError("a unknow str for a reach factory")

        # Extract to_level if provided, otherwise use default
        to_level = arg.pop("to_level", {"to_level": 0})

        # Set the required attributes before creating
        factory_instance = self.factory.get(type)
        if arg:  # If there are remaining args (id, name, class_name)
            factory_instance.set_attribute_required(**arg)

        last_create = factory_instance.create_object(to_level)
        self.memory["last creation"] = last_create
        self.memory["creation"].append(last_create)
        return last_create


gameController = GameController()

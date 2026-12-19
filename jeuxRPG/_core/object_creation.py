"""Factory élémentaire configurable pour instancier des objets métier."""

from typing import Any


class ObjectCreation:
    """Décrit une classe cible et les attributs à fournir à sa construction."""

    def __init__(self):
        """Initialise une factory sans classe cible ni attribut obligatoire."""
        self.attribute_required: dict[str, Any] = {}
        self.object_target: type | None = None
        self.last_instance_create: Any | None = None
        self.group = None

    def __str__(self):
        """Retourne le nom de la factory suivi de la représentation de sa cible.

        Raises:
            AttributeError: Si aucune classe cible n'a été configurée.
        """
        return self.__class__.__name__ + self.object_target.__str__()

    def __repr__(self):
        """Délègue la représentation de débogage à `__str__`."""
        return self.__str__()

    def set_object_target(self, new_object_target: type) -> bool:
        """Définit la classe qui sera instanciée par cette factory."""
        self.object_target = new_object_target
        return True

    def del_object_target(self) -> None:
        """Retire la classe cible ; les créations suivantes ne produiront rien."""
        self.object_target = None

    def set_attribute_required(self, attribute_required: dict[str, Any]) -> bool:
        """Remplace les attributs communs utilisés lors des prochaines créations.

        Le dictionnaire fourni est conservé directement, sans copie.
        Retourne False si une clé n'est pas une chaîne ; True sinon.
        """
        try:
            if not all(isinstance(k, str) for k in attribute_required):
                raise ValueError("Keys must be strings")
            self.attribute_required = attribute_required
            return True
        except Exception:
            return False

    def update_attribute_required(self, **attribute_required: str) -> bool:
        """Met à jour les attributs communs sans supprimer les autres valeurs."""
        try:
            if not all(isinstance(k, str) for k in attribute_required):
                raise ValueError("Keys must be strings")
            self.attribute_required.update(attribute_required)
            return True
        except Exception:
            return False

    def reset_attribute_required(self) -> None:
        """Efface tous les attributs communs configurés."""
        self.attribute_required = {}

    def _update_groupe(self, creation):
        """Propage la dernière instance à un groupe compatible, s'il existe."""
        if hasattr(self.group, "last_create"):
            self.group.last_create = creation

    def create_object(self, attribute_spe: dict[str, Any] | None = None) -> object:
        """Instancie la classe cible en fusionnant attributs communs et spécifiques.

        Les attributs spécifiques sont prioritaires en cas de doublon. En
        l'absence de cible ou si le constructeur ou la notification du groupe
        échoue, retourne None. Les erreurs sont absorbées. L'instance est
        mémorisée avant la notification du groupe ; si celle-ci échoue, la
        référence reste donc dans `last_instance_create`.
        """
        if self.object_target is None:
            return None
        attribute_spe = attribute_spe or {}
        final_attrs = {**self.attribute_required, **attribute_spe}
        try:
            instance = self.object_target(**final_attrs)
            self.last_instance_create = instance
            self._update_groupe(instance)
            return instance
        except Exception:
            return None

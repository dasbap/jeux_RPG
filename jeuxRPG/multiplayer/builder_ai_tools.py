import json
from copy import deepcopy

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "list_maps",
            "description": (
                "Lister les cartes du projet avec leurs métadonnées et compteurs."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_map_overview",
            "description": "Obtenir les métadonnées et compteurs d'une carte précise.",
            "parameters": {
                "type": "object",
                "properties": {"map_id": {"type": "string", "minLength": 1}},
                "required": ["map_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_map_objects",
            "description": (
                "Lister un échantillon borné des objets d'un calque de carte."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "map_id": {"type": "string", "minLength": 1},
                    "kind": {
                        "type": "string",
                        "enum": ["decorations", "spawners", "sites", "exits"],
                    },
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                },
                "required": ["map_id", "kind"],
                "additionalProperties": False,
            },
        },
    },
]

_OBJECT_FIELDS = {
    "decorations": (
        "position",
        "kind",
        "scale",
        "rotation",
        "elevation",
        "solid",
    ),
    "spawners": (
        "position",
        "mob",
        "count",
        "level",
        "respawn_seconds",
        "respawn_profile",
        "hostile",
    ),
    "sites": ("position", "id", "name", "kind", "type"),
    "exits": ("position", "destination", "name", "world_exit", "travel_minutes"),
}


def snapshot_editor(editor):
    return {
        "maps": deepcopy(editor.maps) if isinstance(editor.maps, dict) else {},
        "active_map": editor.selected.get(),
        "active_tool": editor.tool.get(),
    }


def _map_overview(map_id, definition):
    from .builder_ai import _collection_count, _safe_project_value

    return {
        "id": _safe_project_value(map_id),
        "name": _safe_project_value(definition.get("name")),
        "width": _safe_project_value(definition.get("width")),
        "height": _safe_project_value(definition.get("height")),
        "biome": _safe_project_value(definition.get("biome")),
        "decorations": _collection_count(definition.get("decorations")),
        "spawners": _collection_count(definition.get("spawners")),
        "npcs": _collection_count(definition.get("sites")),
        "exits": _collection_count(definition.get("exits")),
    }


def _json_value(value):
    from .builder_ai import _safe_project_value

    return _safe_project_value(value)


def execute_tool(name, arguments, snapshot):
    if not isinstance(arguments, dict):
        raise ValueError("Les arguments de l’outil doivent être un objet.")
    maps = snapshot.get("maps", {})
    if name == "list_maps":
        if arguments:
            raise ValueError("Cet outil n’accepte aucun argument.")
        return {
            "maps": [
                _map_overview(map_id, definition)
                for map_id, definition in list(maps.items())[:100]
                if isinstance(definition, dict)
            ],
            "truncated": len(maps) > 100,
        }
    if name == "get_map_overview":
        if set(arguments) != {"map_id"}:
            raise ValueError("Paramètres invalides pour get_map_overview.")
        map_id = arguments["map_id"]
        if not isinstance(map_id, str) or map_id not in maps:
            raise ValueError("Carte inconnue.")
        definition = maps[map_id]
        if not isinstance(definition, dict):
            raise ValueError("Définition de carte invalide.")
        return _map_overview(map_id, definition)
    if name == "list_map_objects":
        if set(arguments) - {"map_id", "kind", "limit"} or not {
            "map_id",
            "kind",
        }.issubset(arguments):
            raise ValueError("Paramètres invalides pour list_map_objects.")
        map_id = arguments["map_id"]
        kind = arguments["kind"]
        limit = arguments.get("limit", 20)
        if not isinstance(map_id, str) or map_id not in maps:
            raise ValueError("Carte inconnue.")
        if not isinstance(kind, str) or kind not in _OBJECT_FIELDS:
            raise ValueError("Calque non autorisé.")
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("La limite doit être comprise entre 1 et 50.")
        definition = maps[map_id]
        if not isinstance(definition, dict):
            raise ValueError("Définition de carte invalide.")
        objects = definition.get(kind, [])
        if not isinstance(objects, list):
            raise ValueError("Calque de carte invalide.")
        items = []
        for item in objects[:limit]:
            if isinstance(item, dict):
                items.append(
                    {
                        field: _json_value(item[field])
                        for field in _OBJECT_FIELDS[kind]
                        if field in item and _json_value(item[field]) is not None
                    }
                )
        return {
            "map_id": map_id,
            "kind": kind,
            "items": items,
            "total": len(objects),
            "truncated": len(objects) > limit,
        }
    raise ValueError("Outil inconnu ou non autorisé.")

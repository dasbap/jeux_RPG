"""Provider-neutral AI image generation and deterministic sprite-sheet import."""

from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .sprite_catalog import validate


class SpriteGenerationCancelled(RuntimeError):
    pass


def _check_cancelled(cancel_event):
    if cancel_event is not None and cancel_event.is_set():
        raise SpriteGenerationCancelled("Génération annulée.")


ASSET_TYPES = ("character", "npc", "creature", "item", "icon", "environment", "effect")
STYLES = ("pixel_art", "illustration_2d")
SIZES = (8, 16, 24, 32)


@dataclass(frozen=True)
class SpriteGenerationRequest:
    prompt: str
    asset_type: str = "character"
    style: str = "pixel_art"
    width: int = 32
    height: int = 32
    columns: int = 1
    rows: int = 1
    frame_count: int = 1
    frame_ms: int = 180
    transparent_background: bool = True

    def validate(self):
        if (
            not isinstance(self.prompt, str)
            or not self.prompt.strip()
            or len(self.prompt) > 4000
        ):
            raise ValueError(
                "Décrivez le sprite avec un prompt de 1 à 4 000 caractères."
            )
        if self.asset_type not in ASSET_TYPES:
            raise ValueError("Type d'asset 2D inconnu.")
        if self.style not in STYLES:
            raise ValueError("Style 2D inconnu.")
        if self.width not in SIZES or self.height not in SIZES:
            raise ValueError(
                "Les dimensions finales doivent être de 8, 16, 24 ou 32 pixels."
            )
        if (
            type(self.columns) is not int
            or type(self.rows) is not int
            or not 1 <= self.columns <= 8
            or not 1 <= self.rows <= 8
        ):
            raise ValueError("La grille doit contenir entre 1 et 8 lignes et colonnes.")
        if (
            type(self.frame_count) is not int
            or not 1 <= self.frame_count <= 8
            or self.frame_count > self.columns * self.rows
        ):
            raise ValueError(
                "Le nombre d'images doit être compris entre 1 et 8 et tenir dans la grille."
            )
        if type(self.frame_ms) is not int or not 80 <= self.frame_ms <= 2000:
            raise ValueError(
                "La durée d'une image doit être comprise entre 80 et 2 000 ms."
            )
        if type(self.transparent_background) is not bool:
            raise ValueError("Le réglage de transparence doit être booléen.")
        return self


@dataclass(frozen=True)
class ImageGenerationConfig:
    endpoint: str
    model: str
    api_key: str = ""
    timeout: int = 120
    edit_endpoint: str = ""

    @classmethod
    def from_environment(cls):
        endpoint = os.environ.get(
            "RPG_SPRITE_IMAGE_API_URL", "https://api.openai.com/v1/images/generations"
        )
        model = os.environ.get("RPG_SPRITE_IMAGE_MODEL", "gpt-image-1")
        api_key = os.environ.get("RPG_SPRITE_IMAGE_API_KEY", "")
        return cls(
            endpoint=endpoint,
            model=model,
            api_key=api_key,
            edit_endpoint=os.environ.get("RPG_SPRITE_IMAGE_EDIT_API_URL", ""),
        )


class OpenAICompatibleImageProvider:
    def __init__(self, config: ImageGenerationConfig):
        if not re.match(r"^https?://", config.endpoint):
            raise ValueError("L'URL du fournisseur doit utiliser HTTP ou HTTPS.")
        if not config.model.strip():
            raise ValueError("Le modèle de génération est requis.")
        self.config = config

    def generate(
        self,
        options: SpriteGenerationRequest,
        reference_image: bytes | None = None,
        cancel_event=None,
    ) -> bytes:
        _check_cancelled(cancel_event)
        options.validate()
        if reference_image is not None and not reference_image.startswith(
            b"\x89PNG\r\n\x1a\n"
        ):
            raise ValueError("L'image de référence doit être un fichier PNG valide.")
        if reference_image is not None and len(reference_image) > 10 * 1024 * 1024:
            raise ValueError("L'image de référence dépasse 10 Mo.")
        if not self.config.api_key:
            raise RuntimeError(
                "Configurez RPG_SPRITE_IMAGE_API_KEY avant de lancer une génération."
            )
        prompt = (
            f"Create one game asset as a PNG image. Asset type: {options.asset_type}. "
            f"Art direction: {options.style}. Description: {options.prompt.strip()}. "
            f"Output a sprite sheet with exactly {options.columns} columns and {options.rows} rows, "
            f"read left to right then top to bottom. Use exactly {options.frame_count} animation frames; "
            "keep the subject centered consistently in every cell, with identical cell dimensions, "
            "stable silhouette, scale and baseline. No labels, captions, borders or cell separators. "
            + (
                "Use a transparent background."
                if options.transparent_background
                else "Use a plain uniform background."
            )
        )
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "size": "1024x1024",
            "n": 1,
            "output_format": "png",
            "background": "transparent" if options.transparent_background else "opaque",
        }
        headers = {}
        if self.config.api_key:
            headers["Authorization"] = "Bearer " + self.config.api_key
        endpoint = self.config.endpoint
        if reference_image is None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode("utf-8")
        else:
            boundary = "rpg-sprite-" + os.urandom(16).hex()
            endpoint = (
                self.config.edit_endpoint or endpoint.rsplit("/", 1)[0] + "/edits"
            )
            chunks = []
            for key, value in payload.items():
                chunks.extend(
                    (
                        f"--{boundary}\r\n".encode(),
                        f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                        str(value).encode("utf-8"),
                        b"\r\n",
                    )
                )
            chunks.extend(
                (
                    f"--{boundary}\r\n".encode(),
                    b'Content-Disposition: form-data; name="image"; filename="reference.png"\r\n',
                    b"Content-Type: image/png\r\n\r\n",
                    reference_image,
                    b"\r\n",
                    f"--{boundary}--\r\n".encode(),
                )
            )
            body = b"".join(chunks)
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        _check_cancelled(cancel_event)
        request = Request(endpoint, data=body, headers=headers, method="POST")
        try:
            with urlopen(request, timeout=self.config.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            detail = error.read(2048).decode("utf-8", errors="replace")
            raise RuntimeError(
                f"Le fournisseur IA a répondu HTTP {error.code}: {detail}"
            ) from error
        except (URLError, TimeoutError) as error:
            raise RuntimeError(
                f"Le fournisseur IA est indisponible: {error}"
            ) from error
        _check_cancelled(cancel_event)
        try:
            encoded = result["data"][0]["b64_json"]
            image = base64.b64decode(encoded, validate=True)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise RuntimeError(
                "Réponse du fournisseur invalide: image PNG encodée absente."
            ) from error
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Le fournisseur n'a pas retourné un fichier PNG.")
        return image


def png_to_sprite(
    png: bytes,
    options: SpriteGenerationRequest,
    *,
    name: str = "Sprite généré",
):
    options.validate()
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError(
            "Installez l'option de dépendances art pour importer les images générées."
        ) from error
    try:
        image = Image.open(BytesIO(png)).convert("RGBA")
    except Exception as error:
        raise ValueError("Le résultat IA n'est pas une image PNG lisible.") from error
    if image.width % options.columns or image.height % options.rows:
        raise ValueError(
            "Les dimensions de l'image ne correspondent pas exactement à la grille demandée."
        )
    cell_width = image.width // options.columns
    cell_height = image.height // options.rows
    frames = []
    palette = [None]
    for index in range(options.frame_count):
        column, row = index % options.columns, index // options.columns
        frame = image.crop(
            (
                column * cell_width,
                row * cell_height,
                (column + 1) * cell_width,
                (row + 1) * cell_height,
            )
        )
        visible_alpha = frame.getchannel("A").point(
            lambda value: 255 if value >= 128 else 0
        )
        if visible_alpha.getbbox() is None:
            raise ValueError(f"La cellule d'animation {index + 1} est vide.")
        frame = frame.resize(
            (options.width, options.height),
            Image.Resampling.NEAREST
            if options.style == "pixel_art"
            else Image.Resampling.LANCZOS,
        )
        rgba = frame.load()
        quantized = frame.convert("RGB").quantize(
            colors=15, method=Image.Quantize.MEDIANCUT
        )
        colors = quantized.getpalette()[:45]
        used = sorted(set(quantized.getdata()))
        remap = {}
        for color_index in used:
            offset = color_index * 3
            color = "#{:02x}{:02x}{:02x}".format(*colors[offset : offset + 3])
            if color not in palette:
                palette.append(color)
            remap[color_index] = palette.index(color)
        rows = []
        for y in range(options.height):
            rows.append(
                "".join(
                    "0"
                    if rgba[x, y][3] < 128
                    else "0123456789abcdef"[remap[quantized.getpixel((x, y))]]
                    for x in range(options.width)
                )
            )
        frames.append(rows)
    sprite = {
        "name": name.strip()[:80] or "Sprite généré",
        "width": options.width,
        "height": options.height,
        "palette": palette,
        "frames": frames,
        "frame_ms": options.frame_ms,
        "metadata": {
            "asset_type": options.asset_type,
            "style": options.style,
            "prompt": options.prompt.strip(),
            "generator": "ai",
        },
    }
    validate({"assets": {"generated": sprite}, "bindings": {}})
    return sprite

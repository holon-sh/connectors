import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated, Final, TypedDict

import typer
import yaml

WELL_KNOWN_CATALOG: Final[Path] = Path(".well-known") / "api-catalog"
ENCODING: Final[str] = "utf-8"
MEDIA_TYPES: Final[Mapping[str, str]] = {
    ".json": "application/openapi+json",
    ".yaml": "application/openapi+yaml",
    ".yml": "application/openapi+yaml",
}


@dataclass(frozen=True, slots=True)
class ServiceDescLink:
    href: str
    type: str


CatalogEntry = TypedDict("CatalogEntry", {"service-desc": list[dict[str, str]]})


class CatalogDocument(TypedDict):
    linkset: list[CatalogEntry]


def is_openapi_document(path: Path) -> bool:
    try:
        parsed: object = yaml.safe_load(path.read_bytes())
    except OSError, yaml.YAMLError:
        return False
    return (
        isinstance(parsed, dict)
        and isinstance(parsed.get("openapi"), str)
        and isinstance(parsed.get("info"), dict)
    )


def is_visible_spec(path: Path, site_dir: Path, output_path: Path) -> bool:
    if not path.is_file() or path.resolve() == output_path:
        return False
    relative_parts = path.relative_to(site_dir).parts
    return not any(part.startswith(".") for part in relative_parts)


def collect_links(site_dir: Path, output_path: Path) -> list[ServiceDescLink]:
    candidates = sorted(
        path
        for path in site_dir.rglob("*")
        if is_visible_spec(path, site_dir, output_path)
    )
    links: list[ServiceDescLink] = []
    for path in candidates:
        media_type = MEDIA_TYPES.get(path.suffix.lower())
        if media_type is None or not is_openapi_document(path):
            continue
        href = f"/{path.relative_to(site_dir).as_posix()}"
        links.append(ServiceDescLink(href=href, type=media_type))
    return links


def build_catalog(
    site_dir: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
            help="Root directory served at the site origin.",
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            dir_okay=False,
            resolve_path=True,
            help="Catalog file path; defaults to <site_dir>/.well-known/api-catalog.",
        ),
    ] = None,
) -> None:
    default_output = (site_dir / WELL_KNOWN_CATALOG).resolve()
    output_path = output if output is not None else default_output
    links = collect_links(site_dir, output_path)
    if not links:
        msg = f"no OpenAPI descriptions found in {site_dir}"
        raise typer.BadParameter(msg)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = [asdict(link) for link in links]
    document: CatalogDocument = {"linkset": [{"service-desc": serialized}]}
    output_path.write_text(json.dumps(document, indent=2) + "\n", encoding=ENCODING)


if __name__ == "__main__":
    typer.run(build_catalog)

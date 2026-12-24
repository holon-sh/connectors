import json
import sys
from pathlib import Path

import yaml


def is_openapi_document(path: Path) -> bool:
    with path.open("rb") as stream:
        return "openapi" in yaml.safe_load(stream)


site = Path(sys.argv[1])
links = [
    {"href": f"/v1/{path.name}", "type": f"application/openapi+{path.suffix[1:]}"}
    for path in sorted(site.glob("v1/*"))
    if is_openapi_document(path)
]
catalog = site / ".well-known" / "api-catalog"
catalog.parent.mkdir(exist_ok=True)
catalog.write_text(
    json.dumps({"linkset": [{"service-desc": links}]}, indent=2) + "\n",
    encoding="utf-8",
)

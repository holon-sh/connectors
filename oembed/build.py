import json
import sys
from pathlib import Path
from urllib.parse import urlsplit


def document(provider):
    endpoint = urlsplit(provider["endpoint"])
    name = provider["name"]
    text = {"type": "string", "nullable": True}
    return {
        "openapi": "3.0.3",
        "info": {"title": f"{name} public embeds", "version": "1"},
        "externalDocs": {"url": provider["docs"]},
        "servers": [{"url": f"https://{endpoint.netloc}"}],
        "paths": {
            endpoint.path: {
                "get": {
                    "operationId": "get_embed",
                    "summary": f"Get embed metadata for {provider['resource']}.",
                    "parameters": [
                        {
                            "name": "url",
                            "in": "query",
                            "required": True,
                            "description": f"Public {name} URL.",
                            "schema": {"type": "string", "format": "uri", "pattern": provider["pattern"]},
                        },
                        {
                            "name": "format",
                            "in": "query",
                            "schema": {"type": "string", "enum": ["json"], "default": "json"},
                        },
                    ],
                    "responses": {
                        "200": {
                            "description": "Embed type and metadata for the requested URL.",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "required": ["type"],
                                        "properties": {
                                            "type": {"type": "string"},
                                            "title": text,
                                            "provider_name": text,
                                            "author_name": text,
                                            "url": text,
                                            "html": text,
                                            "thumbnail_url": text,
                                        },
                                    }
                                }
                            },
                        }
                    },
                }
            }
        },
    }


out = Path(sys.argv[1])
providers = json.loads(Path(__file__).with_name("providers.json").read_text())
for slug, provider in providers.items():
    (out / f"{slug}-embed.json").write_text(json.dumps(document(provider), indent=2) + "\n")

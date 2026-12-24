import re
import sys

source, out = sys.argv[1:]
s = open(source).read()

HEADER = """\
# Copy of https://github.com/intercom/Intercom-OpenAPI descriptions/2.14/api.intercom.io.yaml (MIT).
# Changes: the bearerAuth security scheme is declared as OAuth 2.0 with oauth2MetadataUrl (OpenAPI 3.2),
# and response schemas are corrected where api.intercom.io answers differently (checked 2026-11-24).
"""
BEARER = """\
      type: http
      scheme: bearer
"""
OAUTH = """\
      type: oauth2
      oauth2MetadataUrl: https://api.intercom.io/.well-known/oauth-authorization-server
      flows:
        authorizationCode:
          authorizationUrl: https://app.intercom.com/oauth
          tokenUrl: https://api.intercom.io/auth/eagle/token
          scopes: {}
"""
assert s.count(BEARER) == 1
s = s.replace(BEARER, OAUTH)

SCHEMA = r"^    %s:\n(?:(?:      .*|)\n)+"
PROPERTY = r"^        %s:\n(?:          .*\n)+"

def patch(text, pattern, name, fn):
    m = re.search(pattern % re.escape(name), text, re.M)
    assert m, name
    new = fn(m.group(0))
    assert new != m.group(0), "no change in " + name
    return text[:m.start()] + new + text[m.end():]

def edit(schema, key, fn):
    global s
    s = patch(s, SCHEMA, schema, lambda t: patch(t, PROPERTY, key, fn))

def swap(old, new):
    return lambda p: p.replace(old, new, 1)

def add_enum(value, after):
    return swap("          - %s\n" % after, "          - %s\n          - %s\n" % (after, value))

def nullable(p):
    assert "nullable: true" not in p
    return re.sub(r"^(          type: \w+\n)", r"\1          nullable: true\n", p, count=1, flags=re.M)

def nullable_ref(p):
    m = re.search(r'^          "?\$ref"?: (\S+)\n', p, re.M)
    assert m and "          nullable: true\n" in p
    p = p.replace("          nullable: true\n", "", 1)
    return p.replace(m.group(0), "          anyOf:\n          - \"$ref\": %s\n          - type: string\n            nullable: true\n            enum:\n            - null\n" % m.group(1), 1)

edit("cursor_pages", "per_page", swap("          type: integer\n",
     "          oneOf:\n          - type: integer\n          - type: string\n            pattern: '^[0-9]+$'\n"))
for key in ("admin_assignee_id", "team_assignee_id"):
    edit("ticket", key, swap("          type: string\n", "          oneOf:\n          - type: string\n          - type: integer\n"))
for key in ("email", "email_domain"):
    edit("contact", key, nullable)
for name in ("conversation", "conversation_list_item"):
    edit(name, "priority", add_enum("none", "not_priority"))
for key in ("time_to_assignment", "time_to_admin_reply", "time_to_first_close", "time_to_last_close", "median_time_to_reply",
            "first_assignment_at", "first_admin_reply_at", "first_close_at", "last_assignment_at",
            "first_contact_reply_at", "last_contact_reply_at", "last_assignment_admin_reply_at", "last_admin_reply_at", "last_close_at", "last_closed_by_id", "handling_time"):
    edit("conversation_statistics", key, nullable)
edit("conversation_source", "type", swap("          enum:", "          x-extensible-enum:"))
edit("conversation_source", "subject", nullable)
for name, key in [("admin_with_app", "app"), ("article", "statistics"), ("article_list_item", "translated_content"),
                  ("collection", "translated_content"), ("conversation_list_item", "ai_agent"), ("conversation", "ai_agent"),
                  ("conversation_part", "assigned_to"), ("conversation_part", "email_message_metadata"),
                  ("conversation_part", "metadata"), ("conversation_part", "event_details"),
                  ("create_collection_request", "translated_content"), ("ticket_part", "assigned_to"),
                  ("update_collection_request", "translated_content")]:
    edit(name, key, nullable_ref)
s = patch(s, SCHEMA, "custom_attributes", swap("        - type: integer\n", "        - type: integer\n        - type: number\n        - type: boolean\n"))
edit("data_attribute", "data_type", add_enum("datetime", "date"))
edit("help_center", "display_name", nullable)
edit("internal_article_list_item", "id", swap("          type: string\n", "          type: integer\n"))
edit("internal_article_list_item", "id", swap("example: '6871119'", "example: 6871119"))

m = re.search(r'(      - name: contact_id\n        in: path\n        required: true\n        description: [^\n]*\n        example: \'123\'\n        schema:\n          type: )integer(\n      tags:\n      - Notes\n      - Contacts\n      operationId: createNote\n)', s)
assert m, "createNote contact_id"
s = s[:m.start()] + m.group(1) + "string" + m.group(2) + s[m.end():]

open(out, "w").write(HEADER + s)

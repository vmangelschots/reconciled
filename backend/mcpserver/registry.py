"""The tools the MCP endpoint offers, each with its arguments declared once:
the declaration gives the JSON Schema clients see and checks the arguments
before the tool runs. Nothing here knows about HTTP or JSON-RPC, so the
transport can be swapped (issue #79) without touching the tools."""

from dataclasses import dataclass, field

from budgets import utils

from . import format as fmt


class ToolError(Exception):
    """A message for the assistant: what was wrong with its call."""


@dataclass
class Arg:
    name: str
    kind: str  # month, date, year, integer, boolean, string, amount, integer_list, parts
    description: str
    required: bool = False
    minimum: int | None = None
    maximum: int | None = None
    max_items: int | None = None

    def schema(self):
        base = {
            "month": {"type": "string", "pattern": r"^\d{4}-\d{2}$"},
            "date": {"type": "string", "format": "date"},
            "year": {"type": "integer", "minimum": 1900, "maximum": 2200},
            "integer": {"type": "integer"},
            "boolean": {"type": "boolean"},
            "string": {"type": "string"},
            "amount": {"type": "string", "pattern": r"^-?\d+(\.\d{1,2})?( EUR)?$"},
            "integer_list": {"type": "array", "items": {"type": "integer"}},
            "parts": {"type": "array", "items": PART_SCHEMA},
        }[self.kind]
        schema = {**base, "description": self.description}
        if self.minimum is not None:
            schema["minimum"] = self.minimum
        if self.maximum is not None:
            schema["maximum"] = self.maximum
        if self.max_items is not None:
            schema["maxItems"] = self.max_items
        return schema

    def parse(self, value):
        """The value as the tool wants it, or ValueError saying why not."""
        kind = self.kind
        if kind == "month":
            return fmt.parse_month(value)
        if kind == "date":
            return fmt.parse_day(value)
        if kind == "amount":
            return fmt.parse_amount(value)
        if kind == "boolean":
            if not isinstance(value, bool):
                raise ValueError("must be true or false")
            return value
        if kind == "string":
            if not isinstance(value, str):
                raise ValueError("must be text")
            return value
        if kind == "integer_list":
            if not isinstance(value, list) or not all(_is_int(v) for v in value):
                raise ValueError("must be a list of ids")
            self._check_length(value)
            return value
        if kind == "parts":
            if not isinstance(value, list):
                raise ValueError("must be a list of parts")
            self._check_length(value)
            return [_parse_part(index, part) for index, part in enumerate(value)]
        if not _is_int(value):
            raise ValueError("must be a whole number")
        low = self.minimum if self.minimum is not None else (1900 if kind == "year" else None)
        high = self.maximum if self.maximum is not None else (2200 if kind == "year" else None)
        if low is not None and value < low:
            raise ValueError(f"must be at least {low}")
        if high is not None and value > high:
            raise ValueError(f"must be at most {high}")
        return value


    def _check_length(self, value):
        if self.max_items is not None and len(value) > self.max_items:
            raise ValueError(f"can hold at most {self.max_items} items")


# One part of a split, as split_transaction takes it.
PART_SCHEMA = {
    "type": "object",
    "properties": {
        "amount": {
            "type": "string",
            "pattern": r"^-?\d+(\.\d{1,2})?( EUR)?$",
            "description": "The part's amount, with the transaction's sign, e.g. \"-25.00\".",
        },
        "category_id": {"type": "integer", "description": "The part's category (an id from list_categories)."},
        "transfer_account_id": {
            "type": "integer",
            "description": "Make the part a transfer to this account instead (an id from list_accounts).",
        },
        "notes": {"type": "string", "description": "Notes for the part."},
    },
    "required": ["amount"],
    "additionalProperties": False,
}


def _parse_part(index, part):
    """{"amount", "category_id"?, "transfer_account_id"?, "notes"?} -> the same
    keys with amount in cents, or ValueError naming the part as parts[i]."""
    where = f"[{index}]"
    if not isinstance(part, dict):
        raise ValueError(f"{where} must be an object with an amount")
    unknown = sorted(set(part) - set(PART_SCHEMA["properties"]))
    if unknown:
        raise ValueError(f"{where} has an unknown field {unknown[0]!r}")
    if part.get("amount") is None:
        raise ValueError(f"{where}.amount is required")
    try:
        parsed = {"amount": fmt.parse_amount(part["amount"])}
    except ValueError as e:
        raise ValueError(f"{where}.amount {e}") from None
    for key in ("category_id", "transfer_account_id"):
        value = part.get(key)
        if value is not None and not _is_int(value):
            raise ValueError(f"{where}.{key} must be a whole number")
        parsed[key] = value
    notes = part.get("notes")
    if notes is not None and not isinstance(notes, str):
        raise ValueError(f"{where}.notes must be text")
    parsed["notes"] = notes or ""
    return parsed


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass
class Tool:
    name: str
    title: str
    description: str
    handler: object
    args: list = field(default_factory=list)
    # A tool that changes data: only read & write tokens see or call it, and
    # it runs in one atomic block. See openspec/specs/mcp-server.
    writes: bool = False
    destructive: bool = False
    idempotent: bool = False

    def listing(self):
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": {a.name: a.schema() for a in self.args},
                "required": [a.name for a in self.args if a.required],
                "additionalProperties": False,
            },
            "annotations": self.annotations(),
        }

    def annotations(self):
        hints = {"title": self.title, "readOnlyHint": not self.writes, "openWorldHint": False}
        if self.writes:
            hints["destructiveHint"] = self.destructive
            hints["idempotentHint"] = self.idempotent
        return hints

    def parse(self, arguments):
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise ToolError("Arguments must be an object.")
        known = {a.name: a for a in self.args}
        unknown = sorted(set(arguments) - set(known))
        if unknown:
            raise ToolError(f"Unknown argument {unknown[0]!r}. This tool takes: {', '.join(known) or 'nothing'}.")
        parsed = {}
        for arg in self.args:
            value = arguments.get(arg.name)
            if value is None:
                if arg.required:
                    raise ToolError(f"{arg.name} is required.")
                continue
            try:
                parsed[arg.name] = arg.parse(value)
            except ValueError as e:
                # parts[1].amount ... reads better without the space.
                joiner = "" if str(e).startswith("[") else " "
                raise ToolError(f"{arg.name}{joiner}{e}.") from None
        return parsed

    def call(self, arguments):
        """Check the arguments, then run. Nothing is read for a bad call."""
        return self.handler(**self.parse(arguments))


TOOLS = {}


def tool(name, title, description, args=(), writes=False, destructive=False, idempotent=False):
    def register(handler):
        TOOLS[name] = Tool(
            name,
            title,
            description.strip(),
            handler,
            list(args),
            writes=writes,
            destructive=destructive,
            idempotent=idempotent,
        )
        return handler

    return register


def current_month():
    return utils.today().replace(day=1)

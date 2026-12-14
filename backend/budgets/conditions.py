"""Conditions on fill rules: fill a percentage of the amount while a reserve
is below its goal - see openspec/specs/fill-rules, "A condition on a
reserve" and "A condition without its reserve"."""

from .models import CONDITION_KINDS, Category


class ConditionError(ValueError):
    pass


def parse_condition(category, kind, value):
    """(reserve, percent) from a rule PUT's `condition`, or None to clear it.
    Raises ConditionError when it isn't allowed."""
    if value is None:
        return None
    if kind not in CONDITION_KINDS:
        raise ConditionError("Only a Top up to, Add each month or Save up to rule can fill less while a reserve is below its goal.")
    if not isinstance(value, dict):
        raise ConditionError("Give a reserve and a percentage.")
    reserve_id, percent = value.get("reserve_id"), value.get("percent")
    if not isinstance(percent, int) or isinstance(percent, bool) or not 0 <= percent <= 99:
        raise ConditionError("The percentage is a whole number from 0 to 99.")
    if reserve_id == category.id:
        raise ConditionError(f"{category.name} can't fill less while it is below its own goal.")
    reserve = Category.objects.filter(id=reserve_id, is_reserve=True).first() if isinstance(reserve_id, int) else None
    if reserve is None:
        raise ConditionError("Pick a reserve.")
    return reserve, percent


def set_condition(category, parsed):
    if parsed is None:
        category.clear_condition()
    else:
        category.condition_reserve, category.condition_percent = parsed
    category.save(update_fields=["condition_reserve", "condition_percent", "updated_at"])


def dependents(reserve):
    """The pots whose condition is on `reserve`, by name."""
    return list(Category.objects.filter(condition_reserve=reserve).order_by("name"))


def drop_conditions_on(reserve):
    """Its dependents fill their full amount again; their fills stay."""
    Category.objects.filter(condition_reserve=reserve).update(condition_reserve=None, condition_percent=None)


def condition_of(category):
    """{reserve_id, reserve_name, percent} or None."""
    if category.condition_reserve_id is None or category.condition_percent is None:
        return None
    return {
        "reserve_id": category.condition_reserve_id,
        "reserve_name": category.condition_reserve.name,
        "percent": category.condition_percent,
    }

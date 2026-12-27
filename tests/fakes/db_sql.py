# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""SQLAlchemy expression trees evaluated over Python rows, with SQL's three-valued logic.

Only the shapes the repositories issue. Anything else raises `NotImplementedError` naming
the node, so a gap never passes silently.
"""

import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import (
    BinaryExpression,
    BindParameter,
    BooleanClauseList,
    Cast,
    ClauseList,
    ColumnClause,
    False_,
    Grouping,
    Label,
    Null,
    True_,
    Tuple,
    UnaryExpression,
)
from sqlalchemy.sql.functions import FunctionElement

AGGREGATES = frozenset({"count", "max", "min"})

_COMPARISONS: Mapping[Any, Callable[[Any, Any], Any]] = {
    operators.eq: lambda a, b: a == b,
    operators.ne: lambda a, b: a != b,
    operators.lt: lambda a, b: a < b,
    operators.le: lambda a, b: a <= b,
    operators.gt: lambda a, b: a > b,
    operators.ge: lambda a, b: a >= b,
    operators.add: lambda a, b: a + b,
    operators.sub: lambda a, b: a - b,
}


class SqlEvaluator:
    """One statement's evaluation: `now` is the transaction's, `functions` are the
    database-side functions the schema defines."""

    def __init__(
        self, now: datetime, functions: Mapping[str, Callable[..., object]] | None = None
    ) -> None:
        self._now = now
        self._functions = functions or {}

    @staticmethod
    def refuse(node: object) -> NotImplementedError:
        return NotImplementedError(f"InMemoryOrm does not interpret {type(node).__name__}: {node}")

    def holds(self, clause: object, row: Mapping[str, object]) -> bool:
        return clause is None or self.value(clause, row) is True

    def value(
        self,
        node: Any,
        row: Mapping[str, object],
        *,
        excluded: Mapping[str, object] | None = None,
        group: Sequence[Mapping[str, object]] | None = None,
    ) -> Any:
        def of(child: Any) -> Any:
            return self.value(child, row, excluded=excluded, group=group)

        if isinstance(node, BindParameter):
            return node.effective_value
        if isinstance(node, Null):
            return None
        if isinstance(node, True_):
            return True
        if isinstance(node, False_):
            return False
        if isinstance(node, Grouping):
            return of(node.element)
        if isinstance(node, Label):
            return of(node.element)
        if isinstance(node, Cast):
            return self._cast(node, of(node.clause))
        if isinstance(node, Tuple):
            return tuple(of(each) for each in node.clauses)
        if isinstance(node, BooleanClauseList):
            return self._boolean(node.operator, [of(each) for each in node.clauses], node)
        if isinstance(node, ClauseList):
            return [of(each) for each in node.clauses]
        if isinstance(node, UnaryExpression):
            if node.operator is not operators.inv:
                raise self.refuse(node)
            inner = of(node.element)
            return None if inner is None else not inner
        if isinstance(node, BinaryExpression):
            return self._binary(node, of)
        if isinstance(node, FunctionElement):
            return self._function(node, of, row, group)
        if isinstance(node, ColumnClause):
            return self._column(node, row, excluded)
        raise self.refuse(node)

    def _cast(self, node: Cast[Any], value: object) -> object:
        """Only to text, spelt as `jsonb` spells it: keys by length, then bytes."""
        if not isinstance(node.type, String):
            raise self.refuse(node)
        if value is None or isinstance(value, str):
            return value
        return json.dumps(self._jsonb_order(value), ensure_ascii=False)

    def _jsonb_order(self, value: object) -> object:
        if isinstance(value, dict):
            keys = sorted(value, key=lambda key: (len(key.encode()), key.encode()))
            return {key: self._jsonb_order(value[key]) for key in keys}
        if isinstance(value, list):
            return [self._jsonb_order(each) for each in value]
        return value

    def _column(
        self,
        node: ColumnClause[Any],
        row: Mapping[str, object],
        excluded: Mapping[str, object] | None,
    ) -> Any:
        if node.is_literal:
            quoted = re.fullmatch(r"'([^']*)'", node.name)
            if quoted is None:
                raise self.refuse(node)
            return quoted.group(1)
        if excluded is not None and getattr(node.table, "name", None) == "excluded":
            return excluded[node.name]
        return row[node.name]

    def _boolean(self, operator: Any, values: list[Any], node: object) -> Any:
        if operator is operators.and_:
            decides = False
        elif operator is operators.or_:
            decides = True
        else:
            raise self.refuse(node)
        if any(value is decides for value in values):
            return decides
        return None if any(value is None for value in values) else not decides

    def _binary(self, node: BinaryExpression[Any], of: Callable[[Any], Any]) -> Any:
        operator = node.operator
        left = of(node.left)
        if operator in (operators.between_op, operators.not_between_op):
            low, high = (of(each) for each in node.right.clauses)
            if left is None or low is None or high is None:
                return None
            return (low <= left <= high) is (operator is operators.between_op)
        right = of(node.right)
        if operator is operators.is_:
            return left is right
        if operator is operators.is_not:
            return left is not right
        if operator is operators.is_distinct_from:
            return left != right
        if operator is operators.is_not_distinct_from:
            return left == right
        opstring = getattr(operator, "opstring", None)
        if opstring == "->>" or operator is operators.json_getitem_op:
            found = None if left is None else left.get(right)
            return found if found is None or isinstance(found, str) else str(found)
        if left is None or right is None:
            return None
        if operator in _COMPARISONS:
            return _COMPARISONS[operator](left, right)
        if operator is operators.in_op:
            return left in right
        if operator is operators.not_in_op:
            return left not in right
        if operator in (operators.like_op, operators.not_like_op):
            found_like = self._like(left, right, node, 0)
            return found_like is (operator is operators.like_op)
        if operator in (operators.ilike_op, operators.not_ilike_op):
            found_like = self._like(left, right, node, re.IGNORECASE)
            return found_like is (operator is operators.ilike_op)
        # `jsonb - text[]` removes keys, `jsonb || jsonb` merges.
        if opstring == "-" and isinstance(left, dict):
            return {key: value for key, value in left.items() if key not in right}
        if opstring == "||" and isinstance(left, dict):
            return {**left, **right}
        raise self.refuse(node)

    def _like(self, value: str, pattern: str, node: BinaryExpression[Any], flags: int) -> bool:
        escape = node.modifiers.get("escape") or "\\"
        regex: list[str] = []
        characters = iter(pattern)
        for character in characters:
            if character == escape:
                regex.append(re.escape(next(characters, escape)))
            elif character == "%":
                regex.append(".*")
            elif character == "_":
                regex.append(".")
            else:
                regex.append(re.escape(character))
        return re.fullmatch("".join(regex), value, flags | re.DOTALL) is not None

    def _function(
        self,
        node: FunctionElement[Any],
        of: Callable[[Any], Any],
        row: Mapping[str, object],
        group: Sequence[Mapping[str, object]] | None,
    ) -> Any:
        name = node.name.lower()
        arguments = list(node.clauses)
        if name in AGGREGATES:
            if group is None:
                raise self.refuse(node)
            if name == "count" and (not arguments or str(arguments[0]) == "*"):
                return len(group)
            values = [self.value(arguments[0], each) for each in group]
            present = [value for value in values if value is not None]
            if name == "count":
                return len(present)
            if not present:
                return None
            return max(present) if name == "max" else min(present)
        if name == "now":
            return self._now
        if name == "coalesce":
            return next((value for value in map(of, arguments) if value is not None), None)
        if name == "greatest":
            return max((value for value in map(of, arguments) if value is not None), default=None)
        if name in self._functions:
            return self._functions[name](*map(of, arguments))
        raise self.refuse(node)

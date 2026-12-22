from collections import deque
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Iterator, Sequence
from cnf_format import parse_cnf_file

def _parse_literal(literal: str) -> tuple[str, bool]:
    """Return (variable_name, is_negated)."""
    if not isinstance(literal, str):
        raise ValueError(f"Each literal must be a string; got {literal!r}")

    literal = literal.strip()
    is_negated = literal.startswith("~")
    name = literal[1:] if is_negated else literal

    if not name or name.startswith("~"):
        raise ValueError(f"Invalid literal syntax: {literal!r}")

    return name, is_negated


@dataclass
class KSResult:
    """Relations remaining after KS(5) reaches a fixed point."""

    variables: tuple[str, ...]
    k: int
    _bad: dict[tuple[int, ...], bytearray]
    _variable_to_id: dict[str, int]
    _empty_clause: bool = False

    @property
    def has_empty_relation(self) -> bool:
        """True if a relation is empty, or the formula contains an empty clause."""
        return self._empty_clause or any(
            all(table) for table in self._bad.values()
        )

    def _canonical_scope_and_code(
        self,
        scope: Sequence[str],
        assignment: Sequence[int],
    ) -> tuple[tuple[int, ...], int]:
        scope = tuple(scope)
        assignment = tuple(assignment)

        if not scope:
            raise ValueError("A queried relation scope must not be empty.")
        if len(scope) != len(assignment):
            raise ValueError("scope and assignment must have the same length.")
        if len(scope) > self.k:
            raise ValueError(f"Scope size cannot exceed k={self.k}.")
        if len(set(scope)) != len(scope):
            raise ValueError("A scope cannot contain a variable more than once.")

        pairs = []
        for name, value in zip(scope, assignment):
            if name not in self._variable_to_id:
                raise ValueError(f"Unknown variable: {name!r}")
            if value not in (0, 1):
                raise ValueError(f"Binary labels must be 0 or 1; got {value!r}")
            pairs.append((self._variable_to_id[name], int(value)))

        pairs.sort()
        canonical_scope = tuple(variable_id for variable_id, _ in pairs)
        code = sum(
            value << position
            for position, (_, value) in enumerate(pairs)
        )
        return canonical_scope, code

    def is_allowed(
        self,
        scope: Sequence[str],
        assignment: Sequence[int],
    ) -> bool:
        """Check whether a labeling remains in a scope's KS relation."""
        canonical_scope, code = self._canonical_scope_and_code(scope, assignment)
        return not bool(self._bad[canonical_scope][code])

    def iter_allowed_assignments(
        self,
        scope: Sequence[str],
    ) -> Iterator[tuple[int, ...]]:
        """Yield allowed labelings in the scope's declared variable order."""
        scope = tuple(scope)

        if not scope:
            raise ValueError("A queried relation scope must not be empty.")
        if len(scope) > self.k:
            raise ValueError(f"Scope size cannot exceed k={self.k}.")
        if len(set(scope)) != len(scope):
            raise ValueError("A scope cannot contain a variable more than once.")

        try:
            # 1. Get the IDs in the original order requested
            original_ids = [self._variable_to_id[name] for name in scope]
            # 2. Create the canonical sorted tuple for the dictionary key
            canonical_scope = tuple(sorted(original_ids))
        except KeyError as exc:
            raise ValueError(f"Unknown variable: {exc.args[0]!r}") from None

        # 3. Create a map from variable ID to its bit position in the canonical code
        # Example: if canonical_scope is (0, 2), then {0: 0, 2: 1}
        id_to_pos = {vid: pos for pos, vid in enumerate(canonical_scope)}

        bad = self._bad[canonical_scope]
        size = len(canonical_scope)

        for code in range(1 << size):
            if not bad[code]:
                # 4. Extract bits using the original_ids order
                yield tuple((code >> id_to_pos[vid]) & 1 for vid in original_ids)


def _run_ks5(
    variables: Sequence[str],
    clauses: Iterable[Sequence[str]],
) -> KSResult:
    """
    Internal KS(5) runner.

    It accepts clauses of 0–3 literals because substitution can shorten
    an original three-literal clause. A zero-literal clause is an immediate
    contradiction.
    """
    variables = tuple(variables)

    if len(set(variables)) != len(variables):
        raise ValueError("Variable names must be unique.")
    if any(not isinstance(name, str) or not name for name in variables):
        raise ValueError("Variable names must be non-empty strings.")

    variable_to_id = {name: index for index, name in enumerate(variables)}
    n = len(variables)
    k = 5

    bad: dict[tuple[int, ...], bytearray] = {}
    counters: dict[tuple[int, ...], list[bytearray]] = {}

    # Dense relation tables for every scope up to size k.
    for size in range(1, k + 1):
        for scope in combinations(range(n), size):
            bad[scope] = bytearray(1 << size)

            # For each omitted variable in this scope, count the labels that
            # support each assignment to the remaining variables.
            if size >= 2:
                counters[scope] = [
                    bytearray([2]) * (1 << (size - 1))
                    for _ in range(size)
                ]

    queue: deque[tuple[tuple[int, ...], int]] = deque()
    empty_clause = False

    def mark_bad(scope: tuple[int, ...], code: int) -> None:
        """Mark a labeling illegal and queue it at most once."""
        if not bad[scope][code]:
            bad[scope][code] = 1
            queue.append((scope, code))

    # Every clause contributes the single assignment that falsifies all
    # its literals.
    for raw_clause in clauses:
        if isinstance(raw_clause, (str, bytes)):
            raise ValueError("A clause must be a sequence of literals.")

        clause = tuple(raw_clause)
        if len(clause) > 3:
            raise ValueError("KS(5) input clauses may contain at most 3 literals.")

        if len(clause) == 0:
            empty_clause = True
            continue

        falsifying_values: dict[str, int] = {}
        tautology = False

        for literal in clause:
            name, is_negated = _parse_literal(literal)

            if name not in variable_to_id:
                raise ValueError(f"Clause uses undeclared variable {name!r}")

            # x is false at 0; ~x is false at 1.
            value_that_falsifies_literal = 1 if is_negated else 0

            if (
                name in falsifying_values
                and falsifying_values[name] != value_that_falsifies_literal
            ):
                tautology = True
            else:
                falsifying_values[name] = value_that_falsifies_literal

        if tautology:
            continue

        scope = tuple(
            sorted(variable_to_id[name] for name in falsifying_values)
        )
        code = 0

        for position, variable_id in enumerate(scope):
            name = variables[variable_id]
            code |= falsifying_values[name] << position

        mark_bad(scope, code)

    # Propagate illegal labelings until the queue is empty.
    while queue:
        scope, code = queue.popleft()
        size = len(scope)

        # Step 2A: extend an illegal labeling to every larger scope.
        if size < k:
            scope_set = set(scope)

            for variable_id in range(n):
                if variable_id in scope_set:
                    continue

                position = 0
                while position < size and scope[position] < variable_id:
                    position += 1

                extended_scope = (
                    scope[:position] + (variable_id,) + scope[position:]
                )

                low_mask = (1 << position) - 1
                low_bits = code & low_mask
                high_bits = code >> position

                for label in (0, 1):
                    extended_code = (
                        low_bits
                        | (label << position)
                        | (high_bits << (position + 1))
                    )
                    mark_bad(extended_scope, extended_code)

        # Step 2B: remove support from each immediate sub-scope.
        if size > 1:
            for position in range(size):
                child_scope = scope[:position] + scope[position + 1 :]

                low_mask = (1 << position) - 1
                low_bits = code & low_mask
                high_bits = code >> (position + 1)
                child_code = low_bits | (high_bits << position)

                support_counts = counters[scope][position]
                support_counts[child_code] -= 1

                if support_counts[child_code] == 0:
                    mark_bad(child_scope, child_code)

    return KSResult(
        variables=variables,
        k=k,
        _bad=bad,
        _variable_to_id=variable_to_id,
        _empty_clause=empty_clause,
    )


def ks5(
    variables: Sequence[str],
    clauses: Iterable[Sequence[str]],
) -> KSResult:
    """
    Public KS(5) entry point for formulas whose input clauses have exactly
    three literals each.
    """
    materialized_clauses = []

    for clause in clauses:
        if isinstance(clause, (str, bytes)):
            raise ValueError("A clause must be a sequence of three literals.")

        clause = tuple(clause)
        if len(clause) != 3:
            raise ValueError(
                f"Every input clause must have exactly three literals; "
                f"got {clause!r}"
            )
        materialized_clauses.append(clause)

    return _run_ks5(variables, materialized_clauses)


@dataclass(frozen=True)
class Formula:
    """A 3-CNF formula with exactly three literals in every input clause."""

    variables: tuple[str, ...]
    clauses: tuple[tuple[str, ...], ...]

    def __post_init__(self) -> None:
        variables = tuple(self.variables)

        if len(set(variables)) != len(variables):
            raise ValueError("Variable names must be unique.")
        if any(not isinstance(name, str) or not name for name in variables):
            raise ValueError("Variable names must be non-empty strings.")

        checked_clauses = []
        for raw_clause in self.clauses:
            if isinstance(raw_clause, (str, bytes)):
                raise ValueError("A clause must be a sequence of literals.")

            clause = tuple(raw_clause)
            if len(clause) != 3:
                raise ValueError(
                    f"Every input clause must have exactly three literals; "
                    f"got {clause!r}"
                )

            for literal in clause:
                name, _ = _parse_literal(literal)
                if name not in variables:
                    raise ValueError(f"Clause uses undeclared variable {name!r}")

            checked_clauses.append(clause)

        object.__setattr__(self, "variables", variables)
        object.__setattr__(self, "clauses", tuple(checked_clauses))

    def has_empty_relation_vars(
        self,
        scope: Sequence[str],
        assignment: Sequence[int],
    ) -> bool:
        """
        Fix variables to the supplied values, simplify the formula, rerun
        KS(5), and return whether the resulting KS relations are empty.

        `scope` and `assignment` must correspond position by position.
        """
        scope = tuple(scope)
        assignment = tuple(assignment)

        if len(scope) != len(assignment):
            raise ValueError("scope and assignment must have the same length.")
        if len(set(scope)) != len(scope):
            raise ValueError("scope cannot contain a variable more than once.")

        fixed: dict[str, int] = {}
        for name, value in zip(scope, assignment):
            if name not in self.variables:
                raise ValueError(f"Unknown variable: {name!r}")
            if value not in (0, 1):
                raise ValueError(f"Binary labels must be 0 or 1; got {value!r}")
            fixed[name] = int(value)

        remaining_variables = tuple(
            name for name in self.variables if name not in fixed
        )
        residual_clauses = []

        for clause in self.clauses:
            residual = []
            clause_satisfied = False

            for literal in clause:
                name, is_negated = _parse_literal(literal)

                if name not in fixed:
                    residual.append(literal)
                    continue

                value = fixed[name]
                literal_is_true = (value == 0) if is_negated else (value == 1)

                if literal_is_true:
                    clause_satisfied = True
                    break
                # Otherwise this assigned literal is false and is removed.

            if not clause_satisfied:
                # This may be empty: an empty clause is a contradiction.
                residual_clauses.append(tuple(residual))

        result = _run_ks5(remaining_variables, residual_clauses)
        return result.has_empty_relation


def checker(formula: Formula) -> tuple[int, ...] | str:
    """
    Greedily build one assignment using the assumed empty/nonempty oracle.

    Returns a tuple of values in formula.variables order, or "UNSAT" if
    both values for some variable yield an empty relation.
    """
    if not isinstance(formula, Formula):
        raise TypeError("checker expects a Formula instance.")

    chosen_names: list[str] = []
    chosen_values: list[int] = []

    for variable in formula.variables:
        # Prefer 0. If the restricted formula is classified SAT by the
        # rule, commit to 0 and do not test 1.
        zero_scope = chosen_names + [variable]
        zero_assignment = chosen_values + [0]

        if not formula.has_empty_relation_vars(zero_scope, zero_assignment):
            chosen_names.append(variable)
            chosen_values.append(0)
            continue

        # Only test 1 if the 0-restriction was classified UNSAT.
        one_assignment = chosen_values + [1]

        if not formula.has_empty_relation_vars(zero_scope, one_assignment):
            chosen_names.append(variable)
            chosen_values.append(1)
            continue

        return "UNSAT"

    return tuple(chosen_values)

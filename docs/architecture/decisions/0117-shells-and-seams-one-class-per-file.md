# 0117 — Shells and seams: one class per file, every behaving class behind its interface

**Status:** accepted · **Date:** 2026-12-20

**Canon:** sub-doctrine 9.b (amended). It is law from the operator's ratifying merge of the change that carries it (ADR-0020).

**Amends:** ADR-0016. The clauses removed are *"This is the rule for new and changed code from this date"*, *"it is explicitly not a precondition for anything else"*, *"The workspace tenants inherit it as they are touched, not on arrival"*, and the matching last sentence of 9.b, *"converges module by module … it is not taken."* The reasons ADR-0016 gives for the rule stand.

## Context

ADR-0016 fixed the target shape and deliberately refused to retrofit the tree: a sweeping rewrite whose tests all still pass "is the shape of change that hides a regression". It also promised "a structural check that every class module has a matching interface module". That check was never written, so the rule was asserted by docstring: 29 sites say *"(ADR-0016 exempts it)"*, though ADR-0016 contains no such exemption.

Measured on `b64830802`, by an AST walk over every `src` file: 1,002 behavioural classes, 916 of which do not subclass an `*Interface` explicitly; 600 files holding more than one class; 1,962 module-level functions in 455 files; 108 non-empty `__init__.py`; 287 single-class files whose name differs from the class.

The regression worry is answered by what did not exist in 2026-09: a gate that reads the shape directly (ADR-0118), the 100% branch floors on every layer (ADR-0116), and a mechanical move that carries no logic change (this ADR's one-time migration).

## Decision

1. **One top-level class per file; the file is the class's name in `snake_case`.** `GithubService` lives in `github_service.py`. A module holds no other class, and no constant or helper that is not that class's.
2. **A shell is the only class that needs no interface.** A shell lives in `models/` or `contracts/` (ADR-0118) and carries no behaviour: only fields, dunder methods, `@property` views of its own fields, and `from_*` / `to_*` (de)serialisers. Dataclasses, `NamedTuple`s, `TypedDict`s, enums, exceptions and wire schemas are shells. A shell that grows behaviour has stopped being one: its behaviour moves to a class in `services/` with an interface, and what is left is a shell.
3a. **A value is a shell whatever it carries.** An enumeration, `NamedTuple` or `TypedDict` is a value: its predicates, parsers and hooks are part of the value it names, and its metaclass cannot take a `Protocol` base. Validators (`field_validator` and kin) are field behaviour, not behaviour.
3b. **A port may stand without a class beside it.** An interface whose implementation lives in an outer layer is the dependency inversion the layers exist for: the inner layer declares the port, the outer one supplies it, and the consumer depends on the port. The gate admits an interface with no sibling class when something outside `interfaces/` imports or subclasses it; an interface nothing uses is deleted. A private class (`_NullLogger`) keeps its interface under the public stem (`null_logger_interface.py`).
3. **Every other class explicitly subclasses its interface.** `…/services/github_service.py` defines `class GithubService(GithubServiceInterface)`, and `GithubServiceInterface` is the one `Protocol` in `…/services/interfaces/github_service_interface.py`. Structural satisfaction is not enough: the base is declared, so the checker and a reader both see the seam. `runtime_checkable` is the default.
4. **Interfaces declare; they never consume** (unchanged from ADR-0016). An interface module imports the standard library, other interfaces, and, under `TYPE_CHECKING` only, shells.
5. **No module-level function exists.** Code lives in classes; a pure helper is a method on the class that uses it, and a free-standing one is a named service with an interface. The only residue the language requires — a console-script target and `python -m` — is a class method (`pkg.Class.main`) or a one-statement `__main__.py` that calls one.
6. **Every `__init__.py` is empty.** No re-export façade, no `__all__`, no code. `application/ports.py` and its like are deleted; importers name the module that defines the class.
7. **The exemption docstrings go.** A class is either a shell by the definition above or it has an interface; "exempted by ADR-0016" is not a category.
8. **`domain/` gets no exemption and keeps its purity.** `rotation.select()` becomes a method on a stateless class; `tests/domain/test_domain_purity.py` is unchanged.

## Consequences

- The migration is a one-time act in the same change that moves the tree (ADR-0115): inner layers first, each layer green on the shape gate and its floor before the next begins. It is reviewed as move commits (rename only, checked by `git diff -M`) and conversion commits (one layer and context each).
- Tests substitute at the seam, as ADR-0016 argues; any test that patches an import path is rewritten to pass a double.
- The per-module tests of the form `test_every_class_honours_the_interface_declared_beside_it` are replaced by the one gate.

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Mapping
from contextlib import contextmanager
from typing import ClassVar


class BaseStyle(ABC):
    """A base class for style declarations.

    Exposes a dict-like interface. Designed for subclasses to be decorated
    with @dataclass(kw_only=True, repr=False).

    Most IDEs should see the dataclass decorator and provide autocompletion / type hints
    for parameters to the constructor.
    """

    # Only "real" properties
    _BASE_PROPERTIES: ClassVar[defaultdict] = defaultdict(set)
    # Includes aliases and shorthands
    _BASE_ALL_PROPERTIES: ClassVar[defaultdict] = defaultdict(set)

    def __init_subclass__(cls):
        # Give the subclass a direct reference to its properties.
        cls._PROPERTIES = cls._BASE_PROPERTIES[cls]
        cls._ALL_PROPERTIES = cls._BASE_ALL_PROPERTIES[cls]

    @property
    def _applicator(self):
        return getattr(self, "_assigned_applicator", None)

    @_applicator.setter
    def _applicator(self, value):
        self._assigned_applicator = value

        if value is not None:
            try:
                self.apply()
            except Exception as exc:
                raise RuntimeError(
                    "Failed to apply style when assigning applicator, or when "
                    "assigning a new style once applicator is present. Node should "
                    "be sufficiently initialized to apply its style before it is "
                    "assigned an applicator."
                ) from exc

    def copy(self):
        """Create a duplicate of this style declaration."""
        dup = self.__class__()
        dup.update(**self)
        return dup

    ######################################################################
    # Interface that style declarations must define
    ######################################################################

    @abstractmethod
    def _apply(self, names: set):
        """Apply the properties whose names are supplied."""

    @abstractmethod
    def layout(self, viewport):
        """Lay out this style's node in the supplied viewport."""

    ######################################################################
    # Support for batching calls to apply()
    ######################################################################

    def __post_init__(self):
        # Because batch_apply is a no-op with no applicator, it's fine that these aren't
        # set during the dataclass-generated __init__ — even when directional/composite
        # properties (which call batch_apply) are set.
        self._batched_mode = False
        self._batched_names = set()

    def apply(self, name: str | None = None) -> None:
        if not self._applicator:
            return

        if self._batched_mode:
            if name is not None:
                self._batched_names.add(name)
        else:
            self._apply({name} if name is not None else self._PROPERTIES)

    @contextmanager
    def batch_apply(self):
        """Aggregate calls to apply() into one single call to _apply().

        No-op if no applicator is present, or if already in batched mode.
        """
        # Short-circuit out if no applicator is set. This avoids trying to access the
        # nonexistent _batched_mode during __init__.
        if batch_entered := self._applicator and not self._batched_mode:
            self._batched_mode = True

        try:
            yield
        finally:
            if batch_entered:
                self._batched_mode = False

                if self._batched_names:
                    self._apply(self._batched_names)
                    self._batched_names.clear()

    ######################################################################
    # Provide a dict-like interface
    ######################################################################

    def update(self, **properties):
        """Set multiple styles on the style definition."""
        # Some aliases may be valid only in the presence of other property values, or
        # depend on other values to determine what to alias to. This update might be
        # setting those prerequisite properties. So we need to defer setting any
        # conditional aliases until last.
        deferred_aliases = {}

        with self.batch_apply():
            for name, value in properties.items():
                name = name.replace("-", "_")
                if name not in self._ALL_PROPERTIES:
                    raise NameError(f"Unknown property '{name}'")

                prop = getattr(type(self), name)
                if isinstance(getattr(prop, "source", None), dict):
                    deferred_aliases[name] = value
                else:
                    self[name] = value

            for name, value in deferred_aliases.items():
                self[name] = value

    def __getitem__(self, name):
        name = name.replace("-", "_")
        if name not in self._ALL_PROPERTIES:
            raise KeyError(name)
        return getattr(self, name)

    def __setitem__(self, name, value):
        name = name.replace("-", "_")
        if name not in self._ALL_PROPERTIES:
            raise KeyError(name)
        setattr(self, name, value)

    def __delitem__(self, name):
        name = name.replace("-", "_")
        if name not in self._ALL_PROPERTIES:
            raise KeyError(name)
        delattr(self, name)

    def keys(self):
        return {*self}

    def items(self):
        return [(name, self[name]) for name in self]

    def __len__(self):
        return sum(1 for _ in self)

    def __contains__(self, name):
        name = name.replace("-", "_")
        return name in self._ALL_PROPERTIES and (
            getattr(self.__class__, name).is_set_on(self)
        )

    def __iter__(self):
        yield from (name for name in self._PROPERTIES if name in self)

    def __or__(self, other):
        if not (type(self) is type(other) or isinstance(other, Mapping)):
            return NotImplemented

        result = self.copy()
        result.update(**other)
        return result

    def __ior__(self, other):
        if not (type(self) is type(other) or isinstance(other, Mapping)):
            return NotImplemented

        self.update(**other)
        return self

    ######################################################################
    # Get the rendered form of the style declaration
    ######################################################################

    def __str__(self):
        return "; ".join(
            f"{name.replace('_', '-')}: {value}" for name, value in sorted(self.items())
        )

    def __repr__(self):
        properties = ", ".join(
            f"{name}={value!r}" for name, value in sorted(self.items())
        )
        return f"{type(self).__name__}({properties})"

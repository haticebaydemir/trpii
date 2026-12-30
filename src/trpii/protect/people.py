"""Decide whether two mentions are the same person: "Ahmet Yılmaz", "Ahmet", "AHMET YILMAZ".

Only the names are compared. A short form is linked when exactly one known person fits; with
two candidates ("Ahmet Yılmaz" and "Ahmet Kaya") it stays separate. Two people who share a
first name can still be linked by mistake when only one full name is known. That may mislead
the LLM, but never changes what is restored: every written form has its own placeholder.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from trpii.normalize.fold import fold


def relation(name: str, full: str) -> str | None:
    """How ``name`` relates to ``full``: "" same name, "AD", "SOYAD" or None (no relation)."""
    a, b = fold(name).split(), fold(full).split()
    if a == b:
        return ""
    if len(a) >= len(b) or not a:
        return None
    given = iter(b[:-1])
    if all(part in given for part in a):  # in order, gaps allowed: "Ayşe Kaya" -> no, "Nur" -> yes
        return "AD"
    return "SOYAD" if a == b[-1:] else None


@dataclass
class Person:
    number: int
    full: str  # the longest form seen so far
    forms: set[str] = field(default_factory=set)

    @property
    def single(self) -> bool:
        return len(self.full.split()) == 1

    def derive(self, form: str) -> str | None:
        """A form the text never used but the LLM may ask for.

        Of somebody known by one name ("Fikret") every form is that name.
        """
        parts = self.full.split()
        if form == "TAM" or (self.single and form in ("AD", "SOYAD")):
            return self.full
        return {"AD": " ".join(parts[:-1]), "SOYAD": parts[-1]}.get(form)


class People:
    """The people of one conversation."""

    def __init__(self) -> None:
        self._people: dict[int, Person] = {}

    def get(self, number: int) -> Person | None:
        return self._people.get(number)

    def add(self, number: int, name: str) -> None:
        self._people[number] = Person(number, name, {""})

    def link(self, name: str) -> tuple[int, str] | None:
        """The person this name belongs to and a free form for it, or None for a new person."""
        same = [p for p in self._people.values() if relation(name, p.full) == ""]
        shorter = [(p, r) for p in self._people.values() if (r := relation(name, p.full))]
        longer = [p for p in self._people.values() if relation(p.full, name)]
        if len(same) == 1:
            person, form = same[0], "V2"
        elif not same and len(shorter) == 1 and not longer:
            person, form = shorter[0]
        elif not same and len(longer) == 1 and not shorter:
            person, form = longer[0], "TAM"
            person.full = name
        else:
            return None
        n = 2
        while form in person.forms:
            form, n = f"V{n}", n + 1
        person.forms.add(form)
        return person.number, form

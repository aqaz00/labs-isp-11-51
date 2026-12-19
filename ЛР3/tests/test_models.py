"""Тесты модели Event (models.py)."""
from datetime import date

import pytest

from models import Event


class TestToDictFromDict:
    def test_to_dict(self):
        e = Event(date(2026, 11, 24), "Защита", "Принести PR")
        assert e.to_dict() == {"date": "2026-11-24", "title": "Защита", "note": "Принести PR"}

    def test_roundtrip(self):
        e = Event(date(2026, 12, 5), "Зачёт", "")
        assert Event.from_dict(e.to_dict()) == e

    def test_note_is_optional(self):
        e = Event.from_dict({"date": "2026-11-24", "title": "Без заметки"})
        assert e.note == ""

    def test_title_is_stripped(self):
        e = Event.from_dict({"date": "2026-11-24", "title": "  Лекция  "})
        assert e.title == "Лекция"


class TestFromDictErrors:
    @pytest.mark.parametrize("bad", [None, 5, "строка", [1, 2]])
    def test_not_an_object(self, bad):
        with pytest.raises(ValueError, match="не является объектом"):
            Event.from_dict(bad)

    def test_missing_date(self):
        with pytest.raises(ValueError, match="нет поля"):
            Event.from_dict({"title": "Без даты"})

    def test_missing_title(self):
        with pytest.raises(ValueError, match="нет поля"):
            Event.from_dict({"date": "2026-11-24"})

    @pytest.mark.parametrize("bad_date", ["", "abc", "2026-13-45", "24.11.2026", "2027-02-29"])
    def test_invalid_date(self, bad_date):
        with pytest.raises(ValueError, match="неверная дата"):
            Event.from_dict({"date": bad_date, "title": "Событие"})

    @pytest.mark.parametrize("title", ["", "   "])
    def test_empty_title(self, title):
        with pytest.raises(ValueError, match="пустое название"):
            Event.from_dict({"date": "2026-11-24", "title": title})

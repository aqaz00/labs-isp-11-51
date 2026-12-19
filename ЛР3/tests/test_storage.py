"""Тесты чтения и записи JSON (storage.py). Только временные файлы pytest
(tmp_path, удаляются автоматически) и моки; реальный data/events.json не трогаем."""
from datetime import date
from types import SimpleNamespace

import pytest

import storage
from models import Event


@pytest.fixture
def path(tmp_path):
    return tmp_path / "events.json"


def boom(*args, **kwargs):
    raise OSError("диск недоступен")


class TestLoad:
    def test_missing_file(self, path):
        assert storage.load_events(path) == ([], [])

    @pytest.mark.parametrize("content", ["", "   \n  "])
    def test_empty_file(self, path, content):
        path.write_text(content, encoding="utf-8")
        assert storage.load_events(path) == ([], [])

    def test_loads_and_sorts_by_date(self, path):
        path.write_text(
            '[{"date": "2026-12-05", "title": "Б"}, {"date": "2026-11-01", "title": "А"}]',
            encoding="utf-8",
        )
        events, warnings = storage.load_events(path)
        assert [e.title for e in events] == ["А", "Б"]
        assert warnings == []

    def test_bad_records_are_skipped_with_numbers(self, path):
        path.write_text(
            '[{"date": "2026-11-01", "title": "Ок"}, {"date": "abc", "title": "X"}, 5]',
            encoding="utf-8",
        )
        events, warnings = storage.load_events(path)
        assert [e.title for e in events] == ["Ок"]
        assert len(warnings) == 2
        assert "№2" in warnings[0] and "№3" in warnings[1]

    def test_broken_json_is_backed_up(self, path):
        path.write_text("{не json", encoding="utf-8")
        events, warnings = storage.load_events(path)
        assert events == []
        assert "events.bak" in warnings[0]
        assert not path.exists()
        assert path.with_suffix(".bak").read_text(encoding="utf-8") == "{не json"

    def test_not_a_list_is_treated_as_broken(self, path):
        path.write_text('{"date": "2026-11-01"}', encoding="utf-8")
        events, warnings = storage.load_events(path)
        assert events == []
        assert "повреждён" in warnings[0]

    def test_broken_json_when_backup_fails(self, path, monkeypatch):
        path.write_text("{не json", encoding="utf-8")
        monkeypatch.setattr(storage, "os", SimpleNamespace(replace=boom))
        events, warnings = storage.load_events(path)
        assert events == []
        assert "повреждён" in warnings[0]
        assert "копия сохранена" not in warnings[0]

    def test_unreadable_encoding(self, path):
        path.write_bytes(b"\xff\xfe\x00\x80")
        events, warnings = storage.load_events(path)
        assert events == []
        assert "не удалось прочитать" in warnings[0]


class TestSave:
    def test_roundtrip(self, path):
        original = [Event(date(2026, 11, 24), "Защита", "PR"), Event(date(2026, 12, 5), "Зачёт")]
        storage.save_events(path, original)
        loaded, warnings = storage.load_events(path)
        assert loaded == original
        assert warnings == []

    def test_cyrillic_is_readable_in_file(self, path):
        storage.save_events(path, [Event(date(2026, 11, 24), "Защита")])
        assert "Защита" in path.read_text(encoding="utf-8")

    def test_creates_missing_folder(self, tmp_path):
        target = tmp_path / "новая" / "папка" / "events.json"
        storage.save_events(target, [])
        assert target.exists()

    def test_no_tmp_file_left(self, path):
        storage.save_events(path, [Event(date(2026, 11, 24), "Событие")])
        assert not path.with_suffix(".tmp").exists()

    def test_save_empty_list(self, path):
        storage.save_events(path, [])
        assert storage.load_events(path) == ([], [])

    def test_failed_replace_keeps_old_data(self, path, monkeypatch):
        old = [Event(date(2026, 11, 24), "Старое")]
        storage.save_events(path, old)
        monkeypatch.setattr(storage, "os", SimpleNamespace(replace=boom))
        with pytest.raises(OSError):
            storage.save_events(path, [Event(date(2026, 12, 1), "Новое")])
        monkeypatch.undo()
        assert storage.load_events(path)[0] == old

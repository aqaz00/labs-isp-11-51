"""Тесты вспомогательных функций и команд консольного интерфейса (ui.py).
Ввод подменяется моком input, вывод перехватывается capsys, файлы лежат в tmp_path:
настоящая консоль и реальные данные не используются."""
from datetime import date

import pytest

import storage
import ui
from models import Event

PAST = date(2000, 1, 1)
FUTURE = date(2999, 1, 1)


def feed(monkeypatch, *answers):
    """Подставляет заготовленные ответы вместо input()."""
    items = iter(answers)

    def fake_input(prompt=""):
        value = next(items)
        if isinstance(value, BaseException):
            raise value
        return value

    monkeypatch.setattr("builtins.input", fake_input)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "events.json"


# ---------- разбор и форматирование ----------

class TestParseDate:
    @pytest.mark.parametrize("text", ["24.11.2026", "2026-11-24", "  24.11.2026  "])
    def test_valid_formats(self, text):
        assert ui.parse_date(text) == date(2026, 11, 24)

    @pytest.mark.parametrize("text", ["", "abc", "32.13.2026", "2026/11/24", "29.02.2027"])
    def test_invalid(self, text):
        with pytest.raises(ValueError):
            ui.parse_date(text)


class TestFormatDay:
    @pytest.mark.parametrize(
        "day, expected",
        [
            (date(2026, 11, 23), "23.11.2026 (пн)"),
            (date(2026, 11, 24), "24.11.2026 (вт)"),
            (date(2026, 11, 29), "29.11.2026 (вс)"),
        ],
    )
    def test_weekdays(self, day, expected):
        assert ui.format_day(day) == expected


# ---------- ввод с проверкой ----------

class TestAskText:
    def test_retries_on_empty(self, monkeypatch, capsys):
        feed(monkeypatch, "", "   ", "Текст")
        assert ui.ask_text("? ") == "Текст"
        assert capsys.readouterr().out.count("не должна быть пустой") == 2

    def test_allow_empty(self, monkeypatch):
        feed(monkeypatch, "")
        assert ui.ask_text("? ", allow_empty=True) == ""


class TestAskInt:
    def test_valid(self, monkeypatch):
        feed(monkeypatch, "5")
        assert ui.ask_int("? ", 0, 10) == 5

    @pytest.mark.parametrize("answer", ["0", "10"])
    def test_bounds_are_accepted(self, monkeypatch, answer):
        feed(monkeypatch, answer)
        assert ui.ask_int("? ", 0, 10) == int(answer)

    def test_default_on_empty(self, monkeypatch):
        feed(monkeypatch, "")
        assert ui.ask_int("? ", 0, 10, default=7) == 7

    def test_retries_on_text_and_out_of_range(self, monkeypatch, capsys):
        feed(monkeypatch, "abc", "-5", "400", "3")
        assert ui.ask_int("? ", 0, 10) == 3
        out = capsys.readouterr().out
        assert "целое число" in out and "от 0 до 10" in out

    def test_empty_without_default_retries(self, monkeypatch):
        feed(monkeypatch, "", "2")
        assert ui.ask_int("? ", 0, 10) == 2


class TestAskDate:
    def test_valid(self, monkeypatch):
        feed(monkeypatch, "24.11.2026")
        assert ui.ask_date("? ") == date(2026, 11, 24)

    def test_default_on_empty(self, monkeypatch):
        feed(monkeypatch, "")
        assert ui.ask_date("? ", default=FUTURE) == FUTURE

    def test_retries_on_invalid(self, monkeypatch, capsys):
        feed(monkeypatch, "32.13.2026", "abc", "2026-11-24")
        assert ui.ask_date("? ") == date(2026, 11, 24)
        assert capsys.readouterr().out.count("ДД.ММ.ГГГГ") == 2


# ---------- вывод ----------

class TestOutput:
    def test_print_table_empty(self, capsys):
        ui.print_table([])
        assert "Событий нет" in capsys.readouterr().out

    def test_print_table_rows_use_global_numbers(self, capsys):
        ui.print_table([(2, Event(date(2026, 11, 24), "Защита", "PR"))])
        out = capsys.readouterr().out
        assert "  3  24.11.2026 (вт)" in out and "Защита" in out and "PR" in out

    def test_show_all_empty(self, capsys):
        ui.show_all([])
        assert "Календарь пуст" in capsys.readouterr().out

    def test_show_all_marks_only_past(self, capsys):
        ui.show_all([Event(PAST, "Старое"), Event(FUTURE, "Будущее", "заметка")])
        lines = capsys.readouterr().out.splitlines()
        assert "[прошло]" in lines[0]
        assert "[прошло]" not in "".join(lines[2:])
        assert any("Будущее — заметка" in line for line in lines)


class TestSave:
    def test_success(self, path):
        assert ui.save([Event(FUTURE, "Событие")], path) is True
        assert path.exists()

    def test_failure_reports_error(self, path, monkeypatch, capsys):
        def fail(*args, **kwargs):
            raise OSError("нет прав")

        monkeypatch.setattr(ui.storage, "save_events", fail)
        assert ui.save([], path) is False
        assert "не удалось записать" in capsys.readouterr().out


# ---------- команды меню ----------

class TestCommands:
    def test_add_command_saves_to_file(self, path, monkeypatch, capsys):
        events = []
        feed(monkeypatch, "25.11.2026", "Встреча", "")
        ui.add_command(events, path)
        assert [e.title for e in events] == ["Встреча"]
        assert storage.load_events(path)[0][0].title == "Встреча"
        assert "добавлено и сохранено" in capsys.readouterr().out

    def test_add_command_when_save_fails(self, path, monkeypatch, capsys):
        events = []
        monkeypatch.setattr(ui.storage, "save_events", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
        feed(monkeypatch, "25.11.2026", "Встреча", "")
        ui.add_command(events, path)
        assert len(events) == 1
        assert "в файл не записано" in capsys.readouterr().out

    def test_on_date_command(self, monkeypatch, capsys):
        feed(monkeypatch, "01.01.2999")
        ui.on_date_command([Event(FUTURE, "Событие дня")])
        assert "Событие дня" in capsys.readouterr().out

    def test_upcoming_command_default_is_week(self, monkeypatch, capsys):
        feed(monkeypatch, "")
        ui.upcoming_command([Event(FUTURE, "Далеко"), Event(date.today(), "Сегодня")])
        out = capsys.readouterr().out
        assert "Сегодня" in out and "Далеко" not in out

    def test_search_title_command(self, monkeypatch, capsys):
        feed(monkeypatch, "защ")
        ui.search_title_command([Event(FUTURE, "Защита"), Event(FUTURE, "Лекция")])
        out = capsys.readouterr().out
        assert "Защита" in out and "Лекция" not in out

    def test_delete_command_removes_and_saves(self, path, monkeypatch):
        events = [Event(PAST, "Раз"), Event(FUTURE, "Два")]
        feed(monkeypatch, "1", "д")
        ui.delete_command(events, path)
        assert [e.title for e in events] == ["Два"]
        assert [e.title for e in storage.load_events(path)[0]] == ["Два"]

    def test_delete_command_cancel_by_zero(self, path, monkeypatch):
        events = [Event(FUTURE, "Раз")]
        feed(monkeypatch, "0")
        ui.delete_command(events, path)
        assert len(events) == 1

    def test_delete_command_declined(self, path, monkeypatch, capsys):
        events = [Event(FUTURE, "Раз")]
        feed(monkeypatch, "1", "н")
        ui.delete_command(events, path)
        assert len(events) == 1
        assert "отменено" in capsys.readouterr().out

    def test_delete_command_empty_calendar(self, path, capsys):
        ui.delete_command([], path)
        assert "Нет событий для удаления" in capsys.readouterr().out

    def test_remove_past_command(self, path, monkeypatch, capsys):
        events = [Event(PAST, "Старое"), Event(FUTURE, "Новое")]
        feed(monkeypatch, "д")
        ui.remove_past_command(events, path)
        assert [e.title for e in events] == ["Новое"]
        assert "Удалено событий: 1" in capsys.readouterr().out

    def test_remove_past_command_declined(self, path, monkeypatch):
        events = [Event(PAST, "Старое")]
        feed(monkeypatch, "нет")
        ui.remove_past_command(events, path)
        assert len(events) == 1

    def test_remove_past_command_nothing_to_remove(self, path, capsys):
        ui.remove_past_command([Event(FUTURE, "Новое")], path)
        assert "Прошедших событий нет" in capsys.readouterr().out


# ---------- главный цикл ----------

class TestRun:
    def test_add_and_exit_saves_file(self, path, monkeypatch, capsys):
        feed(monkeypatch, "2", "01.01.2999", "Тест", "", "0")
        ui.run(path)
        assert [e.title for e in storage.load_events(path)[0]] == ["Тест"]
        assert "До свидания" in capsys.readouterr().out

    def test_unknown_menu_item(self, path, monkeypatch, capsys):
        feed(monkeypatch, "9", "0")
        ui.run(path)
        assert "нет такого пункта меню" in capsys.readouterr().out

    @pytest.mark.parametrize("interrupt", [EOFError(), KeyboardInterrupt()])
    def test_ctrl_c_and_ctrl_d_exit_gracefully(self, path, monkeypatch, capsys, interrupt):
        feed(monkeypatch, "1", interrupt)
        ui.run(path)
        assert "До свидания" in capsys.readouterr().out

    def test_loads_existing_data_and_shows_warnings(self, path, monkeypatch, capsys):
        path.write_text('[{"date": "2999-01-01", "title": "Ок"}, {"date": "abc", "title": "X"}]', encoding="utf-8")
        feed(monkeypatch, "1", "0")
        ui.run(path)
        out = capsys.readouterr().out
        assert "Загружено событий: 1" in out
        assert "запись №2 пропущена" in out

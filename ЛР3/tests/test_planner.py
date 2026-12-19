"""Тесты бизнес-логики коллекции событий (planner.py)."""
from datetime import date

import pytest

import planner
from models import Event

TODAY = date(2026, 11, 24)


@pytest.fixture
def events():
    return [
        Event(date(2026, 11, 12), "Сдача первой версии курсовой"),
        Event(date(2026, 11, 18), "Лекция по базам данных", "Аудитория 305"),
        Event(date(2026, 11, 24), "Защита лабораторной работы", "Принести ссылку на PR"),
        Event(date(2026, 11, 24), "Консультация по курсовой"),
        Event(date(2026, 12, 5), "Зачёт по программированию"),
    ]


class TestAddEvent:
    def test_add_to_empty_list(self):
        items = []
        planner.add_event(items, Event(TODAY, "Первое"))
        assert [e.title for e in items] == ["Первое"]

    def test_add_keeps_date_order(self, events):
        planner.add_event(events, Event(date(2026, 11, 20), "Встреча"))
        days = [e.day for e in events]
        assert days == sorted(days)
        assert len(events) == 6

    def test_add_same_date_goes_after_existing(self, events):
        planner.add_event(events, Event(TODAY, "Позже всех"))
        same_day = [e.title for e in events if e.day == TODAY]
        assert same_day[-1] == "Позже всех"


class TestDeleteEvent:
    def test_delete_returns_removed_event(self, events):
        removed = planner.delete_event(events, 0)
        assert removed.title == "Сдача первой версии курсовой"
        assert len(events) == 4

    def test_delete_last_element(self, events):
        removed = planner.delete_event(events, len(events) - 1)
        assert removed.title == "Зачёт по программированию"

    @pytest.mark.parametrize("index", [5, 100])
    def test_delete_missing_index_raises(self, events, index):
        with pytest.raises(IndexError):
            planner.delete_event(events, index)
        assert len(events) == 5

    def test_delete_from_empty_raises(self):
        with pytest.raises(IndexError):
            planner.delete_event([], 0)


class TestFind:
    def test_find_on_date_returns_pairs_with_indexes(self, events):
        found = planner.find_on_date(events, TODAY)
        assert [i for i, _ in found] == [2, 3]

    def test_find_on_date_nothing(self, events):
        assert planner.find_on_date(events, date(2030, 1, 1)) == []

    def test_find_by_title_case_insensitive(self, events):
        found = planner.find_by_title(events, "КУРСОВОЙ")
        assert [i for i, _ in found] == [0, 3]

    def test_find_by_title_not_found(self, events):
        assert planner.find_by_title(events, "несуществующее") == []

    def test_find_upcoming_includes_both_bounds(self, events):
        found = planner.find_upcoming(events, TODAY, 11)
        assert [e.day for _, e in found] == [TODAY, TODAY, date(2026, 12, 5)]

    def test_find_upcoming_zero_days_only_today(self, events):
        found = planner.find_upcoming(events, TODAY, 0)
        assert [i for i, _ in found] == [2, 3]

    def test_find_upcoming_excludes_past_and_far_future(self, events):
        found = planner.find_upcoming(events, TODAY, 7)
        assert [i for i, _ in found] == [2, 3]


class TestGroupByDate:
    def test_groups_events_of_same_day(self, events):
        groups = planner.group_by_date(events)
        assert len(groups) == 4
        assert [i for i, _ in groups[TODAY]] == [2, 3]

    def test_keys_keep_order(self, events):
        assert list(planner.group_by_date(events)) == sorted(planner.group_by_date(events))

    def test_empty(self):
        assert planner.group_by_date([]) == {}


class TestPast:
    def test_count_past(self, events):
        assert planner.count_past(events, TODAY) == 2

    def test_today_is_not_past(self, events):
        assert planner.count_past(events, date(2026, 11, 12)) == 0

    def test_remove_past_in_place(self, events):
        same_list = events
        removed = planner.remove_past(events, TODAY)
        assert removed == 2
        assert events is same_list
        assert all(e.day >= TODAY for e in events)

    def test_remove_past_nothing_to_remove(self, events):
        assert planner.remove_past(events, date(2026, 1, 1)) == 0
        assert len(events) == 5

    def test_remove_past_everything(self, events):
        assert planner.remove_past(events, date(2030, 1, 1)) == 5
        assert events == []

    def test_empty_list(self):
        assert planner.count_past([], TODAY) == 0
        assert planner.remove_past([], TODAY) == 0


class TestSingleElement:
    def test_one_event_lifecycle(self):
        items = []
        e = Event(TODAY, "Единственное")
        planner.add_event(items, e)
        assert planner.find_by_title(items, "един") == [(0, e)]
        assert planner.delete_event(items, 0) == e
        assert items == []

"""~huntstatushydra counts each round's solves on the Overview and finds metas by the Meta Template's A4 label."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import gspread
import pytest

from modules.hydra.cog import HydraCog
from modules.hydra.hydra_utils import hunt_status
from modules.hydra.hydra_utils.hunt_status import RoundStatus
from tests.fakes import FakeCategory, FakeChannel, FakeContext, FakeGuild, add_tether
from utils import google_utils, sheet_utils

HEADER_ROWS = [
    ["D", "E", "HUNT URL here"],
    ["F"],
    [
        "Discord Channel ID",
        "Sheet Tab ID",
        "Round",
        "Puzzle Name",
        "Status",
        "Answer",
    ],
]


def puzzle(tab_id, round_name, name, status, channel_id="1"):
    return [channel_id, tab_id, round_name, name, status]


class FakeWorksheet:
    def __init__(self, tab_id, title, rows=None):
        self.id = int(tab_id)
        self.title = title
        self.rows = rows

    def get(self):
        return self.rows


class FakeSpreadsheet:
    """tabs maps a tab title to its A4:B4 cells. The Overview has tab ID 0."""

    title = "Test Hunt"
    url = "https://docs.google.com/spreadsheets/d/key"

    def __init__(self, overview_rows, tabs, overview=True):
        self.tabs = tabs
        self.batch_calls = []
        self._worksheets = [FakeWorksheet(0, "Overview", overview_rows)] * overview
        self._worksheets += [
            FakeWorksheet(tab_id, title) for tab_id, title in enumerate(tabs, start=1)
        ]

    def worksheets(self):
        return self._worksheets

    def values_batch_get(self, ranges):
        self.batch_calls.append(ranges)
        value_ranges = []
        for range_name in ranges:
            title = range_name.rsplit("!", 1)[0].strip("'").replace("''", "'")
            cells = self.tabs[title]
            value_ranges.append({"values": [cells]} if cells else {})
        return {"valueRanges": value_ranges}


class TestRoundStatuses:
    def test_counts_solves_per_round_in_order(self):
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            puzzle("2", "Cube", "B", "In Progress"),
            puzzle("3", "bridge", "C", "backsolved"),
            puzzle("4", "Bridge", "D", "Stuck"),
            puzzle("5", "Cube", "E", "Postsolved"),
        ]
        hunt = hunt_status.round_statuses(rows, {})
        assert hunt.rounds == [
            RoundStatus("Bridge", solved=2, total=3),
            RoundStatus("Cube", solved=1, total=2),
        ]
        assert (hunt.solved, hunt.total, hunt.metas_total) == (3, 5, 0)

    def test_metas_counted_apart_and_round_from_b4(self):
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            # Same round in B4 and the Round column: only a meta
            puzzle("2", "Bridge", "Bridge Meta", "Unstarted"),
            # B4 empty: falls back to the Round column
            puzzle("3", "Cube", "Cube Meta", "Solved"),
        ]
        hunt = hunt_status.round_statuses(rows, {"2": "bridge", "3": ""})
        assert hunt.rounds == [
            RoundStatus("Bridge", solved=1, total=1, metas_total=1),
            RoundStatus("Cube", metas_solved=1, metas_total=1),
        ]
        assert (hunt.solved, hunt.total) == (1, 1)
        assert (hunt.metas_solved, hunt.metas_total) == (1, 2)

    def test_several_metas_in_a_round(self):
        # Two sub-metas and a final meta, all with B4 = Bridge
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            puzzle("2", "Bridge", "B", "Solved"),
            puzzle("3", "Bridge", "Sub-meta 1", "Solved"),
            puzzle("4", "Bridge", "Sub-meta 2", "Stuck"),
            puzzle("5", "Bridge", "Final Meta", "Unstarted"),
        ]
        metas = {"3": "Bridge", "4": "Bridge", "5": "Bridge"}
        [bridge] = hunt_status.round_statuses(rows, metas).rounds
        assert bridge == RoundStatus(
            "Bridge", solved=2, total=2, metas_solved=1, metas_total=3
        )
        assert bridge.meta_mark == "⚠️ 1/3"

    def test_round_metas_feed_a_meta_meta(self):
        # Round metas listed under "Metas", which the meta-meta's B4 names
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            puzzle("2", "Metas", "Bridge Meta", "Solved"),
            puzzle("3", "Cube", "B", "Solved"),
            puzzle("4", "Metas", "Cube Meta", "Unstarted"),
            puzzle("5", "Metas", "Meta-meta", "Unstarted"),
        ]
        metas = {"2": "Bridge", "4": "Cube", "5": "Metas"}
        hunt = hunt_status.round_statuses(rows, metas)
        assert hunt.rounds == [
            RoundStatus("Bridge", solved=1, total=1, metas_solved=1, metas_total=1),
            RoundStatus("Metas", solved=1, total=2, metas_total=1),
            RoundStatus("Cube", solved=1, total=1, metas_total=1),
        ]
        assert [r.meta_mark for r in hunt.rounds] == ["✅", "❌", "⚠️"]
        # Each puzzle and each meta counts once hunt-wide
        assert (hunt.solved, hunt.total) == (2, 2)
        assert (hunt.metas_solved, hunt.metas_total) == (1, 3)

    def test_meta_meta_turns_warning_once_round_metas_are_solved(self):
        rows = [
            *HEADER_ROWS,
            puzzle("2", "Metas", "Bridge Meta", "Solved"),
            puzzle("4", "Metas", "Cube Meta", "Backsolved"),
            puzzle("5", "Metas", "Meta-meta", "In Progress"),
        ]
        metas = {"2": "Bridge", "4": "Cube", "5": "Metas"}
        rounds = {r.name: r for r in hunt_status.round_statuses(rows, metas).rounds}
        assert rounds["Metas"].meta_mark == "⚠️"

    def test_skips_blank_names_and_not_a_puzzle_and_puts_no_round_last(self):
        rows = [
            *HEADER_ROWS,
            puzzle("1", "", "Loose", "Solved"),
            puzzle("2", "Bridge", "", "Solved"),
            puzzle("3", "Bridge", "Event", "not a puzzle"),
            puzzle("4", "Bridge", "A", ""),
            [],
        ]
        assert hunt_status.round_statuses(rows, {}).rounds == [
            RoundStatus("Bridge", solved=0, total=1),
            RoundStatus(hunt_status.NO_ROUND, solved=1, total=1),
        ]

    def test_moved_columns(self):
        # Name in E, status in D
        rows = [
            ["E", "D"],
            ["F"],
            [],
            ["1", "1", "Bridge", "Solved", "A"],
            ["1", "2", "Bridge", "Unstarted", "B"],
        ]
        assert hunt_status.round_statuses(rows, {}).rounds == [
            RoundStatus("Bridge", solved=1, total=2)
        ]

    def test_no_column_letters_raises(self):
        with pytest.raises(gspread.exceptions.IncorrectCellLabel):
            hunt_status.round_statuses([[], [], []], {})


class TestMetaMark:
    @pytest.mark.parametrize(
        ("status", "mark"),
        [
            (RoundStatus("R", solved=3, total=3), "-"),
            (RoundStatus("R", solved=1, total=3, metas_solved=1, metas_total=1), "✅"),
            (RoundStatus("R", solved=3, total=3, metas_total=1), "⚠️"),
            (RoundStatus("R", solved=2, total=3, metas_total=1), "❌"),
            (RoundStatus("R", metas_total=1), "❌"),
            # With several metas the solved count follows
            (
                RoundStatus("R", solved=3, total=3, metas_solved=1, metas_total=2),
                "⚠️ 1/2",
            ),
            (
                RoundStatus("R", solved=1, total=3, metas_solved=2, metas_total=2),
                "✅ 2/2",
            ),
            (RoundStatus("R", solved=1, total=3, metas_total=2), "❌ 0/2"),
        ],
    )
    def test_marks(self, status, mark):
        assert status.meta_mark == mark


class TestCodeBlocks:
    def test_table(self):
        blocks = hunt_status.code_blocks(
            [
                RoundStatus("Bridge", solved=12, total=16, metas_total=1),
                RoundStatus("Fighter", solved=11, total=11, metas_total=1),
                RoundStatus("Cube", solved=8, total=8, metas_solved=1, metas_total=1),
            ]
        )
        assert blocks == [
            "```\n"
            "Round    Progress  Meta solved?\n"
            "Bridge   12/16     ❌\n"
            "Fighter  11/11     ⚠️\n"
            "Cube     8/8       ✅\n"
            "```"
        ]

    def test_long_names_cut(self):
        [block] = hunt_status.code_blocks([RoundStatus("A" * 30)])
        assert "A" * 19 + "…" in block
        assert "A" * 20 not in block

    def test_splits_under_field_limit_with_header_each(self):
        statuses = [RoundStatus(f"Round {i}", total=1) for i in range(100)]
        blocks = hunt_status.code_blocks(statuses)
        assert len(blocks) > 1
        for block in blocks:
            assert len(block) <= hunt_status.FIELD_LIMIT
            assert block.startswith("```\nRound")
            assert block.endswith("\n```")
        rows = [line for block in blocks for line in block.splitlines()]
        names = [line.split("  ")[0] for line in rows if line[6:7].isdigit()]
        assert names == [f"Round {i}" for i in range(100)]


class TestReadHunt:
    def test_finds_metas_by_a4(self):
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            puzzle("2", "Bridge", "Bridge Meta", "Unstarted"),
            puzzle("3", "Cube", "Cube Meta", "Unstarted"),
            puzzle("99", "Cube", "Deleted tab", "Unstarted"),
            puzzle("", "Cube", "No tab", "Unstarted"),
        ]
        sheet = FakeSpreadsheet(
            rows,
            {
                "A": ["Answer?"],
                "Bridge Meta": ["Round Meta is For", " Bridge "],
                "Cube's Meta": ["round meta is for"],
            },
        )
        got_rows, meta_rounds = hunt_status.read_hunt(sheet)
        assert got_rows is rows
        assert meta_rounds == {"2": "Bridge", "3": ""}
        # Tabs not on the Overview, and the Overview, aren't read
        assert sheet.batch_calls == [
            ["'A'!A4:B4", "'Bridge Meta'!A4:B4", "'Cube''s Meta'!A4:B4"]
        ]

    def test_batches_tab_reads(self, monkeypatch):
        monkeypatch.setattr(hunt_status, "BATCH_GET_SIZE", 2)
        tabs = {f"P{i}": [] for i in range(1, 6)}
        rows = [*HEADER_ROWS] + [puzzle(str(i), "R", f"P{i}", "") for i in range(1, 6)]
        sheet = FakeSpreadsheet(rows, tabs)
        hunt_status.read_hunt(sheet)
        assert [len(call) for call in sheet.batch_calls] == [2, 2, 1]

    def test_no_overview(self):
        with pytest.raises(gspread.exceptions.WorksheetNotFound):
            hunt_status.read_hunt(FakeSpreadsheet([], {}, overview=False))


@pytest.fixture
def cog(monkeypatch):
    monkeypatch.setattr(google_utils, "create_gspread_client", MagicMock())
    return HydraCog(MagicMock())


@pytest.fixture
def ctx():
    category = FakeCategory(100, "Hunt")
    return FakeContext(
        FakeGuild(categories=[category]), FakeChannel(201, "puzzle-1", category)
    )


def open_sheets(monkeypatch, sheet):
    opened = []

    def get_sheet(gspread_client, link):
        opened.append(link)
        return sheet

    monkeypatch.setattr(sheet_utils, "get_sheet_from_key_or_link", get_sheet)
    return opened


class TestCommand:
    async def test_tethered_sheet(self, cog, ctx, monkeypatch):
        add_tether(100, "https://tethered")
        rows = [
            *HEADER_ROWS,
            puzzle("1", "Bridge", "A", "Solved"),
            puzzle("2", "Bridge", "Bridge Meta", "Solved"),
            puzzle("3", "Cube", "B", "Unstarted"),
        ]
        sheet = FakeSpreadsheet(
            rows, {"A": [], "Bridge Meta": ["Round Meta is For", "Bridge"], "B": []}
        )
        opened = open_sheets(monkeypatch, sheet)

        await cog.huntstatushydra.callback(cog, ctx)

        assert opened == ["https://tethered"]
        [embed] = ctx.sent_embeds
        overview, summary = embed.fields
        assert "Puzzles solved: 1/2" in overview.value
        assert "Metas solved: 1/1" in overview.value
        assert summary.name == "Summary"
        assert "Bridge  1/1       ✅" in summary.value
        assert "Cube    0/1       -" in summary.value

    async def test_linked_sheet_in_angle_brackets(self, cog, ctx, monkeypatch):
        rows = [*HEADER_ROWS, puzzle("1", "Bridge", "A", "Solved")]
        opened = open_sheets(monkeypatch, FakeSpreadsheet(rows, {"A": []}))

        await cog.huntstatushydra.callback(cog, ctx, "<https://linked>")

        assert opened == ["https://linked"]
        assert "Bridge" in ctx.sent_embeds[0].fields[1].value

    async def test_not_tethered(self, cog, ctx, monkeypatch):
        opened = open_sheets(monkeypatch, None)
        await cog.huntstatushydra.callback(cog, ctx)
        assert opened == []
        assert "not tethered" in ctx.sent_embeds[0].fields[0].value

    async def test_cant_open(self, cog, ctx, monkeypatch):
        open_sheets(monkeypatch, None)
        await cog.huntstatushydra.callback(cog, ctx, "https://nope")
        assert "can't open" in ctx.sent_embeds[0].fields[0].value

    async def test_no_overview(self, cog, ctx, monkeypatch):
        open_sheets(monkeypatch, FakeSpreadsheet([], {}, overview=False))
        await cog.huntstatushydra.callback(cog, ctx, "https://x")
        assert "no Overview tab" in ctx.sent_embeds[0].fields[0].value

    async def test_empty_overview(self, cog, ctx, monkeypatch):
        open_sheets(monkeypatch, FakeSpreadsheet([*HEADER_ROWS], {}))
        await cog.huntstatushydra.callback(cog, ctx, "https://x")
        assert "no puzzles" in ctx.sent_embeds[0].fields[0].value

    async def test_api_error(self, cog, ctx, monkeypatch):
        sheet = FakeSpreadsheet([*HEADER_ROWS], {})
        response = SimpleNamespace(
            json=lambda: {"error": {"code": 403, "status": "PERMISSION_DENIED"}},
            text="",
            status_code=403,
        )

        def worksheets():
            raise gspread.exceptions.APIError(response)

        sheet.worksheets = worksheets
        open_sheets(monkeypatch, sheet)
        await cog.huntstatushydra.callback(cog, ctx, "https://x")
        assert ctx.sent_embeds[0].fields[0].name == "Failed"

"""Helpers for `~huntstatushydra`. Counts the solved puzzles and metas of each round on the Overview."""

from dataclasses import dataclass

import gspread

from utils import sheet_utils, sheets_constants

OVERVIEW_FIRST_PUZZLE_ROW = 4  # row 3 is the header row
NO_ROUND = "(no round)"
NOT_A_PUZZLE = "Not a puzzle"
BATCH_GET_SIZE = 100  # tabs per values:batchGet request, so the request URL stays short
ROUND_NAME_WIDTH = 20
FIELD_LIMIT = 1000  # same as split_embed's field limit, so it doesn't cut a block again


@dataclass
class RoundStatus:
    """Solve counts for one round. solved/total count the round's puzzles that aren't its own metas
    (a meta of another round listed in this one counts here like any puzzle)."""

    name: str
    solved: int = 0
    total: int = 0
    metas_solved: int = 0
    metas_total: int = 0

    @property
    def meta_mark(self) -> str:
        """✅ all metas solved, ⚠️ every other puzzle solved but not every meta, ❌ otherwise, "-" no meta.
        Multiple metas get counted, e.g. "⚠️ 1/2"."""
        if self.metas_total == 0:
            return "-"
        if self.metas_solved == self.metas_total:
            mark = "✅"
        elif self.total > 0 and self.solved == self.total:
            mark = "⚠️"
        else:
            mark = "❌"
        if self.metas_total > 1:
            mark += f" {self.metas_solved}/{self.metas_total}"
        return mark


@dataclass
class HuntStatus:
    """Rounds and hunt-wide counts."""

    rounds: list[RoundStatus]
    solved: int = 0
    total: int = 0
    metas_solved: int = 0
    metas_total: int = 0


def read_hunt(
    spreadsheet: gspread.Spreadsheet,
) -> tuple[list[list[str]], dict[str, str]]:
    """Reads the Overview's rows and finds the meta tabs. Blocking, so run it in a worker thread.

    A tab is a meta if it has the Meta Template's label in A4. Returns (overview_rows, meta_rounds), where
    meta_rounds maps each meta tab's ID to the round in its B4 ("" if empty). Makes 3 requests, plus one
    for each extra BATCH_GET_SIZE puzzle tabs.
    Raises gspread.exceptions.WorksheetNotFound if the sheet has no Overview tab."""
    worksheets = spreadsheet.worksheets()
    titles = {str(worksheet.id): worksheet.title for worksheet in worksheets}
    overview = next((ws for ws in worksheets if ws.title == "Overview"), None)
    if overview is None:
        raise gspread.exceptions.WorksheetNotFound("Overview")
    rows = overview.get()

    # Only look at tabs that are on the Overview, each once
    tab_col = _col_index(sheets_constants.SHEET_TAB_ID_COLUMN)
    tab_ids = []
    for row in rows[OVERVIEW_FIRST_PUZZLE_ROW - 1 :]:
        tab_id = _cell(row, tab_col)
        if tab_id in titles and tab_id not in tab_ids:
            tab_ids.append(tab_id)

    cells = (
        f"{sheets_constants.TAB_META_LABEL_LOCATION}:"
        f"{sheets_constants.TAB_META_ROUND_LOCATION}"
    )
    meta_rounds = {}
    for start in range(0, len(tab_ids), BATCH_GET_SIZE):
        chunk = tab_ids[start : start + BATCH_GET_SIZE]
        ranges = [
            gspread.utils.absolute_range_name(titles[tab_id], cells) for tab_id in chunk
        ]
        response = spreadsheet.values_batch_get(ranges)
        for tab_id, value_range in zip(
            chunk, response.get("valueRanges", []), strict=True
        ):
            values = value_range.get("values") or [[]]
            label = _cell(values[0], 0)
            if label.lower() == sheets_constants.META_LABEL.lower():
                meta_rounds[tab_id] = _cell(values[0], 1)
    return rows, meta_rounds


def round_statuses(rows: list[list[str]], meta_rounds: dict[str, str]) -> HuntStatus:
    """Counts each round's solves, in the order the rounds first appear on the Overview.

    Puzzles go in the round in their Overview Round cell. A meta goes in the round in its tab's B4 as one of that
    round's metas (a round can have several). If its Round cell names a different round, it also counts there as
    a puzzle, e.g. a round meta that feeds a meta-meta whose B4 names that round. If B4 is empty, the meta's round
    is its Round cell.

    Round names match ignoring case. Puzzles with no round go last, under NO_ROUND. Rows with no puzzle name and
    "Not a puzzle" rows are skipped.
    Raises gspread.exceptions.IncorrectCellLabel if Overview A1 or B1 doesn't hold a column letter."""
    name_col = _col_index(
        sheet_utils.get_cell_value(rows, sheets_constants.PUZZLE_NAME_COLUMN_LOCATION)
    )
    status_col = _col_index(
        sheet_utils.get_cell_value(rows, sheets_constants.STATUS_COLUMN_LOCATION)
    )
    round_col = _col_index(sheets_constants.ROUND_COLUMN)
    tab_col = _col_index(sheets_constants.SHEET_TAB_ID_COLUMN)

    rounds: dict[str, RoundStatus] = {}
    hunt = HuntStatus([])

    def get_round(round_name: str) -> RoundStatus:
        key = round_name.casefold()
        if key not in rounds:
            rounds[key] = RoundStatus(round_name or NO_ROUND)
        return rounds[key]

    for row in rows[OVERVIEW_FIRST_PUZZLE_ROW - 1 :]:
        if not _cell(row, name_col):
            continue
        status = sheet_utils.normalize_status(_cell(row, status_col))
        if status == NOT_A_PUZZLE:
            continue
        solved = status in sheets_constants.solve_statuses

        listed_round = _cell(row, round_col)
        tab_id = _cell(row, tab_col)
        if tab_id in meta_rounds:
            meta_round = meta_rounds[tab_id] or listed_round
            round_status = get_round(meta_round)
            round_status.metas_total += 1
            round_status.metas_solved += solved
            hunt.metas_total += 1
            hunt.metas_solved += solved
            # Listed under another round too: a puzzle there
            if not listed_round or listed_round.casefold() == meta_round.casefold():
                continue
        else:
            hunt.total += 1
            hunt.solved += solved

        round_status = get_round(listed_round)
        round_status.total += 1
        round_status.solved += solved

    no_round = rounds.pop("", None)
    hunt.rounds = list(rounds.values()) + ([no_round] if no_round else [])
    return hunt


def code_blocks(statuses: list[RoundStatus]) -> list[str]:
    """The table of rounds as code blocks of at most FIELD_LIMIT characters each, one per embed field.
    Each block repeats the header."""
    width = min(ROUND_NAME_WIDTH, max([len("Round"), *(len(s.name) for s in statuses)]))
    progress = [f"{s.solved}/{s.total}" for s in statuses]
    progress_width = max([len("Progress"), *(len(p) for p in progress)])

    header = f"{'Round':<{width}}  {'Progress':<{progress_width}}  Meta solved?"
    blocks = []
    lines = [header]
    for status, prog in zip(statuses, progress, strict=True):
        name = status.name
        if len(name) > width:
            name = name[: width - 1] + "…"
        line = f"{name:<{width}}  {prog:<{progress_width}}  {status.meta_mark}"
        if len(_block([*lines, line])) > FIELD_LIMIT:
            blocks.append(_block(lines))
            lines = [header]
        lines.append(line)
    blocks.append(_block(lines))
    return blocks


def _block(lines: list[str]) -> str:
    return "```\n" + "\n".join(lines) + "\n```"


def _col_index(col: str) -> int:
    """0-based index of a column letter, e.g. "C" -> 2."""
    _, col_num = gspread.utils.a1_to_rowcol(f"{col.strip()}1")
    return col_num - 1


def _cell(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""

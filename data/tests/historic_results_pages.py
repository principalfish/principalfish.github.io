"""Small copies of the pages of Parliament's results site, for the tests that read them."""

from __future__ import annotations

from importers.results.westminster.fetch_historic_results import BASE_URL, SeatLink

ROWS = [
    ("Francis, Hywel", "Labour", "18,077"),
    ("Waller, Claire", "Liberal Democrats", "4,140"),
    ("Wright, Jim", "Veritas", "768"),
]


def election_page(*seats: SeatLink) -> bytes:
    items = "".join(
        f'<li><a href="{BASE_URL}/elections/{seat.id}">{seat.name}</a></li>'
        for seat in seats
    )
    return f"""<!DOCTYPE html>
<html lang="en"><body>
<nav><a href="{BASE_URL}/general-elections">General elections</a></nav>
<main><h1>2005 General Election</h1>
<a class="parties" href="{BASE_URL}/general-elections/44/parties">Parties</a>
<p><p>There are {len(seats)} elections.</p></p>
<ol class="unnumbered link-list">
	{items}
</ol></main></body></html>""".encode()


def seat_page(
    name: str = "Aberavon",
    rows: list[tuple[str, str, str]] = ROWS,
    turnout: str = "59.4%",
    election: int = 44,
) -> bytes:
    results = "".join(
        f"""<tr>
	<td><a href="{BASE_URL}/candidate-names/1">{candidate}</a></td>
	<td><a href="{BASE_URL}/parties/2">{party}</a></td>
	<td class="number">{votes}</td>
</tr>"""
        for candidate, party, votes in rows
    )
    return f"""{seat_page_without_results(name, turnout, election).decode()}
<h2>Results</h2>
<div class="overflow-auto"><table class="table">
	<thead><tr>
		<td>Candidate</td>
		<td>Party</td>
		<td class="number">Votes</td>
	</tr></thead>
	<tbody>{results}</tbody>
</table></div></main></body></html>""".encode()


def seat_page_without_results(
    name: str = "Aberavon", turnout: str = "59.4%", election: int = 44
) -> bytes:
    return f"""<!DOCTYPE html>
<html lang="en"><body><main><h1>2005 General Election - {name}</h1>
<div class="overflow-auto"><table class="table key-value"><tbody>
	<tr><td>Year</td><td><a href="{BASE_URL}/years/42">2005</a></td></tr>
	<tr>
		<td>General election</td>
		<td><a href="{BASE_URL}/general-elections/{election}">2005 General Election</a></td>
	</tr>
	<tr>
		<td>Constituency</td>
		<td><a href="{BASE_URL}/constituencies/854">{name}</a></td>
	</tr>
	<tr>
		<td>Turnout</td>
		<td>
				{turnout}
		</td>
	</tr>
</tbody></table></div>""".encode()

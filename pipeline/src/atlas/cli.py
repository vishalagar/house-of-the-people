"""Command line entry: `atlas <stage>`. Stages are re-runnable and skip unchanged inputs."""
import json
import logging
from typing import Annotated

import typer

app = typer.Typer(no_args_is_help=True)


@app.command()
def scrape(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable")] = [3, 16],  # noqa: B006
    collection: Annotated[str, typer.Option(help="original, english or hindi")] = "original",
    limit: Annotated[int | None, typer.Option(help="Only the first N sittings per Lok Sabha")] = None,
    metadata_only: Annotated[bool, typer.Option(help="List sittings, fetch no PDFs")] = False,
    refresh_listing: Annotated[bool, typer.Option(help="Re-list sittings from the API")] = False,
    min_free_gb: Annotated[float, typer.Option(help="Stop when the disk has less free")] = 5.0,
    sample: Annotated[
        int | None, typer.Option(help="About N sittings, spread across sessions and dates")
    ] = None,
    hindi_match: Annotated[
        int, typer.Option(help="Also fetch Hindi items for N of the chosen sittings")
    ] = 0,
):
    """Fetch debate PDFs and metadata, 1 request/second, into data/raw with a manifest."""
    from atlas.paths import RAW
    from atlas.scrape.crawl import crawl, crawl_matching
    from atlas.scrape.eparlib import COLLECTIONS
    from atlas.scrape.polite import PoliteClient
    from atlas.scrape.sampling import evenly

    if collection not in COLLECTIONS:
        raise typer.BadParameter(f"collection must be one of {sorted(COLLECTIONS)}")
    if sample is not None and sample < 1:
        raise typer.BadParameter("--sample must be at least 1")
    if any(n < 1 or n > 18 for n in lok_sabha):
        raise typer.BadParameter("Lok Sabha numbers run from 1 to 18")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = PoliteClient()
    try:
        for n in lok_sabha:
            stats, chosen = crawl(
                client, RAW, n, collection, limit, metadata_only, refresh_listing, min_free_gb,
                sample,
            )
            _report(f"LS{n} {collection}", stats, len(chosen))
            if hindi_match and not metadata_only and collection != "hindi":
                hindi = crawl_matching(client, RAW, n, evenly(chosen, hindi_match), "hindi",
                                       min_free_gb)
                _report(f"LS{n} hindi", hindi, hindi.sittings)
    finally:
        client.close()


def _report(label: str, stats, chosen: int) -> None:
    typer.echo(
        f"{label}: {stats.sittings} sittings listed, {chosen} chosen, fetched {stats.fetched} "
        f"files ({stats.bytes / 1e6:.1f} MB), skipped {stats.skipped}, failed {stats.failed}"
    )


@app.command()
def stream(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable; in order")] = [18, 17, 16, 15, 14, 13],  # noqa: B006
    collection: Annotated[list[str], typer.Option(help="original and/or hindi; in order")] = ["original", "hindi"],  # noqa: B006
    from_date: Annotated[str, typer.Option(help="Only sittings on or after this date")] = "2000-01-01",
    cap_gb: Annotated[float, typer.Option(help="Stop before data/ grows past this")] = 15.6,
    min_free_gb: Annotated[float, typer.Option(help="Stop before free disk falls below this")] = 2.0,
    workers: Annotated[int, typer.Option(help="Parallel downloads, 1 or 2")] = 2,
    sample: Annotated[int | None, typer.Option(help="Per Lok Sabha: about this many sittings, spread by year")] = None,
):
    """Download, extract and delete each PDF in turn (whole Lok Sabhas within a disk budget)."""
    from atlas.extract.legacy_hindi import ExternalConverter
    from atlas.paths import INTERIM, RAW
    from atlas.scrape.polite import PoliteClient
    from atlas.scrape.stream import Budget, BudgetError, stream_ls

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    budget = Budget(RAW.parent, cap_gb, min_free_gb)
    client = PoliteClient()
    try:
        for coll in collection:
            convert = ExternalConverter(RAW.parent / "vendor")
            try:
                for ls in lok_sabha:
                    typer.echo(json.dumps(stream_ls(client, RAW, INTERIM, ls, coll, from_date, budget, convert, workers, sample)))
            finally:
                if convert is not None:
                    convert.close()
    except BudgetError as exc:
        raise typer.Exit(f"stream stopped: {exc}") from exc
    finally:
        client.close()


@app.command()
def extract(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable")] = [3, 16],  # noqa: B006
    min_free_gb: Annotated[float, typer.Option(help="Stop when the disk has less free")] = 3.0,
    convert_legacy_hindi: Annotated[bool, typer.Option(
        help="Convert legacy-font Hindi with indic2unicode (GPLv3, see docs/README.md)")] = False,
):
    """Text layer per page with a route and quality score -> data/interim/pages."""
    from atlas.extract.legacy_hindi import ConverterMissing
    from atlas.extract.stage import LowDiskError, run_extract
    from atlas.paths import INTERIM, RAW

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        routes = run_extract(RAW, INTERIM, set(lok_sabha), min_free_gb, convert_legacy_hindi)
    except (LowDiskError, ConverterMissing) as exc:
        raise typer.Exit(f"extract stopped: {exc}") from exc
    typer.echo(f"pages per route: {routes}")


@app.command()
def segment(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable")] = [3, 16],  # noqa: B006
):
    """Split sittings into speeches -> data/interim/speeches.parquet."""
    from atlas.paths import INTERIM
    from atlas.segment.stage import run_segment

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    files, speeches, sections = run_segment(INTERIM, set(lok_sabha))
    typer.echo(f"{files} files, {speeches} speeches, {sections} non-speech sections")


@app.command()
def link(
    lok_sabha: Annotated[list[int], typer.Option(help="Lok Sabha number, repeatable")] = [3, 16],  # noqa: B006
):
    """Link speeches to MPs (sansad.in rosters); below 0.85 confidence stays unattributed."""
    from atlas.link.stage import run_link
    from atlas.paths import INTERIM, RAW

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    typer.echo(run_link(RAW, INTERIM, set(lok_sabha)))


@app.command()
def enrich():
    """Party and government/opposition side per speech -> speeches_enriched.parquet."""
    from atlas.enrich.stage import run_enrich
    from atlas.paths import DATA, INTERIM

    typer.echo(run_enrich(INTERIM, DATA / "party_status" / "party_status.csv"))


@app.command()
def aggregate():
    """DuckDB aggregates (party share, gov/opp per sitting, signature words, top MPs)."""
    from atlas.aggregate.stage import run_aggregate
    from atlas.paths import DATA, INTERIM

    typer.echo(run_aggregate(INTERIM, DATA / "party_status" / "party_status.csv"))


@app.command()
def topics():
    """BERTopic on LS16 English speeches (pilot) -> topics.parquet, speech_topics.parquet."""
    from atlas.enrich.topics import run_topics
    from atlas.paths import INTERIM

    typer.echo(run_topics(INTERIM))


@app.command(name="publish-site")
def publish_site(
    force: Annotated[bool, typer.Option(help="Rewrite every Lok Sabha's files")] = False,
):
    """Rebuild the site's JSON from whatever is processed now; unchanged Lok Sabhas are skipped."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    from atlas.paths import DATA, INTERIM, PUBLISH, RAW
    from atlas.publish import site
    from atlas.publish.workspace import build

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    status, out = DATA / "party_status" / "party_status.csv", PUBLISH / "site"
    changed = False
    for ls in site.loaded(INTERIM):
        # One short-lived process per Lok Sabha keeps memory low on a small machine.
        with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
            pool.submit(build, RAW, INTERIM, status, ls).result()
            if force or site.stale(INTERIM, out, ls):
                pool.submit(site.publish_ls, INTERIM, out, ls).result()
                typer.echo(f"LS{ls} published")
                changed = True
    if changed:
        site.publish_shared(RAW, INTERIM, status, out)
    typer.echo("site data updated" if changed else "nothing new")


if __name__ == "__main__":
    app()
